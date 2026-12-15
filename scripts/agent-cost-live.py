"""Measure the real Azure OpenAI cost of the agent team and of the single agent.

Usage (from the repository root):
    apps/api/.venv/Scripts/python.exe scripts/agent-cost-live.py [--mode multi|single|both] [--cap 0.50]
    apps/api/.venv/Scripts/python.exe scripts/agent-cost-live.py --mode multi --request "..." --show-replies

It sends the same 10 typical requests as scripts/agent-cost.py to the real Azure OpenAI deployments in .env
and keeps the token counts Azure reports in each response: input (with cached and cache-write tokens),
output (with reasoning tokens). Every call is priced two ways:
- "Bill": Azure list prices (Global Standard, Southeast Asia, short context, USD per 1M tokens, checked on
  2026-12-15 with the public Azure retail prices API), with the cached-input and cache-write prices.
- "Meter": what the app's spend meter counts towards LLM_BUDGET_USD (llm/spend.py).

Safe to run:
- It never prints keys and never touches Cosmos DB: COSMOS_* are removed, and a throwaway SQLite database
  in the temp folder is used.
- It spends real money. The run stops at --cap USD (default 0.50, counted at list prices) for both modes
  together; the app's own AI budget total is not changed.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api" / "src"))
TMP = Path(tempfile.mkdtemp(prefix="homechef-live-cost-"))

REQUESTS = [
    "Rosa was absent yesterday",
    "What expires soon?",
    "What are today's tasks?",
    "Mark laundry as done",
    "Remember that we like quick dinners on weekdays",
    "What's coming up?",
    "Prepare Rosa's pay for this month",
    "Hello there",
    "Plan dinners for the next 3 days using what's expiring",
    "Plan Sam's birthday dinner",
]
# Azure list prices, USD per 1M tokens: input, cached input, cache write (30 min), cache write (12 h), output.
LIST_PRICES = {
    "strong": {"input": 2.00, "cached": 0.10, "write": 2.50, "write_12h": 5.00, "output": 10.00},  # gpt-6.2-sol
    "fast": {"input": 0.10, "cached": 0.01, "write": 0.125, "write_12h": 0.25, "output": 0.50},  # gpt-6-luna
}


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))
    for name in ("COSMOS_ENDPOINT", "COSMOS_KEY", "DEMO_PASSCODE", "DATABASE_URL"):
        os.environ.pop(name, None)  # never the real database; no passcode on the throwaway app
    os.environ.update({"LLM_MODE": "azure", "HC_TODAY": "2026-12-10", "STATIC_DIR": str(TMP / "none")})


def count(obj: Any, *path: str) -> int:
    for name in path:
        obj = getattr(obj, name, None)
        if obj is None:
            return 0
    return int(obj or 0)


def bill(tier: str, t_in: int, cached: int, write_30m: int, write_12h: int, t_out: int) -> float:
    p = LIST_PRICES[tier]
    plain = max(t_in - cached - write_30m - write_12h, 0)
    return (plain * p["input"] + cached * p["cached"] + write_30m * p["write"] + write_12h * p["write_12h"]
            + t_out * p["output"]) / 1_000_000


class Recorder:
    """Wraps the Azure client's single call point and keeps what Azure reports for every call."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.calls: list[dict[str, Any]] = []
        self._inner = client._create
        client._create = self._create

    def _create(self, kwargs: dict[str, Any]) -> Any:
        started = time.perf_counter()
        response = self._inner(kwargs)
        usage = getattr(response, "usage", None)
        t_in, t_out = count(usage, "input_tokens"), count(usage, "output_tokens")
        cached = count(usage, "input_tokens_details", "cached_tokens")
        written = count(usage, "input_tokens_details", "cache_write_tokens")
        write_12h = count(usage, "input_tokens_details", "cache_write_tokens_details", "ttl_12h_tokens")
        from homechef.llm.spend import call_cost

        tier = "strong" if kwargs["model"] == self.client.settings.deployment_chat else "fast"
        self.calls.append({
            "deployment": kwargs["model"], "model": getattr(response, "model", ""), "tier": tier,
            "in": t_in, "cached": cached, "written": written, "out": t_out,
            "reasoning": count(usage, "output_tokens_details", "reasoning_tokens"),
            "bill": bill(tier, t_in, cached, written - write_12h, write_12h, t_out),
            "meter": call_cost(usage, *self.client.prices_for(kwargs["model"])),
            "seconds": time.perf_counter() - started,
        })
        return response


SUMS = ("calls", "in", "cached", "written", "out", "reasoning", "bill", "meter", "seconds")


def run(mode: str, cap: float, requests: list[str]) -> list[dict[str, Any]]:
    from fastapi.testclient import TestClient
    from homechef.config import Settings
    from homechef.llm import client as llm
    from homechef.main import create_app

    settings = dataclasses.replace(Settings.from_env(), database_url=f"sqlite:///{(TMP / f'{mode}.db').as_posix()}",
                                   agent_mode=mode, budget_usd=cap * 3, static_dir=str(TMP / "none"))
    rows: list[dict[str, Any]] = []
    with TestClient(create_app(settings)) as http:
        recorder = Recorder(llm.get_client())
        for text in requests:
            start = len(recorder.calls)
            began = time.perf_counter()
            r = http.post("/api/chat", json={"conversation_id": None, "message": text})
            seconds = time.perf_counter() - began
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            msg = body.get("message") or {}
            calls = recorder.calls[start:]
            row = {key: sum(c[key] for c in calls) for key in SUMS if key not in ("calls", "seconds")}
            row.update({
                "text": text, "status": r.status_code, "calls": len(calls), "seconds": seconds,
                "agents": [a.get("label", "") for a in msg.get("agents") or []],
                "cards": [c.get("kind", "") for c in msg.get("cards") or []],
                "models": sorted({c["deployment"] for c in calls}),
                "reply": " ".join(str(msg.get("text") or body.get("detail") or "").split())[:110],
            })
            rows.append(row)
            print(f"  [{mode}] {text[:48]:48} {len(calls)} calls  bill USD {row['bill']:.5f}  "
                  f"meter USD {row['meter']:.5f}  {seconds:5.1f}s", flush=True)
            if total(rows, "bill") >= cap:
                print(f"  [{mode}] stopped: the run cap of USD {cap:.2f} was reached", flush=True)
                break
        llm.set_client(None)
    return rows


def total(rows: list[dict[str, Any]], key: str) -> float:
    return sum(r[key] for r in rows)


def report(name: str, rows: list[dict[str, Any]]) -> None:
    print(f"\n### {name}\n")
    print("| Request | Agents | Calls | Tokens in (cached / cache write) | Tokens out (reasoning) | "
          "Bill USD | Meter USD | Seconds |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['text']} | {' → '.join(r['agents']) or '-'} | {r['calls']} | "
              f"{r['in']:,} ({r['cached']:,} / {r['written']:,}) | {r['out']:,} ({r['reasoning']:,}) | "
              f"{r['bill']:.5f} | {r['meter']:.5f} | {r['seconds']:.1f} |")
    t = {key: total(rows, key) for key in SUMS}
    print(f"| **All {len(rows)}** | | **{t['calls']:.0f}** | **{t['in']:,.0f} ({t['cached']:,.0f} / "
          f"{t['written']:,.0f})** | **{t['out']:,.0f} ({t['reasoning']:,.0f})** | **{t['bill']:.4f}** | "
          f"**{t['meter']:.4f}** | **{t['seconds']:.0f}** |")
    if rows and t["bill"] and t["meter"]:
        n = len(rows)
        print(f"\nPer message: bill USD {t['bill'] / n:.5f}, meter USD {t['meter'] / n:.5f}, "
              f"{t['seconds'] / n:.1f} s. Messages per USD 3 of meter budget: about {3 * n / t['meter']:,.0f}.")


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--mode", choices=("multi", "single", "both"), default="both")
    parser.add_argument("--cap", type=float, default=0.50, help="stop the whole run at this many USD (list prices)")
    parser.add_argument("--request", action="append", default=None,
                        help="send this message instead of the 10 standard requests (repeatable)")
    parser.add_argument("--show-replies", action="store_true", help="print each reply and its approval cards")
    args = parser.parse_args()
    requests = args.request or REQUESTS
    load_env()
    if not os.environ.get("AZURE_OPENAI_ENDPOINT") or not os.environ.get("AZURE_OPENAI_API_KEY"):
        sys.exit("AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY are required in .env")
    print(f"Real Azure OpenAI run. Strong: {os.environ.get('AZURE_OPENAI_DEPLOYMENT_CHAT')}, fast: "
          f"{os.environ.get('AZURE_OPENAI_DEPLOYMENT_FAST')}, reasoning effort: "
          f"{os.environ.get('LLM_REASONING_EFFORT', 'low') or 'not sent'}. Cap USD {args.cap:.2f}.")
    results: dict[str, list[dict[str, Any]]] = {}
    left = args.cap
    for mode in (["multi", "single"] if args.mode == "both" else [args.mode]):
        if left <= 0:
            print(f"Skipped {mode}: the run cap is used up.")
            continue
        results[mode] = run(mode, left, requests)
        left -= total(results[mode], "bill")
    names = {"multi": "Agent team (multi)", "single": "Single agent"}
    for mode, rows in results.items():
        report(names[mode], rows)
        if args.show_replies:
            print()
            for r in rows:
                print(f"- {r['text']} → cards {r['cards'] or 'none'}: {r['reply']}")
    if len(results) == 2 and len(results["multi"]) == len(results["single"]) == len(requests):
        for key, label in (("bill", "Azure bill"), ("meter", "app meter")):
            team, single = total(results["multi"], key), total(results["single"], key)
            print(f"\nAgent team saving ({label}): {1 - team / single:.0%} (USD {team:.4f} vs USD {single:.4f}).")
    spent = sum(total(rows, "bill") for rows in results.values())
    print(f"\nThis run cost about USD {spent:.4f} at Azure list prices.")
    out = TMP / "live-cost.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Raw numbers: {out}")


if __name__ == "__main__":
    main()

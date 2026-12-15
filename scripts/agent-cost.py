"""Estimate the AI cost of the single agent versus the agent team, without calling Azure.

Usage:
    apps/api/.venv/Scripts/python.exe scripts/agent-cost.py

It runs the same typical requests through both modes with the offline model, which follows the same tool
path a real model would take. Every model call is sized from what would really be sent: instructions, tool
schemas, input items and, with previous_response_id, the earlier input and output of that response.
Tokens are estimated as characters / 4 and priced with the app's default prices (USD per 1M tokens):
strong deployment 2.00 in / 10.00 out, fast deployment 0.10 in / 0.50 out. Reasoning tokens and the cached-
input discount are left out for both modes, so the comparison is like for like. It is an estimate.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api" / "src"))
TMP = Path(tempfile.mkdtemp(prefix="homechef-cost-"))
os.environ.update({"LLM_MODE": "fake", "HC_TODAY": "2026-12-10", "STATIC_DIR": str(TMP / "none")})
os.environ.pop("AZURE_OPENAI_ENDPOINT", None)
os.environ.pop("COSMOS_ENDPOINT", None)

from fastapi.testclient import TestClient  # noqa: E402
from homechef.config import Settings  # noqa: E402
from homechef.llm import client as llm  # noqa: E402
from homechef.main import create_app  # noqa: E402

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
PRICES = {"strong": (2.00, 10.00), "fast": (0.10, 0.50)}


def tokens(chars: int) -> int:
    return (chars + 3) // 4


class Meter:
    """Wraps the offline model and sizes every call as Azure would bill it."""

    def __init__(self, inner):
        self.inner = inner
        self.mode = inner.mode
        self.context: dict[str, int] = {}
        self.log: list[dict] = []

    def respond(self, route, instructions, input_items, tools=None, previous_response_id=None):
        result = self.inner.respond(route, instructions, input_items, tools, previous_response_id)
        items = len(json.dumps(input_items))
        carried = self.context.get(previous_response_id or "", 0)
        sent = len(instructions) + len(json.dumps(tools or [])) + items + carried
        out = len(result.text) + sum(len(c.name) + len(json.dumps(c.arguments)) for c in result.tool_calls)
        if result.response_id:
            self.context[result.response_id] = carried + items + out
        tier = "strong" if route == "chat" else "fast"
        p_in, p_out = PRICES[tier]
        t_in, t_out = tokens(sent), tokens(out)
        self.log.append({"route": route, "in": t_in, "out": t_out, "usd": (t_in * p_in + t_out * p_out) / 1e6})
        return result


def run(mode: str) -> list[dict]:
    db = TMP / f"{mode}.db"
    app = create_app(Settings(database_url=f"sqlite:///{db.as_posix()}", llm_mode="fake", agent_mode=mode,
                              static_dir=str(TMP / "none")))
    rows = []
    with TestClient(app) as client:
        meter = Meter(llm.get_client())
        llm.set_client(meter)
        for text in REQUESTS:
            start = len(meter.log)
            r = client.post("/api/chat", json={"conversation_id": None, "message": text})
            r.raise_for_status()
            msg = r.json()["message"]
            calls = meter.log[start:]
            rows.append({"text": text, "calls": len(calls), "in": sum(c["in"] for c in calls),
                         "out": sum(c["out"] for c in calls), "usd": sum(c["usd"] for c in calls),
                         "agents": [a["label"] for a in msg["agents"]],
                         "routes": [c["route"] for c in calls]})
        llm.set_client(None)
    return rows


def main() -> None:
    single, team = run("single"), run("multi")
    print("| Request | Single agent: calls, tokens in, USD | Agent team: who, calls, tokens in, USD | Saving |")
    print("|---|---|---|---|")
    for s, t in zip(single, team, strict=True):
        saving = 1 - t["usd"] / s["usd"] if s["usd"] else 0
        print(f"| {s['text']} | {s['calls']}, {s['in']:,}, {s['usd']:.5f} | {' → '.join(t['agents'])}, "
              f"{t['calls']}, {t['in']:,}, {t['usd']:.5f} | {saving:.0%} |")
    s_usd, t_usd = sum(r["usd"] for r in single), sum(r["usd"] for r in team)
    print(f"| **All {len(REQUESTS)} requests** | **{sum(r['calls'] for r in single)} calls, "
          f"{sum(r['in'] for r in single):,} tokens, USD {s_usd:.4f}** | **{sum(r['calls'] for r in team)} calls, "
          f"{sum(r['in'] for r in team):,} tokens, USD {t_usd:.4f}** | **{1 - t_usd / s_usd:.0%}** |")
    print(f"\nMessages per USD 3 AI budget (this mix): single agent about {3 * len(REQUESTS) / s_usd:,.0f}, "
          f"agent team about {3 * len(REQUESTS) / t_usd:,.0f}.")


if __name__ == "__main__":
    main()

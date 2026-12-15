"""Check the Azure settings in .env before running the app: Cosmos DB and Azure OpenAI.

Usage (from the repository root):
    apps/api/.venv/Scripts/python.exe scripts/check-azure.py

Reads the root .env (and the environment). It never prints keys.
- Cosmos DB: connects, creates the database and container if missing, writes, reads and deletes one probe document.
- Azure OpenAI: sends one tiny request to each configured deployment.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_env() -> None:
    env = ROOT / ".env"
    if not env.exists():
        print("No .env file found; using the environment only.")
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


def get(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def check_cosmos() -> bool:
    endpoint, key = get("COSMOS_ENDPOINT"), get("COSMOS_KEY")
    if not endpoint:
        print("Cosmos DB : skipped (COSMOS_ENDPOINT is empty: the app uses its local store)")
        return True
    if not key:
        print("Cosmos DB : FAILED - COSMOS_KEY is empty")
        return False
    sys.path.insert(0, str(ROOT / "apps" / "api" / "src"))
    from homechef.cosmos_store import connect

    database, container_name = get("COSMOS_DATABASE", "homechef"), get("COSMOS_CONTAINER", "items")
    try:
        started = time.perf_counter()
        container = connect(endpoint, key, database, container_name)
        probe = {"id": "probe-check-azure", "type": "probe", "household_id": "shared", "data": {"ok": True}}
        container.upsert_item(probe)
        read = container.read_item(item=probe["id"], partition_key="shared")
        container.delete_item(item=probe["id"], partition_key="shared")
        count = list(container.query_items(query="SELECT VALUE COUNT(1) FROM c", enable_cross_partition_query=True))
        ms = (time.perf_counter() - started) * 1000
        assert read["data"]["ok"] is True
        print(f"Cosmos DB : OK  (database '{database}', container '{container_name}', "
              f"{count[0] if count else 0} documents, {ms:.0f} ms)")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"Cosmos DB : FAILED - {type(exc).__name__}: {str(exc).splitlines()[0][:300]}")
        return False


def check_openai() -> bool:
    endpoint, key = get("AZURE_OPENAI_ENDPOINT").rstrip("/"), get("AZURE_OPENAI_API_KEY")
    if not endpoint:
        print("Azure OpenAI : skipped (AZURE_OPENAI_ENDPOINT is empty: the app uses fake AI)")
        return True
    chat = get("AZURE_OPENAI_DEPLOYMENT_CHAT")
    deployments = [d for d in dict.fromkeys([chat, get("AZURE_OPENAI_DEPLOYMENT_FAST")]) if d]
    if not key or not deployments:
        print("Azure OpenAI : FAILED - AZURE_OPENAI_API_KEY and AZURE_OPENAI_DEPLOYMENT_CHAT are required")
        return False
    import openai

    client = openai.OpenAI(base_url=f"{endpoint}/openai/v1/", api_key=key, timeout=60, max_retries=0)
    ok = True
    for name in deployments:
        kwargs = {"model": name, "input": "Reply with the single word: ready"}
        effort = get("LLM_REASONING_EFFORT", "low")
        if effort:
            kwargs["reasoning"] = {"effort": effort}
        try:
            started = time.perf_counter()
            try:
                resp = client.responses.create(**kwargs)
            except openai.BadRequestError as exc:
                if "reasoning" not in kwargs or "reasoning" not in str(exc).lower():
                    raise
                kwargs.pop("reasoning")
                resp = client.responses.create(**kwargs)
                print(f"Azure OpenAI : note - deployment '{name}' rejected the reasoning parameter "
                      "(the app retries without it automatically)")
            ms = (time.perf_counter() - started) * 1000
            print(f"Azure OpenAI : OK  (deployment '{name}' answered {resp.output_text.strip()[:40]!r} "
                  f"in {ms:.0f} ms)")
        except Exception as exc:  # noqa: BLE001
            ok = False
            print(f"Azure OpenAI : FAILED - deployment '{name}': {type(exc).__name__}: {str(exc).splitlines()[0][:300]}")
    return ok


if __name__ == "__main__":
    load_env()
    results = [check_cosmos(), check_openai()]
    sys.exit(0 if all(results) else 1)

"""A hard limit on the total cost of AI calls (LLM_BUDGET_USD).

Every Azure OpenAI call reports its token usage; the meter prices it (USD per 1M tokens, set per
deployment), adds it to a running total and refuses further calls once the total reaches the budget.
The total is kept in Cosmos DB (or in a JSON file next to the local SQLite database), so restarts,
redeploys and demo resets do not set it back to zero.

Never below Azure's bill, on purpose:
- cached input tokens are priced as normal input (Azure bills them at 5-10% of it);
- tokens written to the prompt cache add Azure's surcharge (Azure bills them above the input price);
- a response without a usage report is counted as a large call.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

log = logging.getLogger("homechef.llm.spend")

FALLBACK_INPUT_TOKENS = 20_000  # used when a response carries no usage report
FALLBACK_OUTPUT_TOKENS = 4_000
# Price of a token written to the prompt cache, as a multiple of the input price (Azure list prices,
# checked 2026-12-15, the same for gpt-6.2-sol and gpt-6-luna).
CACHE_WRITE_FACTOR = 1.25  # 30-minute retention (the default)
CACHE_WRITE_12H_FACTOR = 2.5  # 12-hour retention


def _tokens(obj: Any, *path: str) -> int:
    for name in path:
        obj = getattr(obj, name, None)
    try:
        return max(int(obj or 0), 0)
    except (TypeError, ValueError):
        return 0


def call_cost(usage: Any, price_in: float, price_out: float) -> float:
    """USD for one call (prices in USD per 1M tokens), never below what Azure bills for it.

    Input tokens include the cached and the cache-write tokens. Cached ones are counted at the full input
    price; cache-write ones add the surcharge on top of it.
    """
    tokens_in = getattr(usage, "input_tokens", None)
    tokens_out = getattr(usage, "output_tokens", None)
    if tokens_in is None or tokens_out is None:
        return (FALLBACK_INPUT_TOKENS * price_in + FALLBACK_OUTPUT_TOKENS * price_out) / 1_000_000
    written = _tokens(usage, "input_tokens_details", "cache_write_tokens")
    written_12h = min(_tokens(usage, "input_tokens_details", "cache_write_tokens_details", "ttl_12h_tokens"), written)
    surcharge = (written - written_12h) * (CACHE_WRITE_FACTOR - 1) + written_12h * (CACHE_WRITE_12H_FACTOR - 1)
    return ((int(tokens_in) + surcharge) * price_in + int(tokens_out) * price_out) / 1_000_000


class SpendStore(Protocol):
    def load(self) -> dict[str, Any] | None: ...
    def save(self, state: dict[str, Any]) -> None: ...


class MemorySpendStore:
    def __init__(self) -> None:
        self.state: dict[str, Any] | None = None

    def load(self) -> dict[str, Any] | None:
        return dict(self.state) if self.state else None

    def save(self, state: dict[str, Any]) -> None:
        self.state = dict(state)


class FileSpendStore:
    """A small JSON file (local runs without Cosmos DB)."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict[str, Any] | None:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def save(self, state: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state), encoding="utf-8")
        os.replace(tmp, self.path)


class CosmosSpendStore:
    """One document in the app's Cosmos DB container; demo reset keeps it."""

    def __init__(self, name: str = "llm-spend") -> None:
        self.name = name

    def load(self) -> dict[str, Any] | None:
        from .. import cosmos_store

        return cosmos_store.read_meta(self.name)

    def save(self, state: dict[str, Any]) -> None:
        from .. import cosmos_store

        cosmos_store.write_meta(self.name, state)


def store_for(database_url: str, use_cosmos: bool, name: str = "llm-spend") -> SpendStore:
    """Where a small bookkeeping record lives: Cosmos DB, a JSON file next to the SQLite file, or memory."""
    if use_cosmos:
        return CosmosSpendStore(name)
    prefix = "sqlite:///"
    if database_url.startswith(prefix) and ":memory:" not in database_url:
        return FileSpendStore(Path(database_url[len(prefix):]).parent / f"{name}.json")
    return MemorySpendStore()


# The AI cost of the current request, for the per-visitor allowance (allowance.py). A context variable, so
# concurrent requests in other threads never add to each other's total.
_request_cost: ContextVar[list[float] | None] = ContextVar("request_cost", default=None)


@contextmanager
def track_cost() -> Iterator[list[float]]:
    """Collect the cost of every AI call made inside the block: `with track_cost() as cost: ...; cost[0]`."""
    bucket = [0.0]
    token = _request_cost.set(bucket)
    try:
        yield bucket
    finally:
        _request_cost.reset(token)


class SpendMeter:
    def __init__(self, budget_usd: float, store: SpendStore | None = None) -> None:
        self.budget_usd = budget_usd
        self.store = store or MemorySpendStore()
        self._lock = threading.Lock()
        self.spent_usd = 0.0
        self.calls = 0
        self.since = datetime.now(UTC).isoformat(timespec="seconds")

    def load(self) -> None:
        """Read the saved total. A store that cannot be read stops startup: never run without a limit."""
        state = self.store.load()
        if state:
            self.spent_usd = float(state.get("spent_usd", 0.0))
            self.calls = int(state.get("calls", 0))
            self.since = str(state.get("since") or self.since)

    def check(self) -> None:
        from .client import LLMError

        with self._lock:
            if self.spent_usd >= self.budget_usd:
                raise LLMError("budget", f"spent {self.spent_usd:.4f} of {self.budget_usd:.2f} USD")

    def record(self, usage: Any, price_in: float, price_out: float) -> float:
        """Add one call's cost (prices in USD per 1M tokens). Returns the cost of the call."""
        cost = call_cost(usage, price_in, price_out)
        bucket = _request_cost.get()
        if bucket is not None:
            bucket[0] += cost
        with self._lock:
            self.spent_usd += cost
            self.calls += 1
            state = self.snapshot_unlocked()
        try:
            self.store.save(state)
        except Exception as exc:  # noqa: BLE001 - the limit still holds in memory
            log.error("could not save the AI spend total (%s): %s", type(exc).__name__, exc)
        if state["spent_usd"] >= self.budget_usd:
            log.warning("AI budget reached: %.4f of %.2f USD", state["spent_usd"], self.budget_usd)
        return cost

    def snapshot_unlocked(self) -> dict[str, Any]:
        return {"spent_usd": round(self.spent_usd, 6), "calls": self.calls, "since": self.since,
                "budget_usd": self.budget_usd}

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self.snapshot_unlocked()

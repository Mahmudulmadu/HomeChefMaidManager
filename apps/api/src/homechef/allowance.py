"""Each visitor's AI use per day: the shared AI budget (LLM_BUDGET_USD) must last the whole competition.

A visitor is the browser's network address, kept only as a salted hash. Every AI request (chat, Ask Sathi, the
morning brief) counts once, with its cost from the AI meter. The counts are saved like the AI spend total
(Cosmos DB, or a JSON file next to the local database), so scaling to zero and restarts do not reset them.
A day is a UTC day. VISITOR_DAILY_REQUESTS and VISITOR_DAILY_USD set the limits (0 = no limit).
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import threading
from typing import Any

from fastapi import HTTPException, Request

from . import dates
from .config import get_settings
from .llm.spend import MemorySpendStore, SpendStore
from .security import client_ip

log = logging.getLogger("homechef.allowance")

LIMIT_MESSAGE = ("You have used today's AI allowance for this demo, which protects the shared budget. It resets at "
                 "00:00 UTC. Everything else in the app still works.")


def visitor_id(request: Request) -> str:
    salt = get_settings().admin_key or "homechef"
    return hashlib.sha256(f"{salt}|{client_ip(request)}".encode()).hexdigest()[:16]


class DailyAllowance:
    def __init__(self, store: SpendStore | None = None) -> None:
        self.store = store or MemorySpendStore()
        self._lock = threading.Lock()
        self.state: dict[str, Any] = {"day": "", "visitors": {}}

    def load(self) -> None:
        state = self.store.load()
        if state and isinstance(state.get("visitors"), dict):
            self.state = {"day": str(state.get("day") or ""), "visitors": dict(state["visitors"])}

    def _roll(self) -> None:
        day = dates.today("UTC").isoformat()
        if self.state["day"] != day:
            self.state = {"day": day, "visitors": {}}

    def usage(self, visitor: str) -> dict[str, Any]:
        with self._lock:
            self._roll()
            v = self.state["visitors"].get(visitor) or {}
            return {"requests": int(v.get("requests", 0)), "usd": float(v.get("usd", 0.0))}

    def check(self, visitor: str) -> None:
        s = get_settings()
        used = self.usage(visitor)
        if (s.visitor_daily_requests and used["requests"] >= s.visitor_daily_requests) or (
                s.visitor_daily_usd and used["usd"] >= s.visitor_daily_usd):
            raise HTTPException(status_code=429, detail=LIMIT_MESSAGE)

    def add(self, visitor: str, usd: float) -> None:
        with self._lock:
            self._roll()
            v = self.state["visitors"].setdefault(visitor, {"requests": 0, "usd": 0.0})
            v["requests"] = int(v.get("requests", 0)) + 1
            v["usd"] = round(float(v.get("usd", 0.0)) + usd, 6)
            state = {"day": self.state["day"], "visitors": {k: dict(x) for k, x in self.state["visitors"].items()}}
        try:
            self.store.save(state)
        except Exception as exc:  # noqa: BLE001 - the limit still holds in memory
            log.error("could not save the visitor allowance (%s): %s", type(exc).__name__, exc)


_allowance: DailyAllowance | None = None


def get_allowance() -> DailyAllowance:
    global _allowance
    if _allowance is None:
        _allowance = DailyAllowance()
    return _allowance


def set_allowance(allowance: DailyAllowance | None) -> None:
    global _allowance
    _allowance = allowance


def _is_owner(request: Request) -> bool:
    key = get_settings().admin_key
    given = request.headers.get("X-Admin-Key", "")
    return bool(key) and secrets.compare_digest(given.encode(), key.encode())


def begin(request: Request) -> str | None:
    """Before an AI request: 429 if this visitor has used today's allowance. Returns the visitor's id.

    The owner's checks (smoke test, live evaluation) send the admin key and are not counted (None);
    the AI budget still counts them.
    """
    if _is_owner(request):
        return None
    visitor = visitor_id(request)
    get_allowance().check(visitor)
    return visitor


def finish(visitor: str | None, usd: float) -> None:
    """After an AI request: count it, with its cost (from spend.track_cost)."""
    if visitor is not None:
        get_allowance().add(visitor, usd)


def summary(request: Request) -> dict[str, Any]:
    s = get_settings()
    used = get_allowance().usage(visitor_id(request))
    return {"requests": used["requests"], "requests_limit": s.visitor_daily_requests,
            "usd": round(used["usd"], 4), "usd_limit": s.visitor_daily_usd, "resets": "00:00 UTC"}

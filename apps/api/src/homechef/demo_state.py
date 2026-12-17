"""Keeps the demo's sample data current and lets visitors start again.

The sample data's dates are made relative to the day it was seeded. With DEMO_DAILY_RESET=1 the demo starts
again from fresh sample data on the first request of each new day (in DEMO_TIMEZONE), so today's tasks, this
month's pay and spending always fit the calendar, and one visitor's changes do not stay for the next.
The seeded day is saved like the AI spend total (Cosmos DB, or a JSON file next to the local database).

Visitors can also start again themselves (DEMO_VISITOR_RESET, on by default): with the passcode and a
5-minute cool-down for everyone, so no one can keep wiping the demo for the others. The AI budget, the
visitor allowance and other bookkeeping are kept.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from fastapi import HTTPException

from . import dates
from .config import get_settings
from .llm.spend import MemorySpendStore, SpendStore

log = logging.getLogger("homechef.demo")

VISITOR_RESET_COOLDOWN_S = 300
COOLDOWN_MESSAGE = "The demo was started again a moment ago. Please wait a few minutes before trying again."


def demo_today() -> str:
    return dates.today(get_settings().demo_timezone).isoformat()


class DemoState:
    def __init__(self, store: SpendStore | None = None) -> None:
        self.store = store or MemorySpendStore()
        self.seeded_on = ""
        self._lock = threading.RLock()
        self._last_visitor_reset: float | None = None

    def load(self) -> None:
        state = self.store.load() or {}
        self.seeded_on = str(state.get("seeded_on") or "")

    def mark_seeded(self) -> None:
        self.seeded_on = demo_today()
        try:
            self.store.save({"seeded_on": self.seeded_on})
        except Exception as exc:  # noqa: BLE001 - a lost date only means one extra refresh
            log.error("could not save the demo date (%s): %s", type(exc).__name__, exc)

    def is_stale(self) -> bool:
        return bool(self.seeded_on) and self.seeded_on != demo_today()

    def reset(self) -> None:
        """Fresh sample data now (admin reset, visitor reset, new day)."""
        from .seed import reset_and_seed

        with self._lock:
            reset_and_seed()
            self.mark_seeded()

    def refresh_if_stale(self) -> bool:
        """With DEMO_DAILY_RESET: fresh sample data when it was seeded on an earlier day. True if it reset."""
        if not get_settings().demo_daily_reset or not self.is_stale():
            return False
        with self._lock:
            if not self.is_stale():  # another request has just done it
                return False
            log.info("new day: fresh demo data (was seeded on %s)", self.seeded_on)
            self.reset()
        return True

    def visitor_reset(self) -> None:
        with self._lock:
            now = time.monotonic()
            if self._last_visitor_reset is not None and now - self._last_visitor_reset < VISITOR_RESET_COOLDOWN_S:
                raise HTTPException(status_code=429, detail=COOLDOWN_MESSAGE)
            self.reset()
            self._last_visitor_reset = now

    def info(self) -> dict[str, Any]:
        s = get_settings()
        return {"seeded_on": self.seeded_on, "daily_reset": s.demo_daily_reset, "visitor_reset": s.demo_visitor_reset,
                "timezone": s.demo_timezone}


_state: DemoState | None = None


def get_state() -> DemoState:
    global _state
    if _state is None:
        _state = DemoState()
    return _state


def set_state(state: DemoState | None) -> None:
    global _state
    _state = state

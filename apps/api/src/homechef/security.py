"""Guards: demo passcode, admin key and in-memory rate limits (contract 3 and 7)."""

from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime

from fastapi import HTTPException, Request

from .config import get_settings

AI_PER_MINUTE = 20
SATHI_PER_DAY = 30


def require_passcode(request: Request) -> None:
    """Every employer /api/* call needs X-Demo-Passcode when DEMO_PASSCODE is set."""
    expected = get_settings().demo_passcode
    if not expected:
        return
    given = request.headers.get("X-Demo-Passcode", "")
    if not secrets.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="passcode_required")


def require_admin_key(request: Request) -> None:
    expected = get_settings().admin_key
    if not expected:
        raise HTTPException(status_code=403, detail="reset_disabled")
    given = request.headers.get("X-Admin-Key", "")
    if not secrets.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=403, detail="invalid_admin_key")


def client_ip(request: Request) -> str:
    # Behind the Container Apps ingress the proxy appends the real client address last.
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._minute: dict[str, deque[float]] = defaultdict(deque)
        self._daily: dict[str, tuple[str, int]] = {}

    def reset(self) -> None:
        with self._lock:
            self._minute.clear()
            self._daily.clear()

    def hit_minute(self, key: str, limit: int = AI_PER_MINUTE) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._minute[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(status_code=429,
                                    detail="Too many requests. Please wait a minute and try again.")
            q.append(now)

    def hit_daily(self, key: str, limit: int = SATHI_PER_DAY) -> None:
        day = datetime.now(UTC).date().isoformat()
        with self._lock:
            seen_day, count = self._daily.get(key, (day, 0))
            if seen_day != day:
                count = 0
            if count >= limit:
                raise HTTPException(status_code=429,
                                    detail="You have asked many questions today. Please try again tomorrow.")
            self._daily[key] = (day, count + 1)


limiter = RateLimiter()


def ai_rate_limit(request: Request) -> None:
    """20 requests a minute per IP across chat, Ask Sathi and brief generation."""
    limiter.hit_minute(f"ai:{client_ip(request)}")

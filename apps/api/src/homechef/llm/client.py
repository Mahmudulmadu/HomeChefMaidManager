"""The single entry point for model calls (contract 6.1).

respond(route, instructions, input_items, tools|None, previous_response_id|None) -> LLMResult
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

from .spend import SpendMeter

# chat: the strong deployment (planners, single-agent mode); every other route uses the fast one.
ROUTES = ("chat", "chat_fast", "router", "brief", "sathi")

MSG_CONTENT_FILTER = "I can't help with that request."
MSG_BUSY = "The assistant is busy — please try again in a minute."
MSG_CAP = "The daily demo limit has been reached. Please try again tomorrow."
MSG_ERROR = "Sorry, something went wrong. Please try again."
MSG_BUDGET = "The AI budget for this demo has been used up, so the assistant is paused."


@dataclass
class ToolCall:
    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResult:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    response_id: str | None = None


class LLMError(Exception):
    """kind: content_filter | busy | cap | budget | config | error. `user_message` is safe to show."""

    MESSAGES = {"content_filter": MSG_CONTENT_FILTER, "busy": MSG_BUSY, "cap": MSG_CAP,
                "budget": MSG_BUDGET, "config": MSG_BUSY, "error": MSG_ERROR}

    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind
        self.user_message = self.MESSAGES.get(kind, MSG_ERROR)


class CallCounter:
    """Counts model calls per UTC day against LLM_DAILY_CALL_CAP (in memory, one replica)."""

    def __init__(self, cap: int) -> None:
        self.cap = cap
        self._day = ""
        self._count = 0
        self._lock = threading.Lock()

    def _roll(self) -> None:
        day = datetime.now(UTC).date().isoformat()
        if day != self._day:
            self._day, self._count = day, 0

    def take(self) -> None:
        with self._lock:
            self._roll()
            if self._count >= self.cap:
                raise LLMError("cap")
            self._count += 1

    @property
    def count(self) -> int:
        with self._lock:
            self._roll()
            return self._count


class LLMClient(Protocol):
    mode: str

    def respond(self, route: str, instructions: str, input_items: list[dict[str, Any]],
                tools: list[dict[str, Any]] | None = None,
                previous_response_id: str | None = None) -> LLMResult: ...


_client: LLMClient | None = None
_counter: CallCounter | None = None
_meter: SpendMeter | None = None


def get_counter() -> CallCounter:
    global _counter
    if _counter is None:
        from ..config import get_settings

        _counter = CallCounter(get_settings().daily_call_cap)
    return _counter


def get_meter() -> SpendMeter:
    """The AI spend limit. The app sets it at startup (with its saved total); else an in-memory one."""
    global _meter
    if _meter is None:
        from ..config import get_settings

        _meter = SpendMeter(get_settings().budget_usd)
    return _meter


def set_meter(meter: SpendMeter | None) -> None:
    global _meter
    _meter = meter


def build_client() -> LLMClient:
    from ..config import get_settings

    settings = get_settings()
    if settings.llm_mode == "azure":
        from .azure import AzureLLMClient

        return AzureLLMClient(settings, get_counter())
    from .fake import FakeLLMClient

    return FakeLLMClient(get_counter())


def get_client() -> LLMClient:
    global _client
    if _client is None:
        _client = build_client()
    return _client


def set_client(client: LLMClient | None) -> None:
    """Replace the client (tests); None rebuilds it from the settings on next use."""
    global _client
    _client = client


def reset(cap: int | None = None) -> None:
    global _client, _counter, _meter
    _client = None
    _counter = CallCounter(cap) if cap is not None else None
    _meter = None


def respond(route: str, instructions: str, input_items: list[dict[str, Any]],
            tools: list[dict[str, Any]] | None = None, previous_response_id: str | None = None) -> LLMResult:
    if route not in ROUTES:
        raise ValueError(f"unknown route {route}")
    return get_client().respond(route, instructions, input_items, tools, previous_response_id)

"""Configuration from environment variables (contract section 3)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_STATIC_DIR = Path(__file__).resolve().parents[2] / "static"


def _env(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    return default if value is None else value.strip()


def _int_env(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)) or default)
    except ValueError:
        return default


def _bool_env(name: str, default: bool) -> bool:
    value = _env(name).lower()
    if not value:
        return default
    return value in ("1", "true", "yes", "on")


def _float_env(name: str, default: float) -> float:
    try:
        value = float(_env(name) or default)
    except ValueError:
        return default
    return value if value >= 0 else default


@dataclass
class Settings:
    database_url: str = "sqlite:///./data/homechef.db"
    llm_mode: str = "fake"
    # "multi": the agent team (llm/orchestrator.py); "single": one agent with every tool (llm/agent.py).
    agent_mode: str = "multi"
    azure_endpoint: str = ""
    azure_api_key: str = ""
    deployment_chat: str = ""
    deployment_fast: str = ""
    reasoning_effort: str = "low"
    daily_call_cap: int = 400
    # Hard limit on the total AI cost in USD, kept across restarts (llm/spend.py).
    budget_usd: float = 3.0
    # USD per 1M tokens: chat deployment (gpt-6.2-sol) and fast deployment (gpt-6-luna).
    price_chat_in: float = 2.00
    price_chat_out: float = 10.00
    price_fast_in: float = 0.10
    price_fast_out: float = 0.50
    demo_passcode: str = ""
    admin_key: str = ""
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:3000"])
    static_dir: str = str(DEFAULT_STATIC_DIR)
    demo_timezone: str = "UTC"
    # Each visitor's AI use per day (chat, Ask Sathi, brief), kept across restarts (allowance.py). 0 = no limit.
    visitor_daily_requests: int = 60
    visitor_daily_usd: float = 0.25
    # The shared demo: reload fresh sample data on the first request of each new day (seed.refresh_if_stale).
    demo_daily_reset: bool = False
    # Let any visitor with the passcode reload the sample data (Settings), at most every few minutes.
    demo_visitor_reset: bool = True
    cosmos_endpoint: str = ""
    cosmos_key: str = ""
    cosmos_database: str = "homechef"
    cosmos_container: str = "items"
    # Working copy used in Cosmos mode (recreated at every start); empty = a file in the temp folder.
    cosmos_cache_path: str = ""

    @property
    def use_cosmos(self) -> bool:
        return bool(self.cosmos_endpoint)

    @classmethod
    def from_env(cls) -> Settings:
        endpoint = _env("AZURE_OPENAI_ENDPOINT").rstrip("/")
        mode = _env("LLM_MODE").lower() or ("azure" if endpoint else "fake")
        if mode not in ("azure", "fake"):
            mode = "fake"
        chat = _env("AZURE_OPENAI_DEPLOYMENT_CHAT")
        agent_mode = _env("AGENT_MODE", "multi").lower()
        origins = [o.strip() for o in _env("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
        return cls(
            database_url=_env("DATABASE_URL", "sqlite:///./data/homechef.db") or "sqlite:///./data/homechef.db",
            llm_mode=mode,
            agent_mode=agent_mode if agent_mode in ("multi", "single") else "multi",
            azure_endpoint=endpoint,
            azure_api_key=_env("AZURE_OPENAI_API_KEY"),
            deployment_chat=chat,
            deployment_fast=_env("AZURE_OPENAI_DEPLOYMENT_FAST") or chat,
            # An explicitly empty LLM_REASONING_EFFORT omits the parameter.
            reasoning_effort=_env("LLM_REASONING_EFFORT", "low").lower(),
            daily_call_cap=_int_env("LLM_DAILY_CALL_CAP", 400),
            budget_usd=_float_env("LLM_BUDGET_USD", 3.0),
            price_chat_in=_float_env("LLM_PRICE_CHAT_IN", 2.00),
            price_chat_out=_float_env("LLM_PRICE_CHAT_OUT", 10.00),
            price_fast_in=_float_env("LLM_PRICE_FAST_IN", 0.10),
            price_fast_out=_float_env("LLM_PRICE_FAST_OUT", 0.50),
            demo_passcode=_env("DEMO_PASSCODE"),
            admin_key=_env("ADMIN_KEY"),
            cors_origins=origins,
            static_dir=_env("STATIC_DIR") or str(DEFAULT_STATIC_DIR),
            demo_timezone=_env("DEMO_TIMEZONE", "UTC") or "UTC",
            visitor_daily_requests=max(0, _int_env("VISITOR_DAILY_REQUESTS", 60)),
            visitor_daily_usd=_float_env("VISITOR_DAILY_USD", 0.25),
            demo_daily_reset=_bool_env("DEMO_DAILY_RESET", False),
            demo_visitor_reset=_bool_env("DEMO_VISITOR_RESET", True),
            cosmos_endpoint=_env("COSMOS_ENDPOINT"),
            cosmos_key=_env("COSMOS_KEY"),
            cosmos_database=_env("COSMOS_DATABASE", "homechef") or "homechef",
            cosmos_container=_env("COSMOS_CONTAINER", "items") or "items",
            cosmos_cache_path=_env("COSMOS_CACHE_PATH"),
        )


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings.from_env()
    return _settings


def set_settings(settings: Settings) -> None:
    global _settings
    _settings = settings

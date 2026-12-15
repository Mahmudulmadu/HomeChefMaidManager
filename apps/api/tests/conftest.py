"""Test setup: fake LLM, pinned date (Thursday 10 Dec 2026), a fresh SQLite file per test."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

# Set before homechef.main is imported (it builds a module-level app from the environment).
_TMP = Path(tempfile.mkdtemp(prefix="homechef-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'import.db').as_posix()}"
os.environ["LLM_MODE"] = "fake"
os.environ["HC_TODAY"] = "2026-12-10"
os.environ["STATIC_DIR"] = str(_TMP / "no-static")
os.environ.pop("DEMO_PASSCODE", None)
os.environ.pop("AZURE_OPENAI_ENDPOINT", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session  # noqa: E402

from homechef import db  # noqa: E402
from homechef.config import Settings  # noqa: E402
from homechef.main import create_app  # noqa: E402

TODAY = "2026-12-10"
ADMIN_KEY = "admin-test-key"


@pytest.fixture(autouse=True)
def _fresh_spend_meter():
    """Each test starts with an unspent AI budget (the meter is process-wide)."""
    from homechef.llm import client as llm_client

    llm_client.set_meter(None)
    yield
    llm_client.set_meter(None)


def make_settings(tmp_path: Path, **overrides) -> Settings:
    base = dict(database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}", llm_mode="fake",
                admin_key=ADMIN_KEY, static_dir=str(tmp_path / "no-static"), demo_timezone="UTC")
    base.update(overrides)
    return Settings(**base)


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("HC_TODAY", TODAY)
    clients = []

    def _make(**overrides) -> TestClient:
        app = create_app(make_settings(tmp_path, **overrides))
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield _make
    for c in clients:
        c.__exit__(None, None, None)


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()


@pytest.fixture
def session(client) -> Session:
    with Session(db.get_engine()) as s:
        yield s


@pytest.fixture
def token(client) -> str:
    staff = client.get("/api/staff").json()[0]
    return staff["sathi_path"].split("t=", 1)[1]

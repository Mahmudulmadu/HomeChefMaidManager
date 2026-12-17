"""Judge-facing guards: each visitor's daily AI allowance, the daily fresh demo, start-over, and agent steps."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from homechef import allowance
from homechef.allowance import LIMIT_MESSAGE, DailyAllowance
from homechef.demo_state import COOLDOWN_MESSAGE
from homechef.llm import client as llm_client
from homechef.llm.spend import MemorySpendStore, SpendMeter, track_cost
from homechef.llm.tools import TOOL_LABELS, TOOL_NAMES, step_dict

from .conftest import ADMIN_KEY

ASK = {"conversation_id": None, "message": "What expires soon?"}


def _names(client) -> list[str]:
    return [i["name"] for i in client.get("/api/inventory").json()]


# --- the visitor allowance -----------------------------------------------------------------------

def test_visitor_allowance_stops_ai_requests_and_says_why(make_client):
    client = make_client(visitor_daily_requests=2)
    assert client.post("/api/chat", json=ASK).status_code == 200
    assert client.post("/api/brief/today/generate").status_code == 200
    r = client.post("/api/chat", json=ASK)
    assert r.status_code == 429 and r.json()["detail"] == LIMIT_MESSAGE
    assert client.post("/api/brief/today/generate").status_code == 429
    # Everything that is not AI still works.
    assert client.get("/api/inventory").status_code == 200
    info = client.get("/api/demo/info").json()["allowance"]
    assert info["requests"] == 2 and info["requests_limit"] == 2 and info["resets"] == "00:00 UTC"


def test_sathi_counts_toward_the_same_allowance(make_client):
    client = make_client(visitor_daily_requests=1)
    token = client.get("/api/staff").json()[0]["sathi_path"].split("t=", 1)[1]
    ask = {"conversation_id": None, "message": "What do I cook today?"}
    assert client.post(f"/api/sathi/{token}/ask", json=ask).status_code == 200
    assert client.post(f"/api/sathi/{token}/ask", json=ask).status_code == 429


def test_owner_checks_are_not_counted(make_client):
    client = make_client(visitor_daily_requests=1)
    owner = {"X-Admin-Key": ADMIN_KEY}
    for _ in range(3):
        assert client.post("/api/chat", json=ASK, headers=owner).status_code == 200
    assert client.get("/api/demo/info").json()["allowance"]["requests"] == 0
    assert client.post("/api/chat", json=ASK, headers={"X-Admin-Key": "wrong"}).status_code == 200
    assert client.post("/api/chat", json=ASK).status_code == 429


def test_allowance_survives_a_restart_and_resets_the_next_day(make_client, monkeypatch):
    make_client(visitor_daily_requests=1).post("/api/chat", json=ASK)
    again = make_client(visitor_daily_requests=1)  # a new process, same saved file
    assert again.post("/api/chat", json=ASK).status_code == 429
    monkeypatch.setenv("HC_TODAY", "2026-12-11")
    assert again.post("/api/chat", json=ASK).status_code == 200


def test_allowance_counts_cost_and_stops_at_the_usd_limit(make_client):
    make_client(visitor_daily_usd=0.05)
    meter = SpendMeter(3.0)
    tracker = allowance.get_allowance()
    with track_cost() as cost:
        meter.record(SimpleNamespace(input_tokens=10_000, output_tokens=5_000), 2.0, 10.0)  # 0.07 USD
    assert cost[0] == pytest.approx(0.07)
    tracker.add("visitor-a", cost[0])
    assert tracker.usage("visitor-a") == {"requests": 1, "usd": pytest.approx(0.07)}
    with pytest.raises(Exception) as err:
        tracker.check("visitor-a")
    assert getattr(err.value, "status_code", None) == 429
    tracker.check("visitor-b")  # someone else is not affected


def test_cost_outside_a_request_is_not_counted_for_anyone():
    meter = SpendMeter(3.0)
    with track_cost() as cost:
        pass
    meter.record(SimpleNamespace(input_tokens=1000, output_tokens=0), 2.0, 10.0)
    assert cost[0] == 0.0


def test_unreadable_saved_allowance_starts_empty():
    store = MemorySpendStore()
    store.save({"day": "2026-12-10", "visitors": "broken"})
    tracker = DailyAllowance(store)
    tracker.load()
    assert tracker.usage("anyone") == {"requests": 0, "usd": 0.0}


# --- fresh demo data each day --------------------------------------------------------------------

def test_daily_reset_gives_fresh_data_on_a_new_day(make_client, monkeypatch):
    client = make_client(demo_daily_reset=True)
    assert client.get("/api/demo/info").json()["seeded_on"] == "2026-12-10"
    client.post("/api/inventory", json={"name": "kiwi", "quantity": 2, "unit": "pcs"})
    assert "kiwi" in _names(client)
    monkeypatch.setenv("HC_TODAY", "2026-12-11")
    assert "kiwi" not in _names(client)
    assert client.get("/api/demo/info").json()["seeded_on"] == "2026-12-11"


def test_without_daily_reset_the_data_stays(make_client, monkeypatch):
    client = make_client()
    client.post("/api/inventory", json={"name": "kiwi", "quantity": 2, "unit": "pcs"})
    monkeypatch.setenv("HC_TODAY", "2026-12-11")
    assert "kiwi" in _names(client)


def test_daily_reset_at_startup_after_a_sleep(make_client, monkeypatch):
    first = make_client(demo_daily_reset=True)
    first.post("/api/inventory", json={"name": "kiwi", "quantity": 2, "unit": "pcs"})
    monkeypatch.setenv("HC_TODAY", "2026-12-12")
    second = make_client(demo_daily_reset=True)  # the container wakes up on a later day
    assert second.get("/api/demo/info").json()["seeded_on"] == "2026-12-12"
    assert "kiwi" not in _names(second)


def test_admin_reset_records_the_day(make_client, monkeypatch):
    client = make_client()
    monkeypatch.setenv("HC_TODAY", "2026-12-11")
    assert client.post("/api/demo/reset", headers={"X-Admin-Key": ADMIN_KEY}).json() == {"ok": True}
    assert client.get("/api/demo/info").json()["seeded_on"] == "2026-12-11"


# --- start over (visitors) -----------------------------------------------------------------------

def test_visitor_can_start_over_once_in_a_while(make_client):
    client = make_client(demo_passcode="pass-1")
    headers = {"X-Demo-Passcode": "pass-1"}
    assert client.post("/api/demo/start-over").status_code == 401
    client.post("/api/inventory", json={"name": "kiwi", "quantity": 2, "unit": "pcs"}, headers=headers)
    assert client.post("/api/demo/start-over", headers=headers).json() == {"ok": True}
    assert "kiwi" not in [i["name"] for i in client.get("/api/inventory", headers=headers).json()]
    again = client.post("/api/demo/start-over", headers=headers)
    assert again.status_code == 429 and again.json()["detail"] == COOLDOWN_MESSAGE


def test_start_over_keeps_the_ai_budget(make_client):
    client = make_client()
    llm_client.get_meter().record(SimpleNamespace(input_tokens=100_000, output_tokens=0), 2.0, 10.0)
    assert client.post("/api/demo/start-over").json() == {"ok": True}
    assert client.get("/api/health").json()["ai_spent_usd"] == 0.2


def test_start_over_can_be_turned_off(make_client):
    client = make_client(demo_visitor_reset=False)
    assert client.post("/api/demo/start-over").status_code == 403
    assert client.get("/api/demo/info").json()["visitor_reset"] is False


# --- agent steps under a reply -------------------------------------------------------------------

def test_reply_shows_the_steps_the_team_took(client):
    out = client.post("/api/chat", json=ASK).json()["message"]
    assert out["steps"], out
    assert out["steps"][0] == {"agent": "Kitchen", "action": TOOL_LABELS["get_expiring_items"], "ok": True}
    hist = client.get(f"/api/chat/{client.post('/api/chat', json=ASK).json()['conversation_id']}").json()
    assert hist["messages"][1]["steps"] and hist["messages"][0]["steps"] == []


def test_blocked_tool_and_handoff_are_in_the_steps(session, monkeypatch):
    """A guessed amount is refused by code; the step says so. A handoff is a step too."""
    from homechef.llm import agent
    from homechef.llm.client import LLMResult, ToolCall
    from homechef.services.common import get_household, today_for

    replies = iter([
        LLMResult(text="", tool_calls=[
            ToolCall("c1", "get_budget", {"month": None}),
            ToolCall("c2", "add_expense", {"date": None, "amount": 99, "category": "groceries",
                                           "description": "guess"})], response_id="r1"),
        LLMResult(text="", tool_calls=[ToolCall("c3", "handoff", {"agent": "kitchen", "reason": "stock"})],
                  response_id="r2"),
    ])
    monkeypatch.setattr(agent.llm, "respond", lambda *a, **k: next(replies))
    household = get_household(session)
    ctx = agent.ToolContext(session=session, household=household, today=today_for(household),
                            employer_text="Record what we spent on groceries", agent="budget")
    loop = agent.tool_loop("chat", "", [], [], ctx, max_calls=4, handoff_targets={"kitchen"})
    assert loop.handoff == {"agent": "kitchen", "reason": "stock"}
    assert [step_dict(s) for s in ctx.trace] == [
        {"agent": "Budget", "action": TOOL_LABELS["get_budget"], "ok": True},
        {"agent": "Budget", "action": TOOL_LABELS["add_expense"], "ok": False},
        {"agent": "Budget", "action": "Passed the request to the Kitchen agent", "ok": True},
    ]


def test_step_labels_cover_every_tool_and_ignore_unknown_steps():
    assert set(TOOL_LABELS) == TOOL_NAMES
    assert step_dict({"agent": "kitchen", "tool": "handoff", "target": "budget", "ok": True}) == {
        "agent": "Kitchen", "action": "Passed the request to the Budget agent", "ok": True}
    assert step_dict({"agent": "", "tool": "get_today", "ok": True})["agent"] == "HomeChef"
    assert step_dict({"agent": "nobody", "tool": "get_today", "ok": True}) is None
    assert step_dict({"agent": "kitchen", "tool": "drop_tables", "ok": True}) is None
    assert step_dict("not a step") is None

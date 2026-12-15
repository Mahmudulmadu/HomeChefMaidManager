"""Multi-agent orchestration (§11): routing, tools per agent, model tiers, handoffs, limits."""

from __future__ import annotations

import json
import os

import pytest
from sqlmodel import Session, SQLModel, create_engine, text

from homechef import db
from homechef.llm import client as llm
from homechef.llm import orchestrator, router
from homechef.llm.agent import build_instructions, household_facts
from homechef.llm.client import LLMResult, ToolCall
from homechef.llm.fake import INTENT_AGENT, intent_of
from homechef.llm.prompts import agent_instructions, snapshot_block
from homechef.llm.team import AGENTS, TEAM, tools_for
from homechef.llm.tools import TOOL_NAMES, TOOL_SPECS, ToolContext
from homechef.services.common import get_household, today_for

CLEAR = {
    "Plan dinners for the next 3 days using what's expiring": "meal_planner",
    "Rosa was absent yesterday": "staff",
    "Rosa is on leave tomorrow": "staff",
    "Prepare Rosa's pay for this month": "staff",
    "Explain Rosa's salary deduction": "staff",
    "What expires soon?": "kitchen",
    "Add milk to the grocery list": "kitchen",
    "We ran out of eggs": "kitchen",
    "What are today's tasks?": "home",
    "Add a family task: water the plants at 6 pm on Saturdays": "home",
    "Mark laundry as done": "home",
    "Remember that we like quick dinners on weekdays": "home",
    "What do you remember?": "home",
    "Forget quick dinners": "home",
    "What's coming up?": "calendar",
    "Add an event: book club at 6 pm on Friday, 5 guests": "calendar",
    "Plan Sam's birthday dinner": "event_planner",
    "Prepare for the picnic on Saturday": "event_planner",
    "How is our budget this month?": "budget",
    "We spent 45 dollars on groceries today": "budget",
    "Set the eating out budget to 150 dollars": "budget",
    "How much did we spend on transport last month?": "budget",
}
UNCLEAR = ["Hello there", "Thanks!", "What's for dinner today?",
           "Rosa was absent yesterday, and plan dinners for the next 3 days"]


def _chat(client, message, conversation_id=None):
    r = client.post("/api/chat", json={"conversation_id": conversation_id, "message": message})
    assert r.status_code == 200, r.text
    return r.json()


def _keys(message):
    return [a["key"] for a in message["agents"]]


class Scripted:
    """A model that answers from a script; records what each agent was sent."""

    mode = "fake"

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def respond(self, route, instructions, input_items, tools=None, previous_response_id=None):
        self.calls.append({"route": route, "instructions": instructions, "input": input_items,
                           "tools": [t["name"] for t in tools or []]})
        return self.script.pop(0)


def _tool(name, args, n=1):
    return LLMResult(text="", tool_calls=[ToolCall(call_id=f"call_{n}", name=name, arguments=args)],
                     response_id=f"resp_{n}")


@pytest.fixture
def scripted(client):
    holder = {}

    def use(*script):
        holder["model"] = Scripted(script)
        llm.set_client(holder["model"])
        return holder["model"]

    yield use
    llm.set_client(None)


def test_code_rules_route_clear_messages_and_leave_the_rest_to_the_router():
    for message, agent in CLEAR.items():
        assert router.rule_route(message, ["Rosa"]) == agent, message
    for message in UNCLEAR:
        assert router.rule_route(message, ["Rosa"]) is None, message


def test_code_rules_agree_with_the_offline_model():
    """Where the offline model knows a phrase, the rules send it to the agent that has the tools for it."""
    for message, agent in CLEAR.items():
        intent = intent_of(message, ["Rosa"])
        if intent is not None:
            assert INTENT_AGENT[intent] == agent, message


def test_team_covers_every_tool_once_per_purpose():
    assert len(TEAM) == 8 and {a.tier for a in TEAM} == {"fast", "strong"}
    assert {a.key for a in TEAM if a.tier == "strong"} == {"meal_planner", "event_planner"}
    assert set().union(*(set(a.tools) for a in TEAM)) == TOOL_NAMES
    for agent in TEAM:
        specs = tools_for(agent.key)
        assert [t["name"] for t in specs][-1] == "handoff"
        enum = specs[-1]["parameters"]["properties"]["agent"]["enum"]
        assert agent.key not in enum and len(enum) == len(TEAM) - 1
        assert all(t["strict"] and t["parameters"]["additionalProperties"] is False for t in specs)


def test_team_prompts_are_much_smaller_than_one_big_agent(session):
    hh = get_household(session)
    ctx = ToolContext(session=session, household=hh, today=today_for(hh))
    single = len(build_instructions(session, hh, ctx)) + len(json.dumps(TOOL_SPECS))
    snapshot = snapshot_block(**household_facts(session, hh, ctx))
    for agent in TEAM:
        prompt = agent_instructions(key=agent.key, label=agent.label, purpose=agent.purpose,
                                    household_name=hh.name, snapshot=snapshot)
        size = len(prompt) + len(json.dumps(tools_for(agent.key)))
        limit = 0.75 if agent.tier == "strong" else 0.5
        assert size < single * limit, (agent.key, size, single)


def test_a_clear_message_goes_straight_to_one_fast_agent_with_only_its_tools(client):
    out = _chat(client, "Rosa was absent yesterday")
    msg = out["message"]
    assert "absent" in msg["text"] and _keys(msg) == ["staff"]
    assert msg["agents"][0]["label"] == "Staff and pay"
    calls = llm.get_client().calls
    assert [c["route"] for c in calls] == ["chat_fast", "chat_fast"]  # no router call: the rules were sure
    assert set(calls[0]["tools"]) == set(AGENTS["staff"].tools) | {"handoff"}


def test_the_memory_agent_checks_saved_memories_before_suggesting(client):
    # Live test 2026-12-15: the fast model re-proposed "quick weekday dinners" although it was saved.
    msg = _chat(client, "Remember that we like quick dinners on weekdays")["message"]
    assert _keys(msg) == ["home"]
    first = llm.get_client().calls[0]
    assert "Weekday dinners should take 30 minutes or less." in first["instructions"]  # the saved memory
    assert "already remembered" in first["instructions"]  # the rule: no duplicate suggestion
    suggest = next(t for t in TOOL_SPECS if t["name"] == "suggest_memory")
    assert "already says" in suggest["description"]


def test_planners_use_the_strong_model(client):
    msg = _chat(client, "Plan dinners for the next 3 days using what's expiring")["message"]
    assert _keys(msg) == ["meal_planner"] and msg["cards"][0]["kind"] == "meal_plan"
    calls = llm.get_client().calls
    assert {c["route"] for c in calls} == {"chat"}
    assert "plan_meals" in calls[0]["tools"] and "record_attendance" not in calls[0]["tools"]


def test_the_router_splits_a_message_with_two_parts(client):
    msg = _chat(client, "Rosa was absent yesterday, and plan dinners for the next 2 days")["message"]
    assert _keys(msg) == ["staff", "meal_planner"]
    assert "absent" in msg["text"] and [c["kind"] for c in msg["cards"]] == ["meal_plan"]
    assert len(msg["cards"][0]["details"]["meals"]) == 2
    calls = llm.get_client().calls
    assert calls[0]["route"] == "router" and calls[0]["tools"] == ["route"]
    assert [c["route"] for c in calls[1:]] == ["chat_fast", "chat_fast", "chat", "chat", "chat"]
    staff_id = client.get("/api/staff").json()[0]["id"]
    days = client.get(f"/api/staff/{staff_id}/attendance?month=2026-12").json()["days"]
    assert next(d for d in days if d["date"] == "2026-12-09")["status"] == "absent"


def test_an_unclear_message_goes_through_the_router_to_the_concierge(client):
    msg = _chat(client, "Hello there")["message"]
    assert "I can help with" in msg["text"] and _keys(msg) == ["concierge"]
    assert [c["route"] for c in llm.get_client().calls] == ["router", "chat_fast"]


def test_a_follow_up_goes_back_to_the_previous_agent(client):
    first = _chat(client, "Rosa was absent yesterday")
    follow = _chat(client, "Thanks!", first["conversation_id"])["message"]
    assert _keys(follow) == ["staff"]
    router_call = next(c for c in llm.get_client().calls if c["route"] == "router")
    assert "The previous reply came from: staff." in router_call["instructions"]


def test_an_agent_hands_off_what_it_cannot_do(client):
    """The rules send this to the kitchen (it mentions what expires); the kitchen passes the planning on."""
    msg = _chat(client, "Use the expiring spinach in tomorrow's lunch")["message"]
    assert _keys(msg) == ["kitchen", "meal_planner"]
    card = msg["cards"][0]
    assert card["kind"] == "meal_plan" and {m["slot"] for m in card["details"]["meals"]} == {"lunch"}
    planner_call = next(c for c in llm.get_client().calls if c["route"] == "chat")
    assert "The Kitchen agent passed this to you" in planner_call["instructions"]


def test_no_handoff_back_and_no_foreign_tools(client, scripted):
    model = scripted(
        _tool("handoff", {"agent": "meal_planner", "reason": "plan lunch"}, 1),      # kitchen
        _tool("record_attendance", {"staff_name": "Rosa", "local_date": "2026-12-10",
                                    "status": "absent", "note": None}, 2),           # planner: not its tool
        _tool("handoff", {"agent": "kitchen", "reason": "back to you"}, 3),           # planner: kitchen already ran
        LLMResult(text="Here is what I can do.", response_id="resp_4"),
    )
    msg = _chat(client, "We ran out of eggs")["message"]
    assert _keys(msg) == ["kitchen", "meal_planner"] and msg["text"] == "Here is what I can do."
    outputs = [json.loads(c["input"][0]["output"]) for c in model.calls[2:]]
    assert "not one of your tools" in outputs[0]["error"]
    assert "cannot hand off to 'kitchen'" in outputs[1]["error"]
    staff_id = client.get("/api/staff").json()[0]["id"]
    days = client.get(f"/api/staff/{staff_id}/attendance?month=2026-12").json()["days"]
    assert next(d for d in days if d["date"] == "2026-12-10")["status"] != "absent"


def test_a_bad_router_answer_falls_back_to_the_concierge(client, scripted):
    model = scripted(LLMResult(text="I think kitchen", response_id="r1"),
                     LLMResult(text="Hello! How can I help?", response_id="r2"))
    msg = _chat(client, "Hello there")["message"]
    assert _keys(msg) == ["concierge"] and msg["text"] == "Hello! How can I help?"
    assert [c["route"] for c in model.calls] == ["router", "chat_fast"]


def test_a_turn_has_a_call_limit(client, scripted):
    scripted(*[_tool("get_today", {}, n) for n in range(1, 20)])
    msg = _chat(client, "What are today's tasks?")["message"]
    assert msg["text"].startswith("I could not finish that in time")
    assert len(llm.get_client().calls) == orchestrator.MAX_AGENT_CALLS


def test_budget_stop_is_reported_once(client, scripted):
    class Broke:
        mode = "fake"

        def respond(self, *args, **kwargs):
            raise llm.LLMError("budget")

    llm.set_client(Broke())
    msg = _chat(client, "Hello there")["message"]
    assert msg["text"] == llm.MSG_BUDGET and msg["agents"] == []


def test_single_agent_mode_still_works(make_client):
    c = make_client(agent_mode="single")
    msg = _chat(c, "Rosa was absent yesterday")["message"]
    assert "absent" in msg["text"] and msg["agents"] == []
    calls = llm.get_client().calls
    assert {x["route"] for x in calls} == {"chat"} and len(calls[0]["tools"]) == len(TOOL_SPECS)


def test_the_team_endpoint_and_saved_agents(client):
    team = client.get("/api/agents").json()
    assert team["mode"] == "multi" and [a["key"] for a in team["agents"]] == [a.key for a in TEAM]
    out = _chat(client, "What's coming up?")
    history = client.get(f"/api/chat/{out['conversation_id']}").json()["messages"]
    assert history[0]["agents"] == [] and _keys(history[1]) == ["calendar"]


def test_no_tracing_service_is_used():
    assert os.environ["LANGSMITH_TRACING"] == "false" and os.environ["LANGCHAIN_TRACING_V2"] == "false"


def test_old_database_gets_the_agents_column(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE message DROP COLUMN agents"))
        conn.execute(text("INSERT INTO conversation (household_id, audience, created_at) "
                          "VALUES (1, 'employer', '2026-12-10 08:00:00')"))
        conn.execute(text("INSERT INTO message (conversation_id, role, text, proposal_ids, created_at) "
                          "VALUES (1, 'assistant', 'Hi', '[]', '2026-12-10 08:00:00')"))
    assert db.add_missing_columns(engine) == ["message.agents"]
    with Session(engine) as s:
        from homechef.models import Message

        assert s.get(Message, 1).agents == []
    engine.dispose()

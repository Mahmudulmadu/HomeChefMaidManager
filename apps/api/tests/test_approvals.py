from sqlmodel import select

from homechef.llm.tools import TOOL_SPECS, ToolContext, dispatch
from homechef.models import GroceryList, MealPlan, Proposal
from homechef.services.common import get_household, today_for


def _ctx(session):
    hh = get_household(session)
    return ToolContext(session=session, household=hh, today=today_for(hh))


def _walk(schema):
    if isinstance(schema, dict):
        if schema.get("type") == "object":
            yield schema
        for value in schema.values():
            yield from _walk(value)
    elif isinstance(schema, list):
        for value in schema:
            yield from _walk(value)


def test_tool_schemas_are_strict():
    assert len(TOOL_SPECS) == 25
    for tool in TOOL_SPECS:
        assert tool["type"] == "function" and tool["strict"] is True
        assert set(tool) == {"type", "name", "description", "parameters", "strict"}
        for obj in _walk(tool["parameters"]):
            assert obj["additionalProperties"] is False
            assert sorted(obj["required"]) == sorted(obj["properties"])


def test_no_tool_can_approve(session):
    names = {t["name"] for t in TOOL_SPECS}
    assert not any("approve" in n or "reject" in n for n in names)
    out = dispatch(_ctx(session), "approve_proposal", {"proposal_id": 1})
    assert "error" in out


def _plan(session, day="2026-12-11"):
    recipes = dispatch(_ctx(session), "search_recipes", {"query": "lentil", "max_results": 1})["recipes"]
    return dispatch(_ctx(session), "plan_meals", {
        "from_date": day, "to_date": day, "notes": None,
        "meals": [{"date": day, "slot": "dinner", "recipe_id": recipes[0]["id"], "servings": 4, "why": "Cheap"}]})


def test_plan_meals_only_creates_a_pending_proposal(session):
    out = _plan(session)
    proposal = session.get(Proposal, out["proposal_id"])
    assert proposal.status == "pending" and proposal.kind == "meal_plan"
    # Every tool, called with whatever, leaves it pending.
    for spec in TOOL_SPECS:
        if spec["name"] != "plan_meals":
            dispatch(_ctx(session), spec["name"], {})
    session.refresh(proposal)
    assert proposal.status == "pending"


def test_human_approval_side_effects_and_409(client, session):
    out = _plan(session, "2026-12-11")
    pid = out["proposal_id"]
    old_plan = session.exec(select(MealPlan).where(MealPlan.status == "approved")).one()
    r = client.post(f"/api/approvals/{pid}/approve")
    assert r.status_code == 200
    card = r.json()
    assert card["status"] == "approved" and card["decided_at"]
    session.expire_all()
    assert session.get(MealPlan, old_plan.id).status == "superseded"  # overlapped on 11 Dec
    lists = session.exec(select(GroceryList)).all()
    active = [gl for gl in lists if gl.status == "active"]
    assert len(active) == 1 and active[0].meal_plan_id is not None
    assert client.post(f"/api/approvals/{pid}/approve").status_code == 409
    assert client.post(f"/api/approvals/{pid}/reject").status_code == 409
    assert client.post("/api/approvals/9999/approve").status_code == 404
    current = client.get("/api/meal-plan/current").json()
    assert current["from_date"] == "2026-12-11"


def test_reject_leaves_plans_alone(client, session):
    pid = _plan(session)["proposal_id"]
    r = client.post(f"/api/approvals/{pid}/reject")
    assert r.json()["status"] == "rejected"
    assert client.get("/api/meal-plan/current").json()["from_date"] == "2026-12-10"
    assert client.get("/api/approvals?status=pending").json() == []

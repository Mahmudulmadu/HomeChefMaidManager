"""Feature: household budget and expenses. Totals, projections and warnings are computed in code."""

from __future__ import annotations

import pytest
from sqlmodel import select

from homechef.errors import ServiceError
from homechef.llm.tools import ToolContext, dispatch
from homechef.models import Expense, PayRun
from homechef.services import brief, budget
from homechef.services.common import get_household, today_for

TODAY = "2026-12-10"  # day 10 of 31


def _budget(client, month=None):
    r = client.get("/api/budget", params={"month": month} if month else None)
    assert r.status_code == 200, r.text
    return r.json()


def _row(summary, category):
    return next(c for c in summary["categories"] if c["category"] == category)


def _chat(client, message):
    r = client.post("/api/chat", json={"conversation_id": None, "message": message})
    assert r.status_code == 200, r.text
    return r.json()["message"]


def _ctx(session):
    hh = get_household(session)
    return ToolContext(session=session, household=hh, today=today_for(hh))


# ---------- the month in numbers ----------

def test_seeded_month_summary(client):
    s = _budget(client)
    assert s["month"] == "2026-12" and s["label"] == "December 2026" and s["current"]
    assert s["days_in_month"] == 31 and s["days_elapsed"] == 10
    assert s["total_spent_minor"] == 73730 and s["total_limit_minor"] == 214000 and s["expense_count"] == 8
    assert s["total_status"] == "ok" and s["projected_total_minor"] == 206610
    assert s["previous_total_minor"] == 178630
    assert [p["month"] for p in s["trend"]] == ["2026-09", "2026-10", "2026-11", "2026-12"]
    assert s["trend"][-1]["total_spent_minor"] == 73730 and s["trend"][-2]["total_spent_minor"] == 178630
    assert len(s["category_options"]) == 9 and s["limits"]["groceries"] == 60000

    groceries = _row(s, "groceries")
    # 3-month average 59053; projection = spent + average x 21 of 31 days still to come
    assert groceries["spent_minor"] == 34430 and groceries["average_minor"] == 59053
    assert groceries["projected_minor"] == 34430 + round(59053 * 21 / 31) == 74434
    assert groceries["status"] == "pace" and groceries["used_pct"] == 57

    eating_out = _row(s, "eating_out")
    assert eating_out["status"] == "over" and eating_out["unusual"]
    bills = _row(s, "bills")
    assert bills["projected_minor"] is None  # lumpy categories are never projected

    levels = [i["level"] for i in s["insights"]]
    assert levels == sorted(levels, key=budget.LEVEL_ORDER.__getitem__)
    first, second = s["insights"][:2]
    assert first["level"] == "bad" and first["category"] == "eating_out"
    assert first["text"] == "Eating out is over budget: USD 133.00 of USD 120.00."
    assert first["tip"] == budget.SAVING_TIPS["eating_out"]
    assert second["level"] == "warn" and second["category"] == "groceries" and "USD 744.34" in second["text"]


def test_past_month_and_pay_run_entries(client):
    s = _budget(client, "2026-11")
    assert not s["current"] and s["projected_total_minor"] is None and s["expense_count"] == 19
    staff = _row(s, "staff")
    assert staff["spent_minor"] == 60000 and staff["status"] == "ok"  # "near" only while the month runs
    assert [i["level"] for i in s["insights"]] == ["info"]
    assert "November 2026 finished USD 353.70 under the total budget" in s["insights"][0]["text"]

    entries = client.get("/api/expenses", params={"month": "2026-11", "category": "staff"}).json()
    assert len(entries) == 1
    pay = entries[0]
    assert pay["locked"] and pay["source"] == "pay_run" and pay["date"] == "2026-11-30"
    assert pay["description"] == "Rosa's pay for November 2026" and pay["category_label"] == "Staff pay"
    assert client.patch(f"/api/expenses/{pay['id']}", json={"amount_minor": 1}).status_code == 409
    assert client.delete(f"/api/expenses/{pay['id']}").status_code == 409


def test_month_validation(client):
    assert client.get("/api/budget", params={"month": "2027-01"}).status_code == 422
    assert client.get("/api/budget", params={"month": "2026-13"}).status_code == 422
    assert client.get("/api/expenses", params={"month": "Dec"}).status_code == 422
    assert client.get("/api/expenses", params={"category": "holidays"}).status_code == 400
    empty = _budget(client, "2025-01")
    assert empty["total_spent_minor"] == 0 and empty["expense_count"] == 0


def test_linear_projection_without_history(client, monkeypatch):
    monkeypatch.setenv("HC_TODAY", "2026-12-20")
    r = client.post("/api/expenses", json={"date": "2026-12-01", "amount_minor": 6000, "category": "other",
                                           "description": "Gift wrap and cards"})
    assert r.status_code == 200, r.text
    other = _row(_budget(client), "other")
    # no 2 months of history: a straight line from day 14 on (6000 over 20 days of 31)
    assert other["average_minor"] is None and other["projected_minor"] == 9300
    assert other["status"] == "pace"


# ---------- expenses ----------

def test_expense_crud_and_validation(client):
    r = client.post("/api/expenses", json={"amount_minor": 4550, "category": "grocery", "description": ""})
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["date"] == TODAY and e["category"] == "groceries" and e["description"] == "Groceries"
    assert e["source"] == "manual" and not e["locked"]

    r = client.patch(f"/api/expenses/{e['id']}", json={"amount_minor": 5000, "category": "eating out",
                                                         "description": "Lunch at the mall"})
    assert r.status_code == 200 and r.json()["category"] == "eating_out" and r.json()["amount_minor"] == 5000
    assert client.delete(f"/api/expenses/{e['id']}").status_code == 204
    assert client.delete(f"/api/expenses/{e['id']}").status_code == 404

    bad = [
        {"date": "2026-12-11", "amount_minor": 100, "category": "other"},   # the future
        {"date": "2025-10-01", "amount_minor": 100, "category": "other"},   # more than 400 days back
        {"amount_minor": 100, "category": "holidays"},                      # unknown category
    ]
    for body in bad:
        assert client.post("/api/expenses", json=body).status_code == 400, body
    for body in ({"amount_minor": 0, "category": "other"}, {"amount_minor": 100, "category": "other",
                                                             "description": "x" * 81}):
        assert client.post("/api/expenses", json=body).status_code == 422, body


def test_amounts_and_categories():
    assert budget.amount_to_minor("45.505", "USD") == 4551  # half up
    assert budget.amount_to_minor(45, "USD") == 4500
    for bad in (0, -5, True, "abc", 100_001):
        with pytest.raises(ServiceError):
            budget.amount_to_minor(bad, "USD")
    assert budget.clean_category("Bills and utilities") == "bills"
    assert budget.clean_category("Eating-out") == "eating_out"
    assert budget.guess_category("Taxi to school") == "transport"
    assert budget.guess_category("Pizza delivery") == "eating_out"
    assert budget.guess_category("Something") == "other"


def test_limits(client):
    r = client.put("/api/budget/limits/eating%20out", json={"monthly_limit_minor": 15000})
    assert r.status_code == 200 and r.json() == {"category": "eating_out", "monthly_limit_minor": 15000}
    assert _row(_budget(client), "eating_out")["status"] == "near"  # 13300 of 15000
    assert client.put("/api/budget/limits/eating_out", json={"monthly_limit_minor": 0}).json()[
        "monthly_limit_minor"] is None
    s = _budget(client)
    assert "eating_out" not in s["limits"] and _row(s, "eating_out")["status"] == "no_limit"
    assert client.put("/api/budget/limits/holidays", json={"monthly_limit_minor": 100}).status_code == 400


def test_approved_pay_becomes_a_locked_staff_expense(client, session):
    sid = client.get("/api/staff").json()[0]["id"]
    card = client.post(f"/api/staff/{sid}/pay-runs", json={"month": "2026-12", "adjustments_minor": None,
                                                          "adjustment_note": None}).json()
    before = _row(_budget(client), "staff")["spent_minor"]
    assert client.post(f"/api/approvals/{card['id']}/approve").json()["status"] == "approved"
    entries = client.get("/api/expenses", params={"category": "staff"}).json()
    assert len(entries) == 1 and entries[0]["locked"] and entries[0]["date"] == TODAY
    assert _row(_budget(client), "staff")["spent_minor"] == before + card["details"]["net_minor"]

    # recording the same pay run again changes nothing
    hh = get_household(session)
    run = session.exec(select(PayRun).where(PayRun.period == "2026-12")).one()
    budget.record_pay_run(session, hh, run, today_for(hh))
    session.commit()
    assert len(session.exec(select(Expense).where(Expense.pay_run_id == run.id)).all()) == 1


# ---------- the AI ----------

def test_chat_budget_overview(client):
    msg = _chat(client, "How is our budget this month?")
    assert [a["key"] for a in msg["agents"]] == ["budget"]
    assert "December 2026: USD 737.30 spent of the USD 2,140.00 budget" in msg["text"]
    assert "Eating out is over budget" in msg["text"]


def test_chat_records_spending(client):
    msg = _chat(client, "We spent 45 dollars on groceries today")
    assert [a["key"] for a in msg["agents"]] == ["budget"]
    assert msg["text"].startswith("Recorded: USD 45.00 for Groceries (Groceries) on 2026-12-10.")
    added = [e for e in client.get("/api/expenses").json() if e["source"] == "chat"]
    assert len(added) == 1 and added[0]["amount_minor"] == 4500 and added[0]["category"] == "groceries"


def test_chat_sets_budget_and_reads_a_category(client):
    msg = _chat(client, "Set the eating out budget to 150 dollars")
    assert msg["text"] == "The Eating out budget is now USD 150.00 a month."
    assert _budget(client)["limits"]["eating_out"] == 15000
    msg = _chat(client, "How much did we spend on transport last month?")
    assert msg["text"].startswith("Transport in November 2026: USD 145.70 across 4 entries.")


def test_ai_records_only_an_amount_the_employer_wrote(client, session):
    hh = get_household(session)
    count = len(client.get("/api/expenses").json())
    unstated = ToolContext(session=session, household=hh, today=today_for(hh),
                           employer_text="We paid the electricity bill")
    res = dispatch(unstated, "add_expense", {"date": None, "amount": 124, "category": "bills",
                                             "description": "Electricity"})
    assert "has not written this amount" in res["error"]
    assert len(client.get("/api/expenses").json()) == count  # nothing recorded
    # Stated earlier in the same chat ("$1,240.50"), confirmed in the next message: recorded.
    stated = ToolContext(session=session, household=hh, today=today_for(hh),
                         employer_text="We paid the electricity bill\nIt was $1,240.50")
    res = dispatch(stated, "add_expense", {"date": None, "amount": 1240.5, "category": "bills",
                                           "description": "Electricity"})
    assert res["added"] is True and res["amount"] == "USD 1,240.50"


def test_chat_passes_the_employers_words_to_the_tools(client):
    msg = _chat(client, "We spent 45 dollars on groceries today")  # the fake model records 45: stated, so allowed
    assert msg["text"].startswith("Recorded: USD 45.00")


def test_tools_guard_staff_pay_and_future_months(session):
    ctx = _ctx(session)
    res = dispatch(ctx, "add_expense", {"date": None, "amount": 600, "category": "staff", "description": "Pay"})
    assert "approves a pay run" in res["error"]
    assert "not started" in dispatch(ctx, "get_budget", {"month": "2027-02"})["error"]
    res = dispatch(ctx, "set_budget", {"category": "transport", "monthly_limit": 200})
    assert res == {"category": "Transport", "monthly_budget": "USD 200.00"}
    res = dispatch(ctx, "get_budget", {"month": None})
    assert res["total_spent"] == "USD 737.30" and any("Saving idea:" in t for t in res["insights"])
    res = dispatch(ctx, "get_expenses", {"month": "2026-11", "category": "staff"})
    assert res["count"] == 1 and res["expenses"][0]["from_pay_run"]


def test_single_agent_mode_has_the_budget_tools(make_client):
    client = make_client(agent_mode="single")
    msg = _chat(client, "How is our budget this month?")
    assert "Eating out is over budget" in msg["text"]


def test_brief_mentions_the_budget(client, session):
    hh = get_household(session)
    facts = brief.compute_facts(session, hh, today_for(hh))
    money = facts["budget_this_month"]
    assert money["spent"] == "USD 737.30" and money["budget"] == "USD 2,140.00"
    assert money["warnings"][0].startswith("Eating out is over budget")
    assert money["saving_idea"] == budget.SAVING_TIPS["eating_out"]
    text = brief.template_text(facts)
    assert "- Budget: Eating out is over budget: USD 133.00 of USD 120.00." in text
    assert len([line for line in text.splitlines() if line.startswith("- ")]) <= brief.MAX_LINES

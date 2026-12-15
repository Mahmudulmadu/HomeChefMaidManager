"""Feature: family calendar and events (guests, school events, birthdays) and the AI's prep plan."""

from __future__ import annotations

import json

from sqlmodel import select

from homechef.llm.tools import ToolContext, dispatch
from homechef.models import Proposal, Recipe
from homechef.services.common import get_household, today_for

TODAY = "2026-12-10"  # Thursday; Rosa's weekly day off is Sunday
CONCERT = "2026-12-15"  # Tuesday
BIRTHDAY = "2026-12-19"  # Saturday: 6 guests, one allergic to tree nuts


def _ctx(session):
    hh = get_household(session)
    return ToolContext(session=session, household=hh, today=today_for(hh))


def _events(client):
    r = client.get("/api/events")
    assert r.status_code == 200, r.text
    return r.json()


def _event(client, title):
    return next(e for e in _events(client) if e["title"] == title)


def _chat(client, message):
    r = client.post("/api/chat", json={"conversation_id": None, "message": message})
    assert r.status_code == 200, r.text
    return r.json()["message"]


def _recipe(session, name):
    return session.exec(select(Recipe).where(Recipe.name == name)).one()


def _new_event(client, **fields):
    body = {"title": "Book club", "date": "2026-12-18", "time": "18:00", "kind": "guests", "guests": 4,
            "guest_allergies": [], "notes": ""}
    body.update(fields)
    r = client.post("/api/events", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _plan(session, event_id, checklist=None, menu=None, extras=None):
    return dispatch(_ctx(session), "plan_event", {
        "event_id": event_id, "notes": None, "extras": extras or [],
        "checklist": checklist if checklist is not None else [
            {"title": "Buy the food", "due_date": "2026-12-17", "time": "10:00", "assignee": "family"}],
        "menu": menu or []})


def test_seeded_calendar_in_order(client):
    events = _events(client)
    assert [e["title"] for e in events] == ["Mia's school concert", "Sam's birthday dinner"]
    concert, birthday = events
    assert concert["date"] == CONCERT and concert["kind"] == "school" and concert["days_until"] == 5
    assert concert["total"] == 1 and concert["tasks"][0]["title"] == "Iron Mia's concert outfit"
    assert concert["tasks"][0]["due_date"] == "2026-12-14" and concert["tasks"][0]["source"] == "manual"
    assert birthday["date"] == BIRTHDAY and birthday["guests"] == 6 and birthday["guest_allergies"] == ["tree_nut"]
    assert birthday["plan"] is None and birthday["total"] == 0


def test_add_event_rules(client):
    assert _new_event(client, guest_allergies=["Nuts", "dairy"])["guest_allergies"] == ["peanut", "tree_nut", "milk"]
    bad = [({"date": "2026-12-09"}, "in the past"), ({"date": "2028-01-01"}, "a year ahead"),
           ({"time": "25:00"}, "HH:MM"), ({"guest_allergies": ["chocolate"]}, "Unknown allergy"),
           ({"title": "   "}, "title")]
    for fields, words in bad:
        body = {"title": "Party", "date": "2026-12-20", **fields}
        r = client.post("/api/events", json=body)
        assert r.status_code == 400 and words in r.json()["detail"], (fields, r.text)
    too_many = client.post("/api/events", json={"title": "Big party", "date": "2026-12-20", "guests": 51})
    assert too_many.status_code == 422
    dup = client.post("/api/events", json={"title": "book CLUB", "date": "2026-12-18"})
    assert dup.status_code == 409


def test_edit_and_delete_event(client, session):
    event = _new_event(client)
    r = client.patch(f"/api/events/{event['id']}", json={"guests": 6, "time": "", "notes": "Bring board games"})
    assert r.status_code == 200 and r.json()["guests"] == 6 and r.json()["time"] == ""
    task = client.post(f"/api/events/{event['id']}/tasks",
                       json={"title": "Buy snacks", "due_date": "2026-12-17", "time": "17:00"}).json()
    r = client.patch(f"/api/events/{event['id']}", json={"date": "2026-12-16"})
    assert r.status_code == 400 and "Buy snacks" in r.json()["detail"]  # an open task would be after the event
    assert client.delete(f"/api/events/{event['id']}").status_code == 204
    assert all(e["id"] != event["id"] for e in _events(client))
    assert client.put(f"/api/events/tasks/{task['id']}/done", json={"done": True}).status_code == 404


def test_prep_tasks_by_hand_respect_the_helper(client, token):
    event = _new_event(client, date="2026-12-14")  # Monday
    url = f"/api/events/{event['id']}/tasks"
    for body, words in [({"due_date": "2026-12-15"}, "after the event"), ({"due_date": "2026-12-09"}, "past"),
                        ({"due_date": "2026-12-13", "assignee": "staff"}, "weekly day off")]:
        r = client.post(url, json={"title": "Prep", "time": "10:00", **body})
        assert r.status_code == 400 and words in r.json()["detail"], r.text
    for n in range(4):
        r = client.post(url, json={"title": f"Staff prep {n}", "due_date": "2026-12-11", "time": "10:00",
                                   "assignee": "staff"})
        assert r.status_code == 200, r.text
    r = client.post(url, json={"title": "Staff prep 5", "due_date": "2026-12-11", "time": "11:00", "assignee": "staff"})
    assert r.status_code == 400 and "Too many staff tasks" in r.json()["detail"]
    client.post(url, json={"title": "Family prep", "due_date": "2026-12-11", "time": "12:00", "assignee": "family"})

    # On its due date a prep task joins the family's checklist and, for the staff, the Day Sheet.
    day = client.get("/api/tasks/day", params={"date": "2026-12-11"}).json()
    prep = [t for t in day["tasks"] if t["event_id"] == event["id"]]
    assert len(prep) == 5 and all(t["event_title"] == "Book club" for t in prep)
    first = prep[0]
    assert client.put(f"/api/events/tasks/{first['id']}/done", json={"done": True}).json()["done"] is True
    after = client.get("/api/tasks/day", params={"date": "2026-12-11"}).json()
    assert after["done_count"] == day["done_count"] + 1


def test_plan_event_is_only_a_proposal_and_checks_allergies(client, session):
    birthday = _event(client, "Sam's birthday dinner")
    curry = _recipe(session, "Chicken and spinach curry")
    out = _plan(session, birthday["id"], menu=[{"recipe_id": curry.id, "servings": None}],
                extras=[{"name": "Balloons", "quantity": 10, "unit": "pcs"}])
    assert "error" not in out, out
    proposal = session.get(Proposal, out["proposal_id"])
    assert proposal.kind == "event_plan" and proposal.status == "pending"
    d = proposal.payload
    assert d["menu"][0]["servings"] == 9  # 3 members + 6 guests
    assert any(g["name"] == "balloon" and g["quantity"] == 10 for g in d["grocery"])
    assert "guests (tree nut)" in d["allergy_check"]["notes"][0] and "Mia (peanut)" in d["allergy_check"]["notes"][0]
    assert _event(client, "Sam's birthday dinner")["plan"] is None  # nothing changes before approval

    # A guest's allergy blocks a dish, like a member's does.
    party = _new_event(client, title="Cheese night", guest_allergies=["milk"])
    pasta = _recipe(session, "Creamy mushroom pasta")
    bad = _plan(session, party["id"], menu=[{"recipe_id": pasta.id, "servings": 6}])
    assert "Allergy conflict" in bad["error"] and "a guest is allergic to milk" in bad["error"]
    nuts = _plan(session, party["id"], extras=[{"name": "peanut cookies", "quantity": 1, "unit": "pcs"}])
    assert "Allergy conflict" in nuts["error"] and "Mia" in nuts["error"]


def test_plan_event_keeps_the_helpers_day_off_and_load_fair(client, session):
    birthday = _event(client, "Sam's birthday dinner")
    sunday = _plan(session, birthday["id"], checklist=[
        {"title": "Clean the house", "due_date": "2026-12-13", "time": "10:00", "assignee": "staff"}])
    assert "weekly day off" in sunday["error"]
    busy = _plan(session, birthday["id"], checklist=[
        {"title": f"Job {n}", "due_date": "2026-12-18", "time": "10:00", "assignee": "staff"} for n in range(5)])
    assert "Too many staff tasks" in busy["error"]
    late = _plan(session, birthday["id"], checklist=[
        {"title": "Tidy up", "due_date": "2026-12-20", "time": "10:00", "assignee": "family"}])
    assert "after the event" in late["error"]
    assert "Unknown event_id" in _plan(session, 999)["error"]
    assert "error" in dispatch(_ctx(session), "plan_event", {})
    assert "error" in dispatch(_ctx(session), "add_event", {})


def test_approving_a_plan_fills_checklists_day_sheet_and_grocery_list(client, session, token, monkeypatch):
    birthday = _event(client, "Sam's birthday dinner")
    curry = _recipe(session, "Chicken and spinach curry")
    out = _plan(session, birthday["id"], menu=[{"recipe_id": curry.id, "servings": None}], checklist=[
        {"title": "Buy the food", "due_date": "2026-12-17", "time": "10:00", "assignee": "family"},
        {"title": "Cook the curry", "due_date": BIRTHDAY, "time": "17:00", "assignee": "staff"}],
        extras=[{"name": "birthday candles", "quantity": 1, "unit": "pcs"}])
    r = client.post(f"/api/approvals/{out['proposal_id']}/approve")
    assert r.status_code == 200 and r.json()["status"] == "approved"
    event = _event(client, "Sam's birthday dinner")
    assert event["plan"]["menu"][0]["recipe_name"] == "Chicken and spinach curry" and event["plan"]["warnings"] == []
    assert [t["title"] for t in event["tasks"]] == ["Buy the food", "Cook the curry"]
    grocery = client.get("/api/grocery-list/current").json()["items"]
    shopping = [i for i in grocery if i["source"] == "event"]
    assert any(i["name"] == "birthday candle" for i in shopping) and len(shopping) >= 2

    monkeypatch.setenv("HC_TODAY", BIRTHDAY)
    sheet = client.get(f"/api/sathi/{token}/day-sheet").json()
    prep = [t for t in sheet["tasks"] if t["kind"] == "event"]
    assert [t["title"] for t in prep] == ["Cook the curry"] and prep[0]["notes"] == "For Sam's birthday dinner."
    dish = next(m for m in sheet["meals"] if m["slot"] == "event")
    assert dish["recipe_name"] == "Chicken and spinach curry" and dish["event"] == "Sam's birthday dinner"
    assert dish["servings"] == 9 and dish["allergy_warnings"] == []
    assert any("A guest at Sam's birthday dinner is allergic to tree nuts" in a for a in sheet["allergy_alerts"])
    assert "friend is allergic" not in json.dumps(sheet)  # the event notes stay with the family


def test_a_newer_plan_replaces_open_work_and_allergy_changes_block_approval(client, session):
    birthday = _event(client, "Sam's birthday dinner")
    first = _plan(session, birthday["id"], extras=[{"name": "balloons", "quantity": 10, "unit": "pcs"}], checklist=[
        {"title": "Buy balloons", "due_date": "2026-12-17", "time": "10:00", "assignee": "family"},
        {"title": "Send invitations", "due_date": "2026-12-11", "time": "20:00", "assignee": "family"}])
    client.post(f"/api/approvals/{first['proposal_id']}/approve")
    sent = next(t for t in _event(client, "Sam's birthday dinner")["tasks"] if t["title"] == "Send invitations")
    client.put(f"/api/events/tasks/{sent['id']}/done", json={"done": True})

    second = _plan(session, birthday["id"], checklist=[
        {"title": "Buy flowers", "due_date": "2026-12-18", "time": "10:00", "assignee": "family"}])
    assert client.post(f"/api/approvals/{second['proposal_id']}/approve").status_code == 200
    titles = sorted(t["title"] for t in _event(client, "Sam's birthday dinner")["tasks"])
    assert titles == ["Buy flowers", "Send invitations"]  # the done task stays; the open one was replaced
    grocery = client.get("/api/grocery-list/current").json()["items"]
    assert not any(i["name"] == "balloon" for i in grocery)  # unbought shopping of the old plan is gone

    pasta = _recipe(session, "Creamy mushroom pasta")
    third = _plan(session, birthday["id"], menu=[{"recipe_id": pasta.id, "servings": 9}])
    assert "error" not in third
    client.patch(f"/api/events/{birthday['id']}", json={"guest_allergies": ["tree_nut", "milk"]})
    r = client.post(f"/api/approvals/{third['proposal_id']}/approve")
    assert r.status_code == 409 and "Allergies changed" in r.json()["detail"]


def test_deleting_an_event_removes_its_tasks_and_unbought_shopping(client, session):
    event = _new_event(client, title="Games night")
    out = _plan(session, event["id"], extras=[{"name": "paper plates", "quantity": 2, "unit": "pcs"},
                                               {"name": "lemonade", "quantity": 2, "unit": "l"}])
    client.post(f"/api/approvals/{out['proposal_id']}/approve")
    items = [i for i in client.get("/api/grocery-list/current").json()["items"] if i["source"] == "event"]
    assert {i["name"] for i in items} == {"paper plate", "lemonade"}
    bought = next(i for i in items if i["name"] == "lemonade")
    client.patch(f"/api/grocery-list/items/{bought['id']}", json={"checked": True})
    stale = _plan(session, event["id"])
    assert client.delete(f"/api/events/{event['id']}").status_code == 204
    left = {i["name"] for i in client.get("/api/grocery-list/current").json()["items"] if i["source"] == "event"}
    assert left == {"lemonade"}  # bought items stay on the list
    r = client.post(f"/api/approvals/{stale['proposal_id']}/approve")
    assert r.status_code == 409 and "deleted" in r.json()["detail"]


def test_chat_adds_lists_and_plans_events(client):
    msg = _chat(client, "Add an event: book club at 6 pm on Friday, 5 guests, one is allergic to nuts")
    assert "Added to the calendar" in msg["text"], msg["text"]
    club = _event(client, "Book club")
    assert club["date"] == "2026-12-11" and club["time"] == "18:00" and club["guests"] == 5
    assert club["guest_allergies"] == ["peanut", "tree_nut"] and club["kind"] == "guests"

    listing = _chat(client, "What's coming up?")["text"]
    assert "Book club" in listing and "Sam's birthday dinner" in listing and "not planned yet" in listing

    reply = _chat(client, "Plan Sam's birthday dinner")
    assert "Please review the card" in reply["text"], reply["text"]
    card = reply["cards"][0]
    assert card["kind"] == "event_plan" and card["status"] == "pending"
    d = card["details"]
    assert d["event_title"] == "Sam's birthday dinner" and d["menu"] and d["checklist"]
    staff_days = {c["due_date"] for c in d["checklist"] if c["assignee"] == "staff"}
    assert "2026-12-13" not in staff_days  # never on Rosa's Sunday off
    assert any(c["title"].startswith("Cook ") and c["due_date"] == BIRTHDAY for c in d["checklist"])
    assert "guests (tree nut)" in d["allergy_check"]["notes"][0]

    assert client.post(f"/api/approvals/{card['id']}/approve").status_code == 200
    done = _chat(client, "Mark set the table as done")["text"]
    assert "Ticked off: Set the table" in done, done


def test_search_recipes_can_exclude_guest_allergens(session):
    every = dispatch(_ctx(session), "search_recipes", {"query": None, "max_results": 20, "exclude_allergens": []})
    no_milk = dispatch(_ctx(session), "search_recipes", {"query": None, "max_results": 20,
                                                         "exclude_allergens": ["milk"]})
    assert 0 < len(no_milk["recipes"]) < len(every["recipes"]) and "milk" in no_milk["note"]
    names = {r["name"] for r in no_milk["recipes"]}
    assert "Creamy mushroom pasta" not in names and "Grilled cheese with tomato soup" not in names


def test_brief_and_today_mention_upcoming_events(client, session):
    today = dispatch(_ctx(session), "get_today", {})
    assert [e["title"] for e in today["events_next_14_days"]] == ["Mia's school concert", "Sam's birthday dinner"]
    assert today["events_next_14_days"][1]["plan"] == "not planned"
    brief = client.post("/api/brief/today/generate").json()
    assert [e["title"] for e in brief["facts"]["events_next_14_days"]][0] == "Mia's school concert"
    assert "Coming up: Mia's school concert on Tuesday 15 Dec at 17:30" in brief["text"]
    assert "Sam's birthday dinner on Saturday 19 Dec at 19:00, 6 guests (not planned yet)" in brief["text"]

"""Feature: household task planner (recurring staff and family tasks, the day's checklist, AI tools)."""

from __future__ import annotations

from sqlalchemy import text
from sqlmodel import SQLModel, create_engine

from homechef import db

TODAY = "2026-12-10"  # a Thursday


def _checklist(client, day=TODAY):
    r = client.get("/api/tasks/day", params={"date": day})
    assert r.status_code == 200, r.text
    return r.json()


def _task(client, title):
    return next(t for t in client.get("/api/tasks").json() if t["title"] == title)


def _chat(client, message):
    r = client.post("/api/chat", json={"conversation_id": None, "message": message})
    assert r.status_code == 200, r.text
    return r.json()["message"]["text"]


def test_day_checklist_has_staff_and_family_tasks(client):
    day = _checklist(client)
    assert day["date"] == TODAY and day["total"] == 7 and day["done_count"] == 0
    times = [t["time"] for t in day["tasks"]]
    assert times == sorted(times)
    by_title = {t["title"]: t for t in day["tasks"]}
    assert by_title["Laundry"]["assignee"] == "staff" and by_title["Laundry"]["assignee_label"] == "Rosa"
    assert by_title["Walk Mia to school"]["assignee_label"] == "Family"
    assert "Clean the bathrooms" not in by_title  # Tuesday and Friday only
    assert _checklist(client)["date"] == client.get("/api/tasks/day").json()["date"]  # default: today


def test_day_sheet_shows_only_staff_tasks_and_never_done_state(client, token):
    laundry = _task(client, "Laundry")
    client.put(f"/api/tasks/{laundry['id']}/done", json={"date": TODAY, "done": True})
    sheet = client.get(f"/api/sathi/{token}/day-sheet").json()
    titles = [t["title"] for t in sheet["tasks"]]
    assert "Laundry" in titles and "Walk Mia to school" not in titles
    assert "Check Mia's homework and school bag" not in titles
    assert all(set(t) == {"id", "kind", "time", "title", "notes"} for t in sheet["tasks"])  # no done state


def test_tick_and_untick(client):
    laundry = _task(client, "Laundry")
    url = f"/api/tasks/{laundry['id']}/done"
    assert client.put(url, json={"date": TODAY, "done": True}).json()["done"] is True
    assert client.put(url, json={"date": TODAY, "done": True}).status_code == 200  # idempotent
    assert _checklist(client)["done_count"] == 1
    assert client.put(url, json={"date": TODAY, "done": False}).json()["done"] is False
    assert _checklist(client)["done_count"] == 0
    r = client.put(url, json={"date": "2026-12-08", "done": True})  # Tuesday: no laundry
    assert r.status_code == 400 and "not scheduled" in r.json()["detail"]


def test_create_update_delete(client):
    r = client.post("/api/tasks", json={"title": "Pay the electricity bill", "time": "9:15", "days": [3],
                                        "assignee": "family", "notes": "Online"})
    assert r.status_code == 200, r.text
    task = r.json()
    assert task["time"] == "09:15" and task["days"] == [3] and task["assignee_label"] == "Family"
    assert any(t["id"] == task["id"] for t in _checklist(client)["tasks"])
    r = client.patch(f"/api/tasks/{task['id']}", json={"title": "Pay the water bill", "days": [3, 4]})
    assert r.json()["title"] == "Pay the water bill" and r.json()["days"] == [3, 4]
    client.put(f"/api/tasks/{task['id']}/done", json={"date": TODAY, "done": True})
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204  # its done ticks go with it
    assert all(t["id"] != task["id"] for t in client.get("/api/tasks").json())
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 404


def test_validation(client):
    base = {"title": "Sweep", "time": "08:00", "days": [1], "assignee": "family"}
    assert client.post("/api/tasks", json={**base, "time": "25:00"}).status_code == 400
    assert client.post("/api/tasks", json={**base, "days": []}).status_code == 422
    assert client.post("/api/tasks", json={**base, "days": [7]}).status_code == 400
    assert client.post("/api/tasks", json={**base, "title": "x" * 81}).status_code == 422
    assert client.post("/api/tasks", json={**base, "assignee": "neighbour"}).status_code == 422


def test_the_helpers_day_off_is_protected(client):
    base = {"title": "Wash the car", "time": "09:00", "days": [6]}
    r = client.post("/api/tasks", json={**base, "assignee": "staff"})
    assert r.status_code == 400 and "day off" in r.json()["detail"]
    family = client.post("/api/tasks", json={**base, "assignee": "family"}).json()  # fine for the family
    r = client.patch(f"/api/tasks/{family['id']}", json={"assignee": "staff"})
    assert r.status_code == 400 and "day off" in r.json()["detail"]
    # Editing only the title of an existing task is always allowed.
    assert client.patch(f"/api/tasks/{family['id']}", json={"title": "Wash the bikes"}).status_code == 200


def test_chat_lists_adds_and_ticks_tasks_in_fake_mode(client):
    reply = _chat(client, "What are today's tasks?")
    assert reply.startswith("Tasks for Thursday (0 of 7 done):") and "10:00 Laundry (Rosa)" in reply

    reply = _chat(client, "Add a family task: water the roses at 6 pm on Saturdays")
    assert reply == "Added a task for Family: Water the roses at 18:00, Saturday."
    roses = _task(client, "Water the roses")
    assert roses["days"] == [5] and roses["assignee"] == "family" and roses["time"] == "18:00"

    reply = _chat(client, "Add a task for Rosa: clean the windows on Saturday at 10:00")
    assert reply == "Added a task for Rosa: Clean the windows at 10:00, Saturday."

    reply = _chat(client, "Add a task for Rosa: wash the car on Sundays at 9am")
    assert reply.startswith("I could not add that task:") and "day off" in reply

    assert _chat(client, "Mark laundry as done") == f"Ticked off: Laundry ({TODAY})."
    assert _checklist(client)["done_count"] == 1
    assert _chat(client, "Mark the ironing as done").startswith("I could not tick that off: No task matches")


def test_brief_facts_include_the_tasks(client):
    facts = client.post("/api/brief/today/generate").json()["facts"]
    assert facts["tasks_today"]["total"] == 7 and facts["tasks_today"]["done"] == 0
    assert "10:00 Laundry (Rosa)" in facts["tasks_today"]["open"]


def test_old_database_gets_new_columns(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    with engine.begin() as conn:  # an older version of the table, without the column, with one row
        conn.execute(text("ALTER TABLE day_task DROP COLUMN assignee"))
        conn.execute(text("INSERT INTO day_task (household_id, title, time, notes, days) "
                          "VALUES (1, 'Old task', '08:00', '', '[0]')"))
    assert db.add_missing_columns(engine) == ["day_task.assignee"]
    assert db.add_missing_columns(engine) == []  # nothing left to add
    with engine.connect() as conn:
        assert conn.execute(text("SELECT assignee FROM day_task")).scalar() == "staff"
    engine.dispose()

import json

from sqlmodel import select

from homechef.models import Staff
from homechef.security import limiter


def test_day_sheet(client, token):
    r = client.get(f"/api/sathi/{token}/day-sheet")
    assert r.status_code == 200
    sheet = r.json()
    assert sheet["date"] == "2026-12-10" and sheet["worker_name"] == "Rosa"
    assert sheet["greeting"].startswith("Good ") and sheet["greeting"].endswith("Rosa")
    assert sheet["allergy_alerts"] == [
        "Mia is allergic to peanuts. Do not use peanuts, peanut butter or peanut oil in any food for the family."]
    times = [t["time"] for t in sheet["tasks"]]
    assert times == sorted(times) and "07:30" in times  # Thursday: lunch box day
    assert [m["slot"] for m in sheet["meals"]] == ["breakfast", "dinner"]
    assert sheet["meals"][1]["recipe_name"] == "Chicken and spinach curry"
    assert sheet["meals"][1]["steps"] and sheet["meals"][1]["ingredients"]
    assert len(sheet["house_notes"]) == 3
    assert sheet["rights_and_help"][-1] == "If you feel unsafe or need urgent help, call +12025550100."
    text = json.dumps(sheet).lower()
    assert "salary" not in text and "60000" not in text and "sathi_token" not in text


def test_unknown_or_inactive_token_404(client, session, token):
    assert client.get("/api/sathi/not-a-real-token/day-sheet").status_code == 404
    assert client.post("/api/sathi/nope/ask", json={"conversation_id": None, "message": "hi"}).status_code == 404
    staff = session.exec(select(Staff)).one()
    staff.active = False
    session.add(staff)
    session.commit()
    assert client.get(f"/api/sathi/{token}/day-sheet").status_code == 404


def test_ask_sathi_and_isolation(client, token):
    r = client.post(f"/api/sathi/{token}/ask", json={"conversation_id": None, "message": "How do I cook the curry?"})
    assert r.status_code == 200
    out = r.json()
    assert "Chicken and spinach curry" in out["reply"]
    conv = out["conversation_id"]
    again = client.post(f"/api/sathi/{token}/ask", json={"conversation_id": conv, "message": "Is peanut ok?"})
    assert "allergic" in again.json()["reply"]
    # The employer can never read Sathi conversations.
    assert client.get(f"/api/chat/{conv}").status_code == 404
    assert client.post("/api/chat", json={"conversation_id": conv, "message": "hi"}).status_code == 404
    # And Sathi can't continue an employer conversation.
    employer = client.post("/api/chat", json={"conversation_id": None, "message": "hi"}).json()
    r = client.post(f"/api/sathi/{token}/ask", json={"conversation_id": employer["conversation_id"],
                                                     "message": "hi"})
    assert r.status_code == 404
    unsure = client.post(f"/api/sathi/{token}/ask", json={"conversation_id": None, "message": "Who won the match?"})
    assert "Please ask Alex or Sam." in unsure.json()["reply"]


def test_sathi_uses_token_not_passcode(make_client):
    c = make_client(demo_passcode="letmein")
    assert c.get("/api/staff").status_code == 401
    assert c.get("/api/staff").json() == {"detail": "passcode_required"}
    staff = c.get("/api/staff", headers={"X-Demo-Passcode": "letmein"}).json()[0]
    tok = staff["sathi_path"].split("t=", 1)[1]
    assert c.get(f"/api/sathi/{tok}/day-sheet").status_code == 200
    assert c.post(f"/api/sathi/{tok}/ask", json={"conversation_id": None, "message": "tasks?"}).status_code == 200


def test_daily_question_limit(client, token):
    staff_id = client.get("/api/staff").json()[0]["id"]
    for _ in range(30):
        limiter.hit_daily(f"sathi:{staff_id}")
    r = client.post(f"/api/sathi/{token}/ask", json={"conversation_id": None, "message": "tasks?"})
    assert r.status_code == 429 and r.json()["detail"]

from homechef.llm import client as llm


def _chat(client, message, conversation_id=None):
    r = client.post("/api/chat", json={"conversation_id": conversation_id, "message": message})
    assert r.status_code == 200, r.text
    return r.json()


def test_fake_chat_creates_meal_plan_card_through_the_tool_loop(client):
    out = _chat(client, "Plan dinners for the next 3 days using what's expiring")
    msg = out["message"]
    assert msg["role"] == "assistant"
    assert len(msg["cards"]) == 1
    card = msg["cards"][0]
    assert card["kind"] == "meal_plan" and card["status"] == "pending"
    details = card["details"]
    assert details["from_date"] == "2026-12-10" and details["to_date"] == "2026-12-12"
    assert [m["slot"] for m in details["meals"]] == ["dinner"] * 3
    assert len({m["recipe_id"] for m in details["meals"]}) == 3
    assert details["allergy_check"]["ok"] is True
    assert all("peanut" not in m["recipe_name"].lower() for m in details["meals"])
    assert details["meals"][0]["uses_expiring"]
    # The loop: 3 model calls; tool outputs go back with previous_response_id.
    calls = llm.get_client().calls
    assert len(calls) == 3
    assert calls[0]["previous_response_id"] is None
    assert calls[1]["previous_response_id"] and calls[1]["input"][0]["type"] == "function_call_output"
    assert "plan_meals" in calls[2]["tools"]
    history = client.get(f"/api/chat/{out['conversation_id']}").json()
    assert [m["role"] for m in history["messages"]] == ["user", "assistant"]
    assert history["messages"][1]["cards"][0]["id"] == card["id"]
    pending = client.get("/api/approvals?status=pending").json()
    assert [c["id"] for c in pending] == [card["id"]]


def test_fake_chat_attendance_pay_expiring_help(client):
    out = _chat(client, "Rosa was absent yesterday")
    assert "absent" in out["message"]["text"]
    staff_id = client.get("/api/staff").json()[0]["id"]
    grid = client.get(f"/api/staff/{staff_id}/attendance?month=2026-12").json()
    assert next(d for d in grid["days"] if d["date"] == "2026-12-09")["status"] == "absent"

    pay = _chat(client, "Prepare Rosa's pay for this month", out["conversation_id"])
    card = pay["message"]["cards"][0]
    assert card["kind"] == "salary_settlement" and card["details"]["period"] == "2026-12"
    # 2 absent (7 and 9 Dec) + 1 half day (4 Dec) = 2.5 unpaid days
    assert card["details"]["deduction_minor"] == 4839

    exp = _chat(client, "What expires soon?")
    assert "spinach" in exp["message"]["text"]
    assert "I can help with" in _chat(client, "Hello there")["message"]["text"]


def test_history_is_replayed(client):
    first = _chat(client, "Hello")
    _chat(client, "What expires soon?", first["conversation_id"])
    last_call = llm.get_client().calls[-2]  # the first call of the second turn
    roles = [i.get("role") for i in last_call["input"]]
    assert roles == ["user", "assistant", "user"]


def test_daily_cap_gives_friendly_message(make_client):
    c = make_client(daily_call_cap=0)
    out = _chat(c, "Plan dinners for the next 3 days")
    assert out["message"]["text"] == llm.MSG_CAP
    assert out["message"]["cards"] == []


def test_unknown_conversation_404(client):
    r = client.post("/api/chat", json={"conversation_id": 999, "message": "hi"})
    assert r.status_code == 404
    assert client.post("/api/chat", json={"conversation_id": None, "message": ""}).status_code == 422


def test_fake_planner_avoids_disliked_recipes_when_possible():
    from datetime import date

    from homechef.llm.fake import plan_greedy

    recipes = [
        {"id": 1, "slots": ["dinner"], "uses_expiring": ["mushroom", "spinach"], "disliked_by": ["Sam"]},
        {"id": 2, "slots": ["dinner"], "uses_expiring": ["spinach"], "disliked_by": []},
    ]
    meals = plan_greedy(recipes, [date(2026, 12, 15)], ["dinner"])
    assert [m["recipe_id"] for m in meals] == [2]
    # Only a disliked recipe left: it is still used rather than leaving the slot empty.
    meals = plan_greedy(recipes[:1], [date(2026, 12, 15)], ["dinner"])
    assert [m["recipe_id"] for m in meals] == [1]

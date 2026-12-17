"""Every endpoint of contract section 7 answers with the documented shape."""

from homechef.security import limiter
from tests.conftest import ADMIN_KEY


def test_health(client):
    assert client.get("/api/health").json() == {
        "status": "ok", "llm_mode": "fake", "store": "sqlite",
        "ai_spent_usd": 0.0, "ai_budget_usd": 3.0, "version": "0.1.0"}


def test_household_get_and_put(client):
    hh = client.get("/api/household").json()
    assert hh["name"] == "Alex & Sam's home" and hh["currency"] == "USD" and hh["today"] == "2026-12-10"
    assert {m["name"] for m in hh["members"]} == {"Alex", "Sam", "Mia"}
    mia = next(m for m in hh["members"] if m["name"] == "Mia")
    assert mia == {"id": mia["id"], "name": "Mia", "role": "child", "allergies": ["peanut"], "dislikes": [],
                   "diet": None}
    assert set(hh["staff"][0]) == {"id", "name", "role", "monthly_salary_minor", "currency", "weekly_day_off",
                                   "sathi_path", "today_status"}
    r = client.put("/api/household", json={"currency": "aed", "timezone": "Asia/Dubai", "city": "Dubai"})
    assert r.status_code == 200
    out = r.json()
    assert out["currency"] == "AED" and out["timezone"] == "Asia/Dubai" and out["city"] == "Dubai"
    assert out["staff"][0]["currency"] == "AED"
    assert client.put("/api/household", json={"timezone": "Mars/Base"}).status_code == 422


def test_inventory_crud(client):
    items = client.get("/api/inventory").json()
    assert 24 <= len(items) <= 30
    expiries = [i["expiry_date"] for i in items]
    dated = [e for e in expiries if e]
    assert dated == sorted(dated) and expiries[-1] is None  # ascending, nulls last
    assert items[0]["days_left"] == 1
    assert any(i["name"] == "peanut butter" and i["location"] == "pantry" for i in items)

    created = client.post("/api/inventory", json={"name": "Apples", "quantity": 1.5, "unit": "kg",
                                                  "category": "fruit", "location": "fridge",
                                                  "expiry_date": "2026-12-15"}).json()
    assert created["name"] == "apple" and created["quantity"] == 1500 and created["unit"] == "g"
    assert created["days_left"] == 5
    patched = client.patch(f"/api/inventory/{created['id']}", json={"quantity": 900, "location": "pantry"}).json()
    assert patched["quantity"] == 900 and patched["location"] == "pantry"
    cleared = client.patch(f"/api/inventory/{created['id']}", json={"expiry_date": None}).json()
    assert cleared["expiry_date"] is None and cleared["days_left"] is None
    assert client.delete(f"/api/inventory/{created['id']}").status_code == 204
    assert client.delete(f"/api/inventory/{created['id']}").status_code == 404
    assert client.post("/api/inventory", json={"name": "x", "quantity": 1, "unit": "cups"}).status_code == 422


def test_meal_plan_and_grocery(client):
    plan = client.get("/api/meal-plan/current").json()
    assert plan["from_date"] == "2026-12-10" and plan["to_date"] == "2026-12-11" and len(plan["meals"]) == 4
    assert set(plan["meals"][0]) == {"date", "slot", "recipe_id", "recipe_name", "servings", "why", "uses_expiring"}
    gl = client.get("/api/grocery-list/current").json()
    assert set(gl) == {"id", "items", "total_minor", "currency"}
    item = gl["items"][0]
    r = client.patch(f"/api/grocery-list/items/{item['id']}", json={"checked": True})
    assert r.json()["checked"] is True
    assert client.patch("/api/grocery-list/items/9999", json={"checked": True}).status_code == 404


def test_recipes_and_staff(client):
    recipes = client.get("/api/recipes").json()
    assert set(recipes[0]) == {"id", "name", "servings", "minutes", "slots", "tags", "ingredients", "steps",
                               "allergens"}
    staff = client.get("/api/staff").json()
    assert staff[0]["name"] == "Rosa" and staff[0]["monthly_salary_minor"] == 60000
    assert staff[0]["weekly_day_off"] == 6 and staff[0]["sathi_path"].startswith("/sathi/?t=")
    sid = staff[0]["id"]
    assert client.get(f"/api/staff/{sid}/attendance").json()["month"] == "2026-12"
    assert client.get(f"/api/staff/{sid}/attendance?month=2026-13").status_code == 422
    assert client.get("/api/staff/999/pay-preview").status_code == 404
    preview = client.get(f"/api/staff/{sid}/pay-preview").json()
    assert set(preview) == {"staff_id", "staff_name", "period", "days_in_month", "monthly_salary_minor",
                            "unpaid_days", "deduction_minor", "adjustments_minor", "adjustment_note", "net_minor",
                            "currency", "lines", "attendance_counts", "rule"}


def test_chat_and_approvals_list(client):
    out = client.post("/api/chat", json={"conversation_id": None, "message": "What expires soon?"}).json()
    assert set(out) == {"conversation_id", "message"}
    assert set(out["message"]) == {"id", "role", "text", "cards", "agents", "steps", "created_at"}
    hist = client.get(f"/api/chat/{out['conversation_id']}").json()
    assert hist["conversation_id"] == out["conversation_id"] and len(hist["messages"]) == 2
    assert client.get("/api/chat/999").status_code == 404
    all_cards = client.get("/api/approvals").json()
    assert {c["kind"] for c in all_cards} == {"meal_plan", "salary_settlement"}  # seeded, approved
    assert client.get("/api/approvals?status=pending").json() == []
    assert client.get("/api/approvals?status=bogus").status_code == 422


def test_brief(client):
    assert client.get("/api/brief/today").json() is None
    b = client.post("/api/brief/today/generate").json()
    assert set(b) == {"date", "text", "generated_at", "facts"}
    assert b["date"] == "2026-12-10" and "Suggestion:" in b["text"]
    assert "Chicken and spinach curry" in b["text"]
    assert b["facts"]["meals_today"]
    assert client.get("/api/brief/today").json()["text"] == b["text"]
    again = client.post("/api/brief/today/generate").json()
    assert again["date"] == "2026-12-10"


def test_demo_reset(client):
    client.post("/api/inventory", json={"name": "kiwi", "quantity": 3, "unit": "pcs"})
    assert client.post("/api/demo/reset").status_code == 403
    assert client.post("/api/demo/reset", headers={"X-Admin-Key": "wrong"}).status_code == 403
    r = client.post("/api/demo/reset", headers={"X-Admin-Key": ADMIN_KEY})
    assert r.json() == {"ok": True}
    assert not any(i["name"] == "kiwi" for i in client.get("/api/inventory").json())
    assert client.get("/api/staff").json()[0]["name"] == "Rosa"


def test_reset_disabled_without_admin_key(make_client):
    c = make_client(admin_key="")
    assert c.post("/api/demo/reset", headers={"X-Admin-Key": ""}).json() == {"detail": "reset_disabled"}


def test_passcode_guard(make_client):
    c = make_client(demo_passcode="sesame-open")
    assert c.get("/api/health").status_code == 200
    for path in ("/api/household", "/api/inventory", "/api/recipes", "/api/approvals", "/api/staff",
                 "/api/brief/today", "/api/meal-plan/current", "/api/grocery-list/current"):
        r = c.get(path)
        assert r.status_code == 401 and r.json() == {"detail": "passcode_required"}, path
        assert c.get(path, headers={"X-Demo-Passcode": "sesame-open"}).status_code == 200, path
    assert c.post("/api/chat", json={"conversation_id": None, "message": "hi"}).status_code == 401


def test_unknown_api_path_is_json_404(client):
    r = client.get("/api/nothing-here")
    assert r.status_code == 404 and r.json() == {"detail": "not_found"}


def test_ai_rate_limit(client):
    for _ in range(20):
        limiter.hit_minute("ai:testclient")
    r = client.post("/api/brief/today/generate")
    assert r.status_code == 429 and "minute" in r.json()["detail"]


def test_static_site_mounted_after_api(make_client, tmp_path):
    site = tmp_path / "site"
    (site / "sathi").mkdir(parents=True)
    (site / "index.html").write_text("<p>home</p>")
    (site / "sathi" / "index.html").write_text("<p>sathi</p>")
    (site / "404.html").write_text("<p>missing</p>")
    c = make_client(static_dir=str(site))
    assert "home" in c.get("/").text
    assert "sathi" in c.get("/sathi/?t=abc").text
    missing = c.get("/no/such/page/")
    assert missing.status_code == 404 and "missing" in missing.text
    assert c.get("/api/health").json()["status"] == "ok"
    assert c.get("/api/unknown").json() == {"detail": "not_found"}

"""End-to-end smoke test of HomeChef AI over HTTP.

Usage (the app must be running, e.g. via scripts/run-local.sh):
    apps/api/.venv/Scripts/python.exe scripts/smoke.py [base_url] [admin_key]

Walks the demo flows and each feature the way the web pages call the API, and exits non-zero on the first failure.
If the site has a demo passcode (the deployed site does), put it in the HC_PASSCODE environment variable.
Against a site in Azure mode every chat message calls the real AI and costs a little.
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
ADMIN_KEY = sys.argv[2] if len(sys.argv) > 2 else ""
PASSCODE = os.environ.get("HC_PASSCODE", "")
# The admin key marks the owner's own checks: they are not counted in the visitor allowance.
HEADERS = {k: v for k, v in (("X-Demo-Passcode", PASSCODE), ("X-Admin-Key", ADMIN_KEY)) if v}
c = httpx.Client(base_url=BASE, timeout=120, headers=HEADERS)
passed = 0


def check(name: str, cond: bool, detail: object = "") -> None:
    global passed
    if not cond:
        print(f"FAIL  {name}  {detail}")
        sys.exit(1)
    passed += 1
    print(f"ok    {name}")


def ok(r: httpx.Response) -> object:
    if r.status_code >= 400:
        print(f"FAIL  {r.request.method} {r.request.url} -> {r.status_code} {r.text[:400]}")
        sys.exit(1)
    return r.json() if r.content else None


# --- basics -------------------------------------------------------------
h = ok(c.get("/api/health"))
check("health", h["status"] == "ok", h)
print(f"      llm_mode={h['llm_mode']}")

hh = ok(c.get("/api/household"))
check("household has members and staff", hh["members"] and hh["staff"], hh)
staff = hh["staff"][0]
token = staff["sathi_path"].split("t=")[-1]
allergies = {a for m in hh["members"] for a in m["allergies"]}

for page in ["/", "/chat/", "/kitchen/", "/staff/", "/settings/", f"/sathi/?t={token}"]:
    r = c.get(page)
    check(f"page {page}", r.status_code == 200 and "<html" in r.text.lower(), r.status_code)

inv = ok(c.get("/api/inventory"))
check("inventory seeded", len(inv) >= 20, len(inv))
recipes = ok(c.get("/api/recipes"))
check("recipes seeded", len(recipes) >= 20, len(recipes))
recipe_allergens = {r["id"]: set(r["allergens"]) for r in recipes}
team = ok(c.get("/api/agents"))
multi = team["mode"] == "multi"
check("AI team listed", len(team["agents"]) == 8 and {a["tier"] for a in team["agents"]} == {"fast", "strong"}, team)
print(f"      agent_mode={team['mode']}")

# --- flow (a): meal plan from the fridge ---------------------------------
resp = ok(c.post("/api/chat", json={"conversation_id": None, "message": "Plan dinners for the next 3 days using what's expiring"}))
cards = resp["message"]["cards"]
check("chat returns a meal-plan card", any(cd["kind"] == "meal_plan" for cd in cards), resp)
card = next(cd for cd in cards if cd["kind"] == "meal_plan")
check("card is pending", card["status"] == "pending", card["status"])
if multi:
    check("meal plan made by the meal planner agent",
          [a["key"] for a in resp["message"]["agents"]][-1:] == ["meal_planner"], resp["message"]["agents"])
steps = resp["message"]["steps"]
check("reply lists the steps the team took", any("meal plan card" in s["action"] for s in steps), steps)
meals = card["details"]["meals"]
check("plan has meals", len(meals) >= 1, meals)
bad = [m["recipe_name"] for m in meals if recipe_allergens.get(m["recipe_id"], set()) & allergies]
check("no planned meal conflicts with household allergies", not bad, bad)
check("allergy check reported ok", card["details"]["allergy_check"]["ok"] is True, card["details"]["allergy_check"])

approved = ok(c.post(f"/api/approvals/{card['id']}/approve"))
check("approve meal plan", approved["status"] == "approved", approved)
r = c.post(f"/api/approvals/{card['id']}/approve")
check("double approve is 409", r.status_code == 409, r.status_code)
plan = ok(c.get("/api/meal-plan/current"))
check("current meal plan exists", plan is not None and plan["meals"], plan)
gl = ok(c.get("/api/grocery-list/current"))
check("grocery list exists", gl is not None, gl)
if gl and gl["items"]:
    item = ok(c.patch(f"/api/grocery-list/items/{gl['items'][0]['id']}", json={"checked": True}))
    check("tick grocery item", item["checked"] is True, item)

hist = ok(c.get(f"/api/chat/{resp['conversation_id']}"))
check("chat history has user + assistant", len(hist["messages"]) >= 2, len(hist["messages"]))

# --- flow (c): attendance, pay, brief -------------------------------------
resp = ok(c.post("/api/chat", json={"conversation_id": None, "message": f"{staff['name']} was absent yesterday"}))
check("chat records attendance", bool(resp["message"]["text"]), resp)
month = hh["today"][:7]
att = ok(c.get(f"/api/staff/{staff['id']}/attendance", params={"month": month}))
yesterday = (date.fromisoformat(hh["today"]) - timedelta(days=1)).isoformat()
yday = next((d for d in att["days"] if d["date"] == yesterday), None)
if yesterday[:7] == month:
    check("yesterday recorded absent", yday is not None and yday["status"] == "absent", yday)

day1 = f"{month}-01"
put = ok(c.put(f"/api/staff/{staff['id']}/attendance/{day1}", json={"status": "half_day", "note": "smoke test"}))
check("PUT attendance", put["status"] == "half_day", put)
pay = ok(c.get(f"/api/staff/{staff['id']}/pay-preview", params={"month": month}))
check("pay preview net = salary - deduction + adjustments",
      pay["net_minor"] == max(0, pay["monthly_salary_minor"] - pay["deduction_minor"] + pay["adjustments_minor"]), pay)
run_card = ok(c.post(f"/api/staff/{staff['id']}/pay-runs", json={"month": month, "adjustments_minor": None, "adjustment_note": None}))
check("pay run card pending", run_card["kind"] == "salary_settlement" and run_card["status"] == "pending", run_card)
ok(c.post(f"/api/approvals/{run_card['id']}/approve"))
runs = ok(c.get(f"/api/staff/{staff['id']}/pay-runs"))
check("pay run approved", any(x["period"] == month and x["status"] == "approved" for x in runs), runs)

brief = ok(c.post("/api/brief/today/generate"))
check("brief generated", bool(brief["text"].strip()), brief)
check("brief readable", ok(c.get("/api/brief/today")) is not None)

# --- feature: household tasks ----------------------------------------------
checklist = ok(c.get("/api/tasks/day"))
check("task checklist", checklist["total"] == len(checklist["tasks"]), checklist)
extra = ok(c.post("/api/tasks", json={"title": "Smoke test task", "time": "21:00", "days": list(range(7)),
                                      "assignee": "family", "notes": ""}))
ok(c.put(f"/api/tasks/{extra['id']}/done", json={"date": checklist["date"], "done": True}))
after = ok(c.get("/api/tasks/day"))
check("task added and ticked off", any(x["id"] == extra["id"] and x["done"] for x in after["tasks"]), after)
check("task count updated", after["done_count"] == checklist["done_count"] + 1, after)
r = c.post("/api/tasks", json={"title": "Smoke staff task", "time": "09:00", "days": [staff["weekly_day_off"]],
                               "assignee": "staff", "notes": ""})
check("staff task on the helper's day off refused", r.status_code == 400, r.text)

# --- feature: household memory -------------------------------------------------
mems = ok(c.get("/api/memories"))
note = ok(c.post("/api/memories", json={"text": "Smoke test: we eat dinner at 7:30 pm", "category": "routine"}))
check("memory added", any(m["id"] == note["id"] for m in ok(c.get("/api/memories"))))
r = c.post("/api/memories", json={"text": "The alarm PIN is 4321", "category": "home"})
check("secrets are not stored", r.status_code == 400, r.text)
if ok(c.get("/api/health"))["llm_mode"] == "fake":  # the real model words things its own way
    msg = ok(c.post("/api/chat", json={"conversation_id": None,
                                       "message": "Remember that we eat fish on Fridays"}))["message"]
    cards = [x for x in msg["cards"] if x["kind"] == "memory"]
    check("chat suggests a memory card", len(cards) == 1 and cards[0]["status"] == "pending", msg)
    check("nothing remembered before approval", len(ok(c.get("/api/memories"))) == len(mems) + 1)
    ok(c.post(f"/api/approvals/{cards[0]['id']}/reject"))
    msg = ok(c.post("/api/chat", json={"conversation_id": None,
                                       "message": "Remember that we like quick dinners on weekdays"}))["message"]
    check("a memory that is already saved gets no card", not msg["cards"] and "already remembered" in msg["text"], msg)

# --- feature: family calendar and events ---------------------------------------
today = date.fromisoformat(hh["today"])
events = ok(c.get("/api/events"))
check("events listed in date order", [e["date"] for e in events] == sorted(e["date"] for e in events), events)
for old in (e for e in events if e["title"] == "Smoke test party"):  # left over from an earlier failed run
    ok(c.delete(f"/api/events/{old['id']}"))
party_day = today + timedelta(days=20)
party = ok(c.post("/api/events", json={"title": "Smoke test party", "date": party_day.isoformat(), "time": "18:00",
                                       "kind": "guests", "guests": 3, "guest_allergies": ["dairy"], "notes": ""}))
check("event added, allergy name normalised", party["guest_allergies"] == ["milk"] and party["plan"] is None, party)
r = c.post("/api/events", json={"title": "Smoke test party", "date": party_day.isoformat()})
check("same event twice is 409", r.status_code == 409, r.text)
r = c.post("/api/events", json={"title": "Smoke past event", "date": (today - timedelta(days=1)).isoformat()})
check("event in the past refused", r.status_code == 400, r.text)

prep = ok(c.post(f"/api/events/{party['id']}/tasks", json={"title": "Smoke: buy drinks",
                                                           "due_date": (party_day - timedelta(days=1)).isoformat(),
                                                           "time": "10:00", "assignee": "family"}))
off_day = next(today + timedelta(days=n) for n in range(1, 8)
               if (today + timedelta(days=n)).weekday() == staff["weekly_day_off"])
r = c.post(f"/api/events/{party['id']}/tasks", json={"title": "Smoke: clean", "due_date": off_day.isoformat(),
                                                     "time": "10:00", "assignee": "staff"})
check("staff prep task on the helper's day off refused", r.status_code == 400, r.text)
check("prep task ticked", ok(c.put(f"/api/events/tasks/{prep['id']}/done", json={"done": True}))["done"] is True)


def event_items() -> set[int]:
    gl = ok(c.get("/api/grocery-list/current"))
    return {i["id"] for i in (gl["items"] if gl else []) if i["source"] == "event" and not i["checked"]}


party_items: set[int] = set()

if ok(c.get("/api/health"))["llm_mode"] == "fake":  # the real model plans its own way
    msg = ok(c.post("/api/chat", json={"conversation_id": None, "message": "Plan the smoke test party"}))["message"]
    cards = [x for x in msg["cards"] if x["kind"] == "event_plan"]
    check("chat proposes an event plan card", len(cards) == 1 and cards[0]["status"] == "pending", msg)
    d = cards[0]["details"]
    check("event plan is for the right event", d["event_id"] == party["id"] and d["menu"] and d["checklist"], d)
    bad = [m["recipe_name"] for m in d["menu"] if recipe_allergens.get(m["recipe_id"], set()) & (allergies | {"milk"})]
    check("event menu safe for family and guests", not bad and d["allergy_check"]["ok"] is True, bad)
    staff_days = {x["due_date"] for x in d["checklist"] if x["assignee"] == "staff"}
    check("no staff prep on the helper's day off",
          all(date.fromisoformat(x).weekday() != staff["weekly_day_off"] for x in staff_days), staff_days)
    check("nothing planned before approval",
          next(e for e in ok(c.get("/api/events")) if e["id"] == party["id"])["plan"] is None)
    before = event_items()
    ok(c.post(f"/api/approvals/{cards[0]['id']}/approve"))
    party_items = event_items() - before
    check("event shopping on the grocery list", bool(party_items), party_items)
    planned = next(e for e in ok(c.get("/api/events")) if e["id"] == party["id"])
    check("approved plan fills the event checklist",
          planned["plan"] is not None and planned["total"] == len(d["checklist"]) + 1, planned)

ok(c.delete(f"/api/events/{party['id']}"))
check("event deleted", all(e["id"] != party["id"] for e in ok(c.get("/api/events"))))
check("its unbought shopping removed", not party_items & event_items(), party_items)

# --- feature: household budget and expenses -----------------------------------
budget = ok(c.get("/api/budget"))
check("budget summary for this month", budget["month"] == month and len(budget["trend"]) == 4
      and len(budget["category_options"]) == 9, budget)
pay_entries = [e for e in ok(c.get("/api/expenses", params={"category": "staff"})) if e["source"] == "pay_run"]
check("approved pay recorded as a locked staff expense", any(e["locked"] for e in pay_entries), pay_entries)
spend = ok(c.post("/api/expenses", json={"amount_minor": 1234, "category": "grocery", "description": "Smoke test shop"}))
check("expense added (category alias resolved)", spend["category"] == "groceries" and not spend["locked"], spend)
check("budget total includes it", ok(c.get("/api/budget"))["total_spent_minor"] == budget["total_spent_minor"] + 1234)
tomorrow = (date.fromisoformat(hh["today"]) + timedelta(days=1)).isoformat()
r = c.post("/api/expenses", json={"date": tomorrow, "amount_minor": 100, "category": "other"})
check("spending in the future refused", r.status_code == 400, r.text)
r = c.patch(f"/api/expenses/{pay_entries[0]['id']}", json={"amount_minor": 1}) if pay_entries else None
check("pay run entry cannot be changed", r is not None and r.status_code == 409, r.text if r is not None else "no entry")
limit = ok(c.put("/api/budget/limits/eating_out", json={"monthly_limit_minor": 20000}))
check("budget limit set", limit["monthly_limit_minor"] == 20000 and ok(c.get("/api/budget"))["limits"]["eating_out"] == 20000)
ok(c.delete(f"/api/expenses/{spend['id']}"))
check("expense deleted", all(e["id"] != spend["id"] for e in ok(c.get("/api/expenses"))))
if ok(c.get("/api/health"))["llm_mode"] == "fake":  # the real model words things its own way
    msg = ok(c.post("/api/chat", json={"conversation_id": None, "message": "We spent 45 dollars on groceries today"}))
    check("Budget agent records spending from chat", [a["key"] for a in msg["message"]["agents"]] == ["budget"]
          and any(e["source"] == "chat" and e["amount_minor"] == 4500 for e in ok(c.get("/api/expenses"))), msg)

# --- multi-agent orchestration ------------------------------------------------
if multi and ok(c.get("/api/health"))["llm_mode"] == "fake":  # the real router may word the steps its own way
    msg = ok(c.post("/api/chat", json={"conversation_id": None,
                                       "message": f"{staff['name']} was present today, and what's coming up?"}))
    keys = [a["key"] for a in msg["message"]["agents"]]
    check("router splits a two-part message between two agents", keys == ["staff", "calendar"], keys)

# --- flow (b): Sathi -------------------------------------------------------
sheet = ok(c.get(f"/api/sathi/{token}/day-sheet"))
check("day sheet has allergy alerts", bool(sheet["allergy_alerts"]) or not allergies, sheet["allergy_alerts"])
day_off = date.fromisoformat(sheet["date"]).weekday() == staff["weekly_day_off"]
check("day sheet has tasks (none on the day off)", bool(sheet["tasks"]) != day_off, sheet["tasks"])
check("family tasks stay off the day sheet", all(x["title"] != "Smoke test task" for x in sheet["tasks"]), sheet["tasks"])
check("memories stay off the day sheet", "Smoke test: we eat dinner" not in str(sheet), "memory leaked")
ok(c.delete(f"/api/tasks/{extra['id']}"))
ok(c.delete(f"/api/memories/{note['id']}"))
check("day sheet has no salary", "salary" not in str(sheet).lower(), "salary leaked")
ans = ok(c.post(f"/api/sathi/{token}/ask", json={"conversation_id": None, "message": "What should I cook for dinner today?"}))
check("Ask Sathi replies", bool(ans["reply"].strip()), ans)
r = c.get("/api/sathi/not-a-real-token/day-sheet")
check("unknown Sathi token is 404", r.status_code == 404, r.status_code)

# --- demo status ------------------------------------------------------------
info = ok(c.get("/api/demo/info"))
check("demo info: sample data date and allowance", bool(info["seeded_on"]) and "requests_limit" in info["allowance"], info)

# --- reset ------------------------------------------------------------------
if ADMIN_KEY:
    ok(c.post("/api/demo/reset", headers={"X-Admin-Key": ADMIN_KEY}))
    check("demo reset", True)

print(f"\nALL {passed} CHECKS PASSED against {BASE}")

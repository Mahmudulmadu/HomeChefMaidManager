"""Employer tools (contract 6.2): strict JSON schemas and the dispatcher.

Strict mode rules: every object has "additionalProperties": false, every property is listed in
"required", and optional values are nullable unions such as ["string", "null"].
No tool can approve a proposal: approval happens only through the human approval endpoint.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from sqlmodel import Session

from ..allergens import VOCABULARY
from ..dates import WEEKDAYS, month_str, parse_date, weekday_name
from ..errors import ServiceError
from ..models import Household
from ..money import format_money
from ..services import budget, checklist, events, inventory, meals, memory, proposals, recipes, staff, tasks
from ..services.common import members_of, staff_by_name, staff_of

log = logging.getLogger("homechef.tools")

ATTENDANCE_STATUSES = ["present", "absent", "paid_leave", "unpaid_leave", "half_day", "day_off"]


def _obj(properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def _tool(name: str, description: str, properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "function", "name": name, "description": description, "parameters": _obj(properties),
            "strict": True}


DATE = {"type": "string", "description": "Local date, YYYY-MM-DD"}
NULLABLE_STRING = {"type": ["string", "null"]}
ALLERGEN = {"type": "string", "enum": list(VOCABULARY)}

TOOL_SPECS: list[dict[str, Any]] = [
    _tool("get_today", "Today's local date, meals, tasks, events of the next 14 days, staff status, pending "
          "proposals and the number of items expiring within 3 days.", {}),
    _tool("get_expiring_items", "Inventory items that expire within the given number of days, with days_left.",
          {"within_days": {"type": "integer", "minimum": 1, "maximum": 14}}),
    _tool("search_inventory", "Search the household inventory by name or category.",
          {"query": {**NULLABLE_STRING, "description": "Text to match, or null for everything"},
           "location": {"type": "string", "enum": ["fridge", "freezer", "pantry", "any"]}}),
    _tool("search_recipes", "Search recipes. Recipes with household allergens are already removed. "
          "Returns id, name, minutes, slots, main ingredients and uses_expiring.",
          {"query": {**NULLABLE_STRING, "description": "Text to match, or null for all"},
           "max_results": {"type": "integer", "minimum": 1, "maximum": 20},
           "exclude_allergens": {"type": "array", "items": ALLERGEN,
                                 "description": "Also remove these allergens, e.g. the guests' allergies of an "
                                                "event. Empty for none."}}),
    _tool("get_meal_plan", "The current approved meal plan.", {}),
    _tool("get_grocery_list", "The active grocery list and its estimated total.", {}),
    _tool("get_staff_summary", "Staff, their status on a date and month-to-date attendance counts.",
          {"local_date": {**NULLABLE_STRING, "description": "YYYY-MM-DD, or null for today"}}),
    _tool("explain_calculation", "Read-only pay breakdown for a staff member and a month, computed by code.",
          {"staff_name": {"type": "string"}, "period": {"type": "string", "description": "YYYY-MM"}}),
    _tool("adjust_inventory", "Update stock at once: used_all, used_some, added or discarded.",
          {"items": {"type": "array", "items": _obj({
              "name": {"type": "string"},
              "action": {"type": "string", "enum": ["used_all", "used_some", "added", "discarded"]},
              "quantity": {"type": ["number", "null"]},
              "unit": {"type": ["string", "null"], "description": "g, ml or pcs"},
          })}}),
    _tool("add_grocery_items", "Add items to the active grocery list at once.",
          {"items": {"type": "array", "items": _obj({
              "name": {"type": "string"},
              "quantity": {"type": ["number", "null"]},
              "unit": {"type": ["string", "null"], "description": "g, ml or pcs"},
          })}}),
    _tool("record_attendance", "Record a staff member's attendance for a date, only when the employer states it.",
          {"staff_name": {"type": "string"}, "local_date": DATE,
           "status": {"type": "string", "enum": ATTENDANCE_STATUSES},
           "note": NULLABLE_STRING}),
    _tool("plan_meals", "Propose a meal plan (at most 7 days) for the employer to approve. The server checks "
          "allergies and recipe ids, computes the grocery list and price, and creates an approval card.",
          {"from_date": DATE, "to_date": DATE,
           "meals": {"type": "array", "items": _obj({
               "date": DATE,
               "slot": {"type": "string", "enum": ["breakfast", "lunch", "dinner"]},
               "recipe_id": {"type": "integer"},
               "servings": {"type": ["integer", "null"], "description": "Default 3"},
               "why": {"type": "string", "description": "One short reason"},
           })},
           "notes": NULLABLE_STRING}),
    _tool("propose_salary_settlement", "Compute a staff member's pay for a month with the fixed rule and create "
          "an approval card. The employer approves it; no money moves.",
          {"staff_name": {"type": "string"}, "period": {"type": "string", "description": "YYYY-MM"}}),
    _tool("get_tasks", "The household task checklist for a date: time, title, who does it (staff or family) "
          "and whether it is done.",
          {"local_date": {**NULLABLE_STRING, "description": "YYYY-MM-DD, or null for today"}}),
    _tool("add_task", "Add a recurring household task, only when the employer asks for it. Staff tasks appear on "
          "the worker's Day Sheet; family tasks only on the family's pages. The server refuses staff tasks on "
          "the worker's weekly day off.",
          {"title": {"type": "string", "description": "Short task title"},
           "time": {"type": "string", "description": "HH:MM, 24-hour"},
           "days": {"type": "array", "description": "Weekdays it repeats on",
                    "items": {"type": "string", "enum": [d.lower() for d in WEEKDAYS]}},
           "assignee": {"type": "string", "enum": ["staff", "family"]},
           "notes": NULLABLE_STRING}),
    _tool("set_task_done", "Tick a task off (or undo it) on the family's checklist for a date.",
          {"title": {"type": "string", "description": "The task title, or a clear part of it"},
           "local_date": {**NULLABLE_STRING, "description": "YYYY-MM-DD, or null for today"},
           "done": {"type": "boolean"}}),
    _tool("suggest_memory", "Suggest remembering a lasting family preference, routine or house rule. It becomes an "
          "approval card; nothing is remembered until the employer approves it. Not for something the Household "
          "memory list already says, even in other words. Never for passwords, numbers, health details the "
          "family did not state, or opinions about the staff.",
          {"text": {"type": "string", "description": "One short sentence, at most 160 characters"},
           "category": {"type": "string", "enum": ["food", "routine", "shopping", "home", "other"]}}),
    _tool("forget_memory", "Propose deleting one remembered item when the employer asks to forget it. It makes a "
          "card; the memory is deleted only if the employer approves the card.",
          {"text": {"type": "string", "description": "The memory, or a clear part of it"}}),
    _tool("get_events", "The family calendar: events from a date on, with id, time, kind, guests, the guests' "
          "allergies, the plan status (approved, waiting for approval, not planned) and prep progress.",
          {"from_date": {**NULLABLE_STRING, "description": "YYYY-MM-DD, or null for today"},
           "days": {"type": "integer", "minimum": 1, "maximum": 365, "description": "How many days to look ahead"}}),
    _tool("add_event", "Add an event to the family calendar, only when the employer asks for it.",
          {"title": {"type": "string", "description": "Short title, e.g. \"Sam's birthday dinner\""},
           "date": DATE,
           "time": {**NULLABLE_STRING, "description": "HH:MM, 24-hour, or null"},
           "kind": {"type": "string", "enum": ["guests", "birthday", "school", "outing", "other"]},
           "guests": {"type": "integer", "minimum": 0, "maximum": 50,
                      "description": "People coming who are not household members"},
           "guest_allergies": {"type": "array", "items": ALLERGEN, "description": "Only allergies the employer "
                               "stated. \"Nuts\" means peanut and tree_nut."},
           "notes": NULLABLE_STRING}),
    _tool("plan_event", "Propose a prep plan for an event, for the employer to approve: a checklist (who does "
          "what, and when, between today and the event day), a menu from search_recipes ids, and extra items to "
          "buy. The server checks the family's and the guests' allergies and the helper's day off, prices the "
          "shopping and creates an approval card.",
          {"event_id": {"type": "integer", "description": "From get_events"},
           "checklist": {"type": "array", "items": _obj({
               "title": {"type": "string"},
               "due_date": DATE,
               "time": {"type": "string", "description": "HH:MM, 24-hour"},
               "assignee": {"type": "string", "enum": ["staff", "family"]},
           })},
           "menu": {"type": "array", "description": "Empty when the event has no food", "items": _obj({
               "recipe_id": {"type": "integer"},
               "servings": {"type": ["integer", "null"], "description": "Default: household members + guests"},
           })},
           "extras": {"type": "array", "description": "Other things to buy: decorations, drinks, candles",
                      "items": _obj({
                          "name": {"type": "string"},
                          "quantity": {"type": ["number", "null"]},
                          "unit": {"type": ["string", "null"], "description": "g, ml or pcs"},
                      })},
           "notes": NULLABLE_STRING}),
    _tool("get_budget", "A month's spending against the budget, computed by the server: totals, each category "
          "(spent, budget, used %, projection for this month, 3-month average, status), warnings with saving "
          "ideas, and last month's total. Quote these figures; never add up amounts yourself.",
          {"month": {**NULLABLE_STRING, "description": "YYYY-MM, or null for this month"}}),
    _tool("get_expenses", "A month's spending entries, newest first, with the month's total.",
          {"month": {**NULLABLE_STRING, "description": "YYYY-MM, or null for this month"},
           "category": {"type": ["string", "null"], "enum": [*budget.CATEGORIES, None],
                        "description": "Only this category, or null for all"}}),
    _tool("add_expense", "Record money the household has spent, only when the employer states the amount. Staff "
          "pay is recorded automatically when a pay run is approved: never add it here.",
          {"date": {**NULLABLE_STRING, "description": "YYYY-MM-DD, today or earlier; null for today"},
           "amount": {"type": "number", "description": "In the household currency, e.g. 45.5"},
           "category": {"type": "string", "enum": [k for k in budget.CATEGORIES if k != "staff"]},
           "description": {"type": "string", "description": "Short, e.g. \"Weekly grocery shop\""}}),
    _tool("set_budget", "Set or remove a category's monthly budget, only when the employer asks for it.",
          {"category": {"type": "string", "enum": list(budget.CATEGORIES)},
           "monthly_limit": {"type": ["number", "null"],
                             "description": "In the household currency; null or 0 removes the budget"}}),
]

TOOL_NAMES = {t["name"] for t in TOOL_SPECS}
_BY_NAME = {t["name"]: t for t in TOOL_SPECS}


def tool_spec(name: str) -> dict[str, Any]:
    return _BY_NAME[name]


@dataclass
class ToolContext:
    session: Session
    household: Household
    today: date
    proposal_ids: list[int] = field(default_factory=list)
    # Saved memories already shown to the AI as possible duplicates in this turn (see _suggest_memory).
    memories_shown: set[int] = field(default_factory=set)
    # The employer's messages in this chat. add_expense records only an amount stated there (see
    # _stated_amounts). Empty when the tools are not called from the chat (tests, scripts): no check then.
    employer_text: str = ""
    # The agent of the team now working (orchestrator) and every step taken in this turn, in order:
    # {"agent", "tool", "ok"} plus "target" for a handoff. Saved with the reply and shown under it (step_dict).
    agent: str = ""
    trace: list[dict[str, Any]] = field(default_factory=list)


def _date_or_today(value: Any, today: date) -> date:
    if value in (None, ""):
        return today
    try:
        return parse_date(str(value))
    except ValueError as exc:
        raise ServiceError(f"Bad date '{value}'. Use YYYY-MM-DD.") from exc


def _get_today(ctx: ToolContext, _args: dict[str, Any]) -> dict[str, Any]:
    s, hh, today = ctx.session, ctx.household, ctx.today
    waiting = events.pending_plan_ids(s, hh)
    return {
        "local_date": today.isoformat(), "weekday": weekday_name(today), "timezone": hh.timezone,
        "meals_today": [{"slot": e.slot, "recipe": r.name, "servings": e.servings}
                        for e, r in meals.meals_on(s, hh, today)],
        "tasks_today": [_task_row(t) for t in checklist.day_checklist(s, hh, today)["tasks"]],
        "events_next_14_days": [events.overview(s, hh, e, today, waiting)
                                for e in events.upcoming(s, hh, today, 14)],
        "staff": [{"name": st.name, "status_today": staff.today_status(s, st, today) or (
            "day_off (weekly)" if today.weekday() == st.weekly_day_off else "not recorded (counts as present)")}
            for st in staff_of(s, hh)],
        "pending_proposals": [{"id": p.id, "kind": p.kind, "title": p.title} for p in proposals.pending(s, hh)],
        "expiring_soon_count": len(inventory.expiring(s, hh, today, 3)),
    }


def _get_expiring(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    days = max(1, min(14, int(args.get("within_days") or 3)))
    items = inventory.expiring(ctx.session, ctx.household, ctx.today, days)
    return {"within_days": days, "items": [
        {"name": i.name, "quantity": i.quantity, "unit": i.unit, "location": i.location,
         "expiry_date": i.expiry_date.isoformat() if i.expiry_date else None,
         "days_left": inventory.days_left(i, ctx.today)} for i in items]}


def _search_inventory(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    items = inventory.search(ctx.session, ctx.household, args.get("query"), args.get("location") or "any")
    return {"items": [inventory.to_dict(i, ctx.today) for i in items]}


def _search_recipes(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    exclude = events.clean_allergies(args.get("exclude_allergens"))
    found = recipes.search(ctx.session, ctx.household, ctx.today, args.get("query"),
                           int(args.get("max_results") or 10), exclude)
    note = "Recipes containing household allergens were removed by the server."
    if exclude:
        note += " Also removed: " + ", ".join(a.replace("_", " ") for a in exclude) + "."
    return {"recipes": found, "note": note}


def _get_meal_plan(ctx: ToolContext, _args: dict[str, Any]) -> dict[str, Any]:
    plan = meals.current_plan(ctx.session, ctx.household, ctx.today)
    return {"plan": meals.plan_to_dict(ctx.session, ctx.household, plan, ctx.today) if plan else None}


def _get_grocery_list(ctx: ToolContext, _args: dict[str, Any]) -> dict[str, Any]:
    gl = meals.active_list(ctx.session, ctx.household)
    if gl is None:
        return {"list": None}
    data = meals.list_to_dict(ctx.session, ctx.household, gl)
    data["total"] = format_money(data["total_minor"], data["currency"])
    return {"list": data}


def _get_staff_summary(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    day = _date_or_today(args.get("local_date"), ctx.today)
    out = []
    for st in staff_of(ctx.session, ctx.household):
        rec = staff.record_on(ctx.session, st, day)
        out.append({
            "name": st.name, "role": st.role, "weekly_day_off": WEEKDAYS[st.weekly_day_off % 7],
            "date": day.isoformat(), "status": rec.status if rec else None,
            "status_note": None if rec else "not recorded (counts as present)",
            "month_to_date_counts": staff.month_counts_to(ctx.session, st, day),
        })
    return {"staff": out}


def _explain(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    st = staff_by_name(ctx.session, ctx.household, str(args.get("staff_name", "")))
    period = str(args.get("period") or month_str(ctx.today))
    return {"breakdown": staff.breakdown(ctx.session, st, period), "read_only": True}


def _adjust_inventory(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return {"results": inventory.adjust(ctx.session, ctx.household, list(args.get("items") or []))}


def _add_grocery(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    gl = meals.add_grocery_items(ctx.session, ctx.household, list(args.get("items") or []), source="chat")
    data = meals.list_to_dict(ctx.session, ctx.household, gl)
    return {"added": len(args.get("items") or []), "list_total": format_money(data["total_minor"], data["currency"]),
            "items": data["items"]}


def _record_attendance(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    st = staff_by_name(ctx.session, ctx.household, str(args.get("staff_name", "")))
    day = _date_or_today(args.get("local_date"), ctx.today)
    status = args.get("status")
    if status not in ATTENDANCE_STATUSES:
        raise ServiceError(f"status must be one of: {', '.join(ATTENDANCE_STATUSES)}")
    result = staff.set_attendance(ctx.session, st, day, status, args.get("note"))
    return {"recorded": True, "staff_name": st.name, **result}


def _plan_meals(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    proposal = meals.propose(ctx.session, ctx.household, ctx.today, args)
    ctx.proposal_ids.append(proposal.id)
    c = proposals.card(proposal)
    d = proposal.payload
    return {"proposal_id": proposal.id, "status": "pending", "summary": c["summary"],
            "meals": [{"date": m["date"], "slot": m["slot"], "recipe_name": m["recipe_name"]} for m in d["meals"]],
            "grocery_total": format_money(d["grocery_total_minor"], d["currency"]),
            "next_step": "Shown to the employer as an approval card. Only the employer can approve it."}


def _propose_salary(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    st = staff_by_name(ctx.session, ctx.household, str(args.get("staff_name", "")))
    period = str(args.get("period") or month_str(ctx.today))
    proposal = staff.propose_pay(ctx.session, ctx.household, st, period, ctx.today)
    ctx.proposal_ids.append(proposal.id)
    d = proposal.payload
    return {"proposal_id": proposal.id, "status": "pending", "staff_name": st.name, "period": d["period"],
            "net": format_money(d["net_minor"], d["currency"]), "net_minor": d["net_minor"],
            "unpaid_days": d["unpaid_days"], "deduction_minor": d["deduction_minor"],
            "next_step": "Shown to the employer as an approval card. Only the employer can approve it."}


def _task_row(t: dict[str, Any]) -> dict[str, Any]:
    row = {"time": t["time"], "title": t["title"], "for": t["assignee_label"], "done": t["done"]}
    if t.get("event_title"):
        row["prep_for_event"] = t["event_title"]
    return row


def _get_tasks(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    day = _date_or_today(args.get("local_date"), ctx.today)
    day_list = checklist.day_checklist(ctx.session, ctx.household, day)
    return {"date": day_list["date"], "weekday": weekday_name(day), "done": day_list["done_count"],
            "total": day_list["total"], "tasks": [_task_row(t) for t in day_list["tasks"]]}


def _add_task(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    task = tasks.create_task(ctx.session, ctx.household, {
        "title": args.get("title"), "time": args.get("time"), "days": args.get("days"),
        "assignee": args.get("assignee") or "staff", "notes": args.get("notes") or ""})
    out = tasks.to_dict(task, tasks.staff_label(ctx.session, ctx.household))
    return {"added": True, "title": out["title"], "time": out["time"], "for": out["assignee_label"],
            "days": [WEEKDAYS[d] for d in out["days"]]}


def _set_task_done(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    day = _date_or_today(args.get("local_date"), ctx.today)
    kind, task = checklist.find_item(ctx.session, ctx.household, args.get("title"), day)
    done = bool(args.get("done", True))
    if kind == "event":
        events.set_task_done(ctx.session, ctx.household, task.id, done)
        return {"title": task.title, "date": task.due_date.isoformat(), "done": done, "prep_task": True}
    tasks.set_done(ctx.session, ctx.household, task.id, day, done)
    return {"title": task.title, "date": day.isoformat(), "done": done}


def _suggest_memory(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    text = memory.clean_text(args.get("text"))
    # Code finds possible duplicates, the model judges them: no card until it has seen them once.
    hits = [m for m in memory.similar(ctx.session, ctx.household, text) if m.id not in ctx.memories_shown]
    if hits:
        ctx.memories_shown.update(m.id for m in hits if m.id is not None)
        return {"status": "not_created", "similar_saved_memories": [m.text for m in hits],
                "next_step": "No card yet. If a saved memory above already says this, even in other words, do not "
                             "call suggest_memory again: tell the employer it is already remembered and quote it. "
                             "If it says something new, call suggest_memory again with the same text."}
    proposal = memory.suggest(ctx.session, ctx.household, text, args.get("category"))
    if proposal.id not in ctx.proposal_ids:
        ctx.proposal_ids.append(proposal.id)
    return {"proposal_id": proposal.id, "status": "pending", "text": proposal.payload["text"],
            "next_step": "Shown to the employer as a card. It is remembered only if the employer approves it."}


def _forget_memory(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    proposal = memory.suggest_forget(ctx.session, ctx.household, args.get("text"))
    if proposal.id not in ctx.proposal_ids:
        ctx.proposal_ids.append(proposal.id)
    return {"proposal_id": proposal.id, "status": "pending", "text": proposal.payload["text"],
            "next_step": "Shown to the employer as a card. The memory is deleted only if the employer approves it."}


def _get_events(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    start = _date_or_today(args.get("from_date"), ctx.today)
    days = max(1, min(365, int(args.get("days") or 30)))
    end = start + timedelta(days=days)
    waiting = events.pending_plan_ids(ctx.session, ctx.household)
    found = [e for e in events.list_events(ctx.session, ctx.household, ctx.today, include_past=start < ctx.today)
             if start <= e.date <= end]
    return {"from_date": start.isoformat(), "to_date": end.isoformat(),
            "events": [events.overview(ctx.session, ctx.household, e, ctx.today, waiting) for e in found]}


def _add_event(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    event = events.create_event(ctx.session, ctx.household, ctx.today, {
        "title": args.get("title"), "date": args.get("date"), "time": args.get("time"), "kind": args.get("kind"),
        "guests": args.get("guests"), "guest_allergies": args.get("guest_allergies"), "notes": args.get("notes")})
    return {"added": True, **events.overview(ctx.session, ctx.household, event, ctx.today)}


def _plan_event(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    proposal = events.propose_plan(ctx.session, ctx.household, ctx.today, args)
    ctx.proposal_ids.append(proposal.id)
    d = proposal.payload
    return {"proposal_id": proposal.id, "status": "pending", "summary": proposals.card(proposal)["summary"],
            "event": d["event_title"], "menu": [m["recipe_name"] for m in d["menu"]],
            "checklist": [f"{c['due_date']} {c['time']} {c['title']} ({c['assignee_label']})" for c in d["checklist"]],
            "grocery_total": format_money(d["grocery_total_minor"], d["currency"]),
            "next_step": "Shown to the employer as an approval card. Only the employer can approve it."}


def _month_arg(ctx: ToolContext, value: Any) -> tuple[int, int]:
    return budget.month_of(value or None, ctx.today)


def _get_budget(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    return budget.overview(ctx.session, ctx.household, ctx.today, *_month_arg(ctx, args.get("month")))


def _get_expenses(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    year, month = _month_arg(ctx, args.get("month"))
    key = budget.clean_category(args["category"]) if args.get("category") else None
    found = budget.list_expenses(ctx.session, ctx.household, year, month, key)
    cur = ctx.household.currency
    return {"month": budget.month_label(year, month), "category": key, "count": len(found),
            "total": format_money(sum(e.amount_minor for e in found), cur),
            "expenses": [{"date": e.date.isoformat(), "amount": format_money(e.amount_minor, cur),
                          "category": budget.CATEGORIES.get(e.category, e.category), "description": e.description,
                          "from_pay_run": e.pay_run_id is not None} for e in found[:40]],
            "more": max(0, len(found) - 40)}


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _stated_amounts(text: str, currency: str) -> set[int]:
    """Every number the employer wrote, in minor units ("$45", "45.50", "1,200")."""
    out: set[int] = set()
    for raw in _NUMBER.findall(text):
        try:
            out.add(budget.amount_to_minor(raw, currency))
        except ServiceError:
            pass
    return out


def _add_expense(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    if args.get("category") == "staff":
        return {"error": "Staff pay is recorded when the employer approves a pay run. Propose a salary settlement "
                         "instead."}
    if ctx.employer_text:
        # Code, not only the prompt: never record an amount the employer did not write in this chat.
        try:
            minor = budget.amount_to_minor(args.get("amount"), ctx.household.currency)
        except ServiceError:
            minor = None
        if minor is None or minor not in _stated_amounts(ctx.employer_text, ctx.household.currency):
            return {"error": "The employer has not written this amount in this chat. Nothing was recorded. Ask "
                             "for the exact amount; never guess it from earlier spending."}
    e = budget.add_expense(ctx.session, ctx.household, ctx.today,
                           {"date": args.get("date"), "amount": args.get("amount"),
                            "category": args.get("category"), "description": args.get("description")},
                           source="chat")
    s = budget.summary(ctx.session, ctx.household, ctx.today, e.date.year, e.date.month)
    row = next((r for r in s["categories"] if r["category"] == e.category), None)
    cur = ctx.household.currency
    return {"added": True, "date": e.date.isoformat(), "amount": format_money(e.amount_minor, cur),
            "category": budget.CATEGORIES[e.category], "description": e.description,
            "category_spent_this_month": format_money(row["spent_minor"], cur) if row else None,
            "category_budget": format_money(row["limit_minor"], cur) if row and row["limit_minor"] else None,
            "warnings": [i["text"] for i in s["insights"] if i["category"] == e.category and i["level"] != "info"]}


def _set_budget(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    raw = args.get("monthly_limit")
    minor = budget.amount_to_minor(raw, ctx.household.currency, "monthly_limit") if raw not in (None, 0) else None
    key = budget.clean_category(args.get("category"))
    budget.set_limit(ctx.session, ctx.household, key, minor)
    return {"category": budget.CATEGORIES[key],
            "monthly_budget": format_money(minor, ctx.household.currency) if minor else "removed"}


HANDLERS = {
    "get_today": _get_today,
    "get_expiring_items": _get_expiring,
    "search_inventory": _search_inventory,
    "search_recipes": _search_recipes,
    "get_meal_plan": _get_meal_plan,
    "get_grocery_list": _get_grocery_list,
    "get_staff_summary": _get_staff_summary,
    "explain_calculation": _explain,
    "adjust_inventory": _adjust_inventory,
    "add_grocery_items": _add_grocery,
    "record_attendance": _record_attendance,
    "plan_meals": _plan_meals,
    "propose_salary_settlement": _propose_salary,
    "get_tasks": _get_tasks,
    "add_task": _add_task,
    "set_task_done": _set_task_done,
    "suggest_memory": _suggest_memory,
    "forget_memory": _forget_memory,
    "get_events": _get_events,
    "add_event": _add_event,
    "plan_event": _plan_event,
    "get_budget": _get_budget,
    "get_expenses": _get_expenses,
    "add_expense": _add_expense,
    "set_budget": _set_budget,
}

assert set(HANDLERS) == TOOL_NAMES

# What each tool did, in the employer's words: the "Show steps" list under a chat reply.
TOOL_LABELS = {
    "get_today": "Read today's overview",
    "get_expiring_items": "Checked food about to expire",
    "search_inventory": "Searched the kitchen stock",
    "search_recipes": "Searched recipes (allergens left out)",
    "get_meal_plan": "Read the meal plan",
    "get_grocery_list": "Read the grocery list",
    "get_staff_summary": "Read staff attendance",
    "explain_calculation": "Worked out a pay breakdown",
    "adjust_inventory": "Updated the kitchen stock",
    "add_grocery_items": "Added to the grocery list",
    "record_attendance": "Recorded attendance",
    "plan_meals": "Made a meal plan card for your approval",
    "propose_salary_settlement": "Made a salary card for your approval",
    "get_tasks": "Read the task list",
    "add_task": "Added a task",
    "set_task_done": "Updated a task",
    "suggest_memory": "Made a memory card for your approval",
    "forget_memory": "Made a forget card for your approval",
    "get_events": "Read the calendar",
    "add_event": "Added an event",
    "plan_event": "Made an event plan card for your approval",
    "get_budget": "Checked the budget",
    "get_expenses": "Read the spending list",
    "add_expense": "Recorded an expense",
    "set_budget": "Set a monthly budget",
}

assert set(TOOL_LABELS) == TOOL_NAMES


def step_dict(raw: Any) -> dict[str, Any] | None:
    """One saved step for the API: the agent's name and what it did. None for anything unknown.

    An empty agent is the single-agent mode (AGENT_MODE=single), shown as "HomeChef".
    """
    from .team import AGENTS

    if not isinstance(raw, dict):
        return None
    key = str(raw.get("agent") or "")
    if key and key not in AGENTS:
        return None
    tool = str(raw.get("tool") or "")
    if tool == "handoff":
        target = AGENTS.get(str(raw.get("target") or ""))
        if target is None:
            return None
        action = f"Passed the request to the {target.label} agent"
    elif tool in TOOL_LABELS:
        action = TOOL_LABELS[tool]
    else:
        return None
    return {"agent": AGENTS[key].label if key else "HomeChef", "action": action, "ok": bool(raw.get("ok"))}


def dispatch(ctx: ToolContext, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Run one tool call. Errors come back as {"error": ...} so the model can correct itself."""
    handler = HANDLERS.get(name)
    if handler is None:
        return {"error": f"Unknown tool '{name}'. Approvals are made only by the employer on the card."}
    if "__invalid_json__" in arguments:
        return {"error": "The arguments were not valid JSON."}
    try:
        return handler(ctx, arguments)
    except ServiceError as exc:
        ctx.session.rollback()
        return {"error": exc.detail}
    except Exception as exc:  # noqa: BLE001 - a bad tool call must never break the turn
        ctx.session.rollback()
        log.warning("tool %s failed: %r", name, exc)
        return {"error": f"Bad arguments for {name}."}


def snapshot_members(session: Session, household: Household) -> list[dict[str, Any]]:
    return [{"name": m.name, "role": m.role, "allergies": m.allergies, "dislikes": m.dislikes, "diet": m.diet}
            for m in members_of(session, household)]

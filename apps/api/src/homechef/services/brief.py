"""Morning brief: the code computes the facts, the model only writes them up."""

from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any

from sqlmodel import Session, select

from ..dates import iso_utc, utc_now, weekday_name
from ..llm import client as llm
from ..llm.prompts import BRIEF_INSTRUCTIONS
from ..models import Brief, Household
from ..money import format_money
from ..plain_text import plain_text
from . import budget, checklist, events, inventory, meals, proposals, staff
from .common import staff_of

log = logging.getLogger("homechef.brief")

EVENT_DAYS = 14  # the brief mentions events in the next two weeks
MAX_LINES = 7


def compute_facts(session: Session, household: Household, today: date) -> dict[str, Any]:
    expiring = inventory.expiring(session, household, today, 2)
    gl = meals.active_list(session, household)
    grocery = meals.list_to_dict(session, household, gl) if gl else None
    staff_today = []
    for st in staff_of(session, household):
        status = staff.today_status(session, st, today)
        if status is None and today.weekday() == st.weekly_day_off:
            status = "day_off (weekly)"
        staff_today.append({"name": st.name, "status": status or "expected (not recorded)"})
    pending = proposals.pending(session, household)
    checklist_today = checklist.day_checklist(session, household, today)
    waiting = events.pending_plan_ids(session, household)
    soon = [events.overview(session, household, e, today, waiting)
            for e in events.upcoming(session, household, today, EVENT_DAYS)][:4]
    month = budget.summary(session, household, today, today.year, today.month)
    warnings = [i for i in month["insights"] if i["level"] in ("bad", "warn")][:2]
    spent = month["total_spent_minor"]
    limit = month["total_limit_minor"]
    return {
        "events_next_14_days": [{k: e[k] for k in ("title", "date", "weekday", "time", "days_until", "guests",
                                                   "plan", "prep_done", "prep_total")} for e in soon],
        "tasks_today": {"total": checklist_today["total"], "done": checklist_today["done_count"],
                        "open": [f"{t['time']} {t['title']} ({t['assignee_label']})"
                                 for t in checklist_today["tasks"] if not t["done"]][:6]},
        "date": today.isoformat(),
        "weekday": weekday_name(today),
        "household": household.name,
        "meals_today": [{"slot": e.slot, "recipe": r.name} for e, r in meals.meals_on(session, household, today)],
        "expiring_within_2_days": [{"name": i.name, "days_left": inventory.days_left(i, today)} for i in expiring],
        "staff_today": staff_today,
        "pending_approvals": [{"kind": p.kind, "title": p.title} for p in pending],
        "grocery_items_open": sum(1 for i in grocery["items"] if not i["checked"]) if grocery else 0,
        "grocery_total": format_money(grocery["total_minor"], household.currency) if grocery else None,
        "budget_this_month": {
            "spent": format_money(spent, household.currency),
            "budget": format_money(limit, household.currency) if limit else None,
            "warnings": [w["text"] for w in warnings],
            "saving_idea": next((w["tip"] for w in warnings if w["tip"]), None),
        },
    }


def _days_text(n: int | None) -> str:
    if n is None:
        return "no date"
    if n < 0:
        return "expired"
    return "today" if n == 0 else f"{n} day{'s' if n != 1 else ''}"


def _event_text(event: dict[str, Any]) -> str:
    n = event.get("days_until", 0)
    d = date.fromisoformat(event["date"])
    when = "today" if n == 0 else "tomorrow" if n == 1 else f"on {event['weekday']} {d.day} {d.strftime('%b')}"
    text = f"{event['title']} {when}"
    if event.get("time"):
        text += f" at {event['time']}"
    if event.get("guests"):
        text += f", {event['guests']} guest{'s' if event['guests'] != 1 else ''}"
    if event.get("plan") == "approved":
        text += f" (prep {event.get('prep_done', 0)} of {event.get('prep_total', 0)} done)"
    elif event.get("plan") == "waiting for approval":
        text += " (plan waiting for approval)"
    elif event.get("guests"):
        text += " (not planned yet)"
    return text


def template_text(facts: dict[str, Any]) -> str:
    """Deterministic brief from the facts (fake mode, and the fallback when the model is unavailable)."""
    lines: list[str] = []
    if facts.get("date"):
        d = date.fromisoformat(facts["date"])
        lines.append(f"- Today is {facts.get('weekday', weekday_name(d))}, {d.day} {d.strftime('%B')}.")
    m = facts.get("meals_today") or []
    if m:
        lines.append("- Meals today: " + ", ".join(f"{x['recipe']} ({x['slot']})" for x in m) + ".")
    else:
        lines.append("- No meals are planned for today yet.")
    exp = facts.get("expiring_within_2_days") or []
    if exp:
        lines.append("- Use soon: " + ", ".join(f"{x['name']} ({_days_text(x.get('days_left'))})" for x in exp) + ".")
    for s in facts.get("staff_today") or []:
        status = str(s.get("status", "")).replace("_", " ")
        lines.append(f"- {s['name']}: {status} today.")
    coming = facts.get("events_next_14_days") or []
    if coming:
        lines.append("- Coming up: " + "; ".join(_event_text(e) for e in coming[:2]) + ".")
    money = facts.get("budget_this_month") or {}
    if money.get("warnings"):
        lines.append(f"- Budget: {money['warnings'][0]}")
    pending = facts.get("pending_approvals") or []
    if pending:
        lines.append(f"- {len(pending)} card{'s' if len(pending) != 1 else ''} waiting for your approval.")
    lines = lines[:MAX_LINES]
    unplanned = next((e for e in coming if e.get("plan") == "not planned" and e.get("guests")), None)
    if exp and not m:
        suggestion = f"Plan meals that use the {exp[0]['name']} first."
    elif exp:
        suggestion = f"Check that today's cooking uses the {exp[0]['name']} before it expires."
    elif pending:
        suggestion = "Review the cards waiting for your approval."
    elif unplanned:
        suggestion = f"Ask HomeChef to plan {unplanned['title']}: a checklist, a menu and the shopping."
    elif money.get("saving_idea"):
        suggestion = money["saving_idea"]
    elif facts.get("grocery_items_open"):
        suggestion = f"The grocery list has {facts['grocery_items_open']} open items ({facts.get('grocery_total')})."
    else:
        suggestion = "Ask HomeChef to plan the next few days of meals."
    return "\n".join(lines) + f"\nSuggestion: {suggestion}"


def to_dict(brief: Brief) -> dict[str, Any]:
    return {"date": brief.date.isoformat(), "text": brief.text, "generated_at": iso_utc(brief.generated_at),
            "facts": brief.facts}


def get_today(session: Session, household: Household, today: date) -> Brief | None:
    return session.exec(select(Brief).where(Brief.household_id == household.id, Brief.date == today)).first()


def generate(session: Session, household: Household, today: date) -> Brief:
    facts = compute_facts(session, household, today)
    try:
        result = llm.respond("brief", BRIEF_INSTRUCTIONS, [{"role": "user", "content": json.dumps(facts)}])
        text = plain_text(result.text.strip()) or template_text(facts)
        facts_out = dict(facts)
    except llm.LLMError as exc:
        log.warning("brief fell back to the template: %s", exc.kind)
        text = template_text(facts)
        facts_out = {**facts, "fallback": exc.kind}
    brief = get_today(session, household, today)
    if brief is None:
        brief = Brief(household_id=household.id, date=today, text=text, facts=facts_out)
    else:
        brief.text, brief.facts, brief.generated_at = text, facts_out, utc_now()
    session.add(brief)
    session.commit()
    session.refresh(brief)
    return brief

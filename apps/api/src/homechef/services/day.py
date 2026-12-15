"""Tasks and the worker's Day Sheet (contract 7.1)."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlmodel import Session

from .. import allergens as allergen_rules
from ..dates import now_local, weekday_name
from ..models import DayTask, Household, Recipe, Staff
from . import events, meals, tasks
from .common import members_of
from .recipes import all_allergens


def tasks_for(session: Session, household: Household, day: date) -> list[DayTask]:
    """The worker's tasks for the Day Sheet: staff tasks only (family tasks stay with the family)."""
    return tasks.tasks_on(session, household, day, assignee="staff")


def _fmt_qty(quantity: float, unit: str) -> float:
    if unit == "pcs":
        return round(quantity * 2) / 2 or 0.5
    return float(round(quantity))


def rights_and_help(household: Household) -> list[str]:
    return [
        "You have one day off each week.",
        "Your pay is due on time each month. Ask if anything is unclear.",
        "You can say no to work that is unsafe.",
        f"If you feel unsafe or need urgent help, call {household.emergency_number}.",
    ]


def greeting(household: Household, name: str) -> str:
    hour = now_local(household.timezone).hour
    part = "morning" if hour < 12 else "afternoon" if hour < 17 else "evening"
    return f"Good {part}, {name}"


def _meal(recipe: Recipe, servings: int, slot: str, people: list[tuple[str, list[str]]],
          event: str | None = None) -> dict[str, Any]:
    scale = servings / recipe.servings
    bad = allergen_rules.conflicts(all_allergens(recipe), people)
    warnings = [f"Contains {a.replace('_', ' ')}: not safe for {who}. Ask before cooking." for who, a in bad]
    return {
        "slot": slot, "event": event, "recipe_name": recipe.name, "servings": servings, "minutes": recipe.minutes,
        "ingredients": [{"name": i["name"], "quantity": _fmt_qty(float(i["quantity"]) * scale, i["unit"]),
                         "unit": i["unit"], "staple": bool(i.get("staple"))} for i in recipe.ingredients],
        "steps": list(recipe.steps),
        "allergy_warnings": warnings,
    }


def day_sheet(session: Session, household: Household, staff: Staff, today: date) -> dict[str, Any]:
    members = members_of(session, household)
    alerts = [allergen_rules.alert_line(m.name, a) for m in members for a in m.allergies]
    member_pairs = [(m.name, list(m.allergies)) for m in members]
    day_meals = [_meal(recipe, entry.servings, entry.slot, member_pairs)
                 for entry, recipe in meals.meals_on(session, household, today)]

    # Events: the helper sees only what the work needs. Prep tasks due today, the dishes of an approved
    # plan on the event day, and the guests' allergies on those days. Never the event notes.
    prep = events.tasks_due(session, household, today, assignee="staff")
    todays = events.events_on(session, household, today)
    relevant = {e.id: e for e in todays} | {e.id: e for _, e in prep}
    for event in sorted(relevant.values(), key=lambda e: (e.date, e.time, e.id or 0)):
        alerts += [allergen_rules.guest_alert_line(event.title, a) for a in event.guest_allergies]
    for event in todays:
        people = member_pairs + ([(events.GUESTS, list(event.guest_allergies))] if event.guest_allergies else [])
        for dish in (event.plan or {}).get("menu", []):
            recipe = session.get(Recipe, dish.get("recipe_id"))
            if recipe is not None:
                day_meals.append(_meal(recipe, int(dish.get("servings") or recipe.servings), "event", people,
                                       event.title))

    day_tasks = [{"id": t.id, "kind": "routine", "time": t.time, "title": t.title, "notes": t.notes}
                 for t in tasks_for(session, household, today)]
    day_tasks += [{"id": t.id, "kind": "event", "time": t.time, "title": t.title, "notes": f"For {e.title}."}
                  for t, e in prep]
    day_tasks.sort(key=lambda t: (t["time"], t["kind"] == "event", t["id"]))
    return {
        "date": today.isoformat(),
        "worker_name": staff.name,
        "household_name": household.name,
        "greeting": greeting(household, staff.name),
        "allergy_alerts": alerts,
        "tasks": day_tasks,
        "meals": day_meals,
        "house_notes": [line.strip() for line in household.house_notes.splitlines() if line.strip()],
        "rights_and_help": rights_and_help(household),
        "emergency_number": household.emergency_number,
    }


def sheet_text(sheet: dict[str, Any]) -> str:
    """Plain-text Day Sheet for the Sathi instructions."""
    d = date.fromisoformat(sheet["date"])
    out = [f"Date: {sheet['date']} ({weekday_name(d)})", "Allergy alerts:"]
    out += [f"- {a}" for a in sheet["allergy_alerts"]] or ["- none"]
    out.append("Tasks:")
    out += [f"- {t['time']} {t['title']}. {t['notes']}".rstrip() for t in sheet["tasks"]] or ["- none"]
    out.append("Meals:")
    for m in sheet["meals"]:
        out.append(f"## {m['slot']}: {m['recipe_name']} ({m['servings']} servings, {m['minutes']} minutes)")
        if m.get("event"):
            out.append(f"For the event: {m['event']}")
        out.append("Ingredients: " + ", ".join(f"{i['name']} {i['quantity']:g} {i['unit']}" for i in m["ingredients"]))
        out.append("Steps:")
        out += [f"{n}. {s}" for n, s in enumerate(m["steps"], 1)]
        out += [f"Warning: {w}" for w in m["allergy_warnings"]]
    if not sheet["meals"]:
        out.append("- no meals planned")
    out.append("House notes:")
    out += [f"- {n}" for n in sheet["house_notes"]] or ["- none"]
    out.append("Rights and help:")
    out += [f"- {r}" for r in sheet["rights_and_help"]]
    out.append(f"Emergency number: {sheet['emergency_number']}")
    return "\n".join(out)

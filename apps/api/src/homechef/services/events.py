"""Family calendar: guests, birthdays, school events and outings, and the prep plan for an event.

Rules (code, not the model):
- An event is added for today or later (at most a year ahead). It has an optional HH:MM time, a kind,
  the number of guests (0-50) and the guests' allergies (the shared allergen list; "nuts" means peanuts
  and tree nuts).
- The AI can only propose a prep plan: an "event_plan" approval card with a checklist, a menu from the
  recipe list and extra shopping. The server checks every dish and food extra against the family's AND
  the guests' allergies, prices the shopping, and a person approves the card.
- A prep task is due between today and the event day. A staff task is never due on the helper's weekly
  day off, and at most MAX_STAFF_PREP_PER_DAY staff prep tasks fall on one day, so the load stays fair.
- Approving the card adds the prep tasks to the family's checklist (staff tasks also to the worker's Day
  Sheet on their due date), the menu to the event day's Day Sheet, and the shopping to the grocery list.
  Approving a newer plan for the same event replaces the older plan's open tasks and unbought shopping.
- Allergies are checked again when the card is approved, and whenever the plan is shown: if the
  guests' allergies changed, approval is refused and the worker's Day Sheet shows a warning.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlmodel import Session, select

from .. import allergens as allergen_rules
from ..dates import iso_utc, nice_date, parse_date, utc_now, weekday_name
from ..errors import Conflict, NotFound, ServiceError
from ..models import Event, EventTask, GroceryItem, GroceryList, Household, Proposal, Recipe
from ..money import format_money, round_half_up
from . import meals, tasks
from .common import canonical_name, members_of, normalise_unit, staff_of, today_for
from .recipes import all_allergens

KINDS = ("guests", "birthday", "school", "outing", "other")
MAX_UPCOMING = 40
MAX_DAYS_AHEAD = 365
MAX_GUESTS = 50
MAX_TASKS_PER_EVENT = 30
MAX_PLAN_TASKS = 15
MAX_DISHES = 6
MAX_EXTRAS = 10
MAX_SERVINGS = 60
MAX_STAFF_PREP_PER_DAY = 4
GUESTS = "a guest"  # how the guests appear in allergy messages

# Words people use for allergies -> the shared vocabulary. "Nuts" covers both kinds, to be safe.
ALLERGY_ALIASES: dict[str, tuple[str, ...]] = {
    "nut": ("peanut", "tree_nut"), "nuts": ("peanut", "tree_nut"),
    "peanuts": ("peanut",), "groundnut": ("peanut",), "groundnuts": ("peanut",),
    "tree_nuts": ("tree_nut",), "treenut": ("tree_nut",), "treenuts": ("tree_nut",),
    "dairy": ("milk",), "lactose": ("milk",), "eggs": ("egg",), "gluten": ("wheat",),
    "seafood": ("fish", "shellfish"), "shrimp": ("shellfish",), "prawn": ("shellfish",), "prawns": ("shellfish",),
    "soya": ("soy",), "sesame_seed": ("sesame",), "sesame_seeds": ("sesame",),
}


# --- validation -------------------------------------------------------------------------------

def clean_allergies(value: Any) -> list[str]:
    if value is None:
        return []
    found: set[str] = set()
    for raw in [value] if isinstance(value, str) else value:
        key = "_".join(str(raw).strip().lower().replace("-", " ").split())
        if key in allergen_rules.VOCABULARY:
            found.add(key)
        elif key in ALLERGY_ALIASES:
            found.update(ALLERGY_ALIASES[key])
        else:
            names = ", ".join(a.replace("_", " ") for a in allergen_rules.VOCABULARY)
            raise ServiceError(f"Unknown allergy '{raw}'. Use: {names}.")
    return [a for a in allergen_rules.VOCABULARY if a in found]


def clean_kind(value: Any) -> str:
    text = str(value or "other").strip().lower()
    if text not in KINDS:
        raise ServiceError(f"kind must be one of: {', '.join(KINDS)}.")
    return text


def _clean_guests(value: Any) -> int:
    if value is None or value == "":
        return 0
    if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
        raise ServiceError("guests must be a whole number.")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ServiceError("guests must be a whole number.") from exc
    if not 0 <= number <= MAX_GUESTS:
        raise ServiceError(f"guests must be between 0 and {MAX_GUESTS}.")
    return number


def _clean_date(value: Any, field: str = "date") -> date:
    if isinstance(value, date):
        return value
    try:
        return parse_date(str(value or "").strip())
    except ValueError as exc:
        raise ServiceError(f"{field} must be a date: YYYY-MM-DD.") from exc


def _event_date(value: Any, today: date) -> date:
    day = _clean_date(value)
    if day < today:
        raise ServiceError(f"{nice_date(day)} is in the past. Today is {nice_date(today)}.")
    if day > today + timedelta(days=MAX_DAYS_AHEAD):
        raise ServiceError("Events can be at most a year ahead.")
    return day


def _optional_time(value: Any) -> str:
    text = str(value or "").strip()
    return tasks.clean_time(text) if text else ""


def _noun(allergen: str) -> str:
    return allergen_rules.ALLERGEN_TEXT.get(allergen, (allergen.replace("_", " "), ""))[0]


def _nouns(conflicts: list[tuple[str, str]]) -> str:
    return ", ".join(dict.fromkeys(_noun(a) for _, a in conflicts))


def _who(conflicts: list[tuple[str, str]]) -> str:
    return "; ".join(f"{name} is allergic to {_noun(a)}" for name, a in dict.fromkeys(conflicts))


def _people(session: Session, household: Household, event: Event) -> list[tuple[str, list[str]]]:
    """Everyone whose allergies the food must respect: the members, plus the guests as one entry."""
    people = [(m.name, list(m.allergies)) for m in members_of(session, household)]
    if event.guest_allergies:
        people.append((GUESTS, list(event.guest_allergies)))
    return people


# --- events -----------------------------------------------------------------------------------

def _order(event: Event) -> tuple[date, str, int]:
    return (event.date, event.time or "99:99", event.id or 0)


def list_events(session: Session, household: Household, today: date, include_past: bool = False) -> list[Event]:
    stmt = select(Event).where(Event.household_id == household.id)
    if not include_past:
        stmt = stmt.where(Event.date >= today)
    return sorted(session.exec(stmt), key=_order)


def upcoming(session: Session, household: Household, today: date, days: int) -> list[Event]:
    last = today + timedelta(days=days)
    return [e for e in list_events(session, household, today) if e.date <= last]


def events_on(session: Session, household: Household, day: date) -> list[Event]:
    rows = session.exec(select(Event).where(Event.household_id == household.id, Event.date == day))
    return sorted(rows, key=_order)


def get_event(session: Session, household: Household, event_id: int) -> Event:
    event = session.get(Event, event_id)
    if event is None or event.household_id != household.id:
        raise NotFound("event_not_found")
    return event


def tasks_of(session: Session, event: Event) -> list[EventTask]:
    rows = session.exec(select(EventTask).where(EventTask.event_id == event.id))
    return sorted(rows, key=lambda t: (t.due_date, t.time, t.id or 0))


def task_to_dict(task: EventTask, staff_label: str) -> dict[str, Any]:
    return {"id": task.id, "event_id": task.event_id, "title": task.title, "due_date": task.due_date.isoformat(),
            "time": task.time, "assignee": task.assignee,
            "assignee_label": staff_label if task.assignee == "staff" else "Family",
            "source": task.source, "done": task.done}


def plan_warnings(session: Session, household: Household, event: Event) -> list[str]:
    """Live allergy check of an approved plan (the family's or the guests' allergies may have changed)."""
    if not event.plan:
        return []
    people = _people(session, household, event)
    out: list[str] = []
    for dish in event.plan.get("menu", []):
        recipe = session.get(Recipe, dish.get("recipe_id"))
        bad = allergen_rules.conflicts(all_allergens(recipe), people) if recipe else []
        if bad:
            out.append(f"{dish.get('recipe_name')} contains {_nouns(bad)}, and {_who(bad)}. "
                       "Do not serve it: ask HomeChef for a new plan.")
    for name in event.plan.get("extras", []):
        bad = allergen_rules.conflicts(allergen_rules.scan_text(name), people)
        if bad:
            out.append(f"The {name} may contain {_nouns(bad)}, and {_who(bad)}.")
    return out


def to_dict(session: Session, household: Household, event: Event, today: date) -> dict[str, Any]:
    label = tasks.staff_label(session, household)
    rows = tasks_of(session, event)
    plan = None
    if event.plan:
        plan = {"menu": event.plan.get("menu", []), "extras": event.plan.get("extras", []),
                "notes": event.plan.get("notes"), "approved_at": event.plan.get("approved_at"),
                "warnings": plan_warnings(session, household, event)}
    return {
        "id": event.id, "title": event.title, "date": event.date.isoformat(), "time": event.time,
        "kind": event.kind, "guests": event.guests, "guest_allergies": list(event.guest_allergies),
        "notes": event.notes, "days_until": (event.date - today).days, "plan": plan,
        "tasks": [task_to_dict(t, label) for t in rows], "done_count": sum(1 for t in rows if t.done),
        "total": len(rows),
    }


def create_event(session: Session, household: Household, today: date, data: dict[str, Any]) -> Event:
    title = tasks.clean_text(data.get("title"), "title", 80, True)
    day = _event_date(data.get("date"), today)
    coming = list_events(session, household, today)
    if len(coming) >= MAX_UPCOMING:
        raise Conflict(f"The calendar is full ({MAX_UPCOMING} upcoming events). Delete one first.")
    if any(e.date == day and e.title.lower() == title.lower() for e in coming):
        raise Conflict(f"'{title}' is already on the calendar for {nice_date(day)}.")
    event = Event(household_id=household.id, title=title, date=day, time=_optional_time(data.get("time")),
                  kind=clean_kind(data.get("kind")), guests=_clean_guests(data.get("guests")),
                  guest_allergies=clean_allergies(data.get("guest_allergies")),
                  notes=tasks.clean_text(data.get("notes"), "notes", 300, False))
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


def update_event(session: Session, household: Household, today: date, event_id: int,
                 data: dict[str, Any]) -> Event:
    event = get_event(session, household, event_id)
    if "title" in data:
        event.title = tasks.clean_text(data["title"], "title", 80, True)
    if "date" in data:
        day = _event_date(data["date"], today)
        late = [t for t in tasks_of(session, event) if not t.done and t.due_date > day]
        if late:
            names = ", ".join(t.title for t in late[:3])
            raise ServiceError(f"Some prep tasks are due after {nice_date(day)} ({names}). "
                               "Delete them or move the event to a later date.")
        event.date = day
    if "time" in data:
        event.time = _optional_time(data["time"])
    if "kind" in data:
        event.kind = clean_kind(data["kind"])
    if "guests" in data:
        event.guests = _clean_guests(data["guests"])
    if "guest_allergies" in data:
        event.guest_allergies = clean_allergies(data["guest_allergies"])
    if "notes" in data:
        event.notes = tasks.clean_text(data["notes"], "notes", 300, False)
    event.updated_at = utc_now()
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


def _open_shopping(session: Session, household: Household, event_id: int) -> list[GroceryItem]:
    """Unbought items an approved plan of this event added to the active grocery list."""
    list_ids = [gl.id for gl in session.exec(select(GroceryList).where(GroceryList.household_id == household.id,
                                                                       GroceryList.status == "active"))]
    if not list_ids:
        return []
    return list(session.exec(select(GroceryItem).where(
        GroceryItem.grocery_list_id.in_(list_ids),  # type: ignore[union-attr]
        GroceryItem.event_id == event_id, GroceryItem.checked == False)))  # noqa: E712


def delete_event(session: Session, household: Household, event_id: int) -> None:
    """Delete an event with its prep tasks and its unbought shopping (bought items stay on the list)."""
    event = get_event(session, household, event_id)
    for task in tasks_of(session, event):
        session.delete(task)
    for item in _open_shopping(session, household, event.id):
        session.delete(item)
    session.flush()
    session.delete(event)
    session.commit()


# --- prep tasks -------------------------------------------------------------------------------

def _staff_load(session: Session, household: Household, day: date, replacing_event: int | None = None) -> int:
    """Staff prep tasks already due on `day`, over all events. The open plan tasks of `replacing_event`
    are not counted: a newer plan for that event replaces them."""
    rows = session.exec(select(EventTask).where(EventTask.household_id == household.id, EventTask.due_date == day,
                                                EventTask.assignee == "staff"))
    return sum(1 for t in rows
               if not (t.event_id == replacing_event and t.source == "plan" and not t.done))


def _load_error(day: date) -> ServiceError:
    return ServiceError(f"Too many staff tasks on {nice_date(day)}: at most {MAX_STAFF_PREP_PER_DAY} prep tasks a "
                        "day for the helper, counting other events. Move some to another day or to the family.")


def _clean_prep(session: Session, household: Household, today: date, event: Event, item: Any,
                protected: set[int]) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ServiceError("Each checklist item needs title, due_date, time and assignee.")
    title = tasks.clean_text(item.get("title"), "title", 80, True)
    due = _clean_date(item.get("due_date"), "due_date")
    if due < today:
        raise ServiceError(f"'{title}' is due {nice_date(due)}, which is in the past. Today is {nice_date(today)}.")
    if due > event.date:
        raise ServiceError(f"'{title}' is due {nice_date(due)}, after the event ({nice_date(event.date)}).")
    time = tasks.clean_time(item.get("time"))
    assignee = tasks.clean_assignee(item.get("assignee") or "family")
    if assignee == "staff":
        if not staff_of(session, household):
            raise ServiceError("There is no staff member. Give the task to the family.")
        if due.weekday() in protected:
            raise ServiceError(f"'{title}': {weekday_name(due)} {nice_date(due)} is the helper's weekly day off. "
                               "Choose another day or give the task to the family.")
    return {"title": title, "due_date": due.isoformat(), "time": time, "assignee": assignee}


def get_task(session: Session, household: Household, task_id: int) -> EventTask:
    task = session.get(EventTask, task_id)
    if task is None or task.household_id != household.id:
        raise NotFound("event_task_not_found")
    return task


def add_task(session: Session, household: Household, today: date, event_id: int, data: dict[str, Any]) -> EventTask:
    """A prep task the family adds by hand (no approval needed: a person typed it)."""
    event = get_event(session, household, event_id)
    if event.date < today:
        raise ServiceError("This event has already passed.")
    if len(tasks_of(session, event)) >= MAX_TASKS_PER_EVENT:
        raise Conflict(f"An event can have at most {MAX_TASKS_PER_EVENT} prep tasks.")
    clean = _clean_prep(session, household, today, event, data, tasks.protected_days(session, household))
    due = parse_date(clean["due_date"])
    if clean["assignee"] == "staff" and _staff_load(session, household, due) >= MAX_STAFF_PREP_PER_DAY:
        raise _load_error(due)
    task = EventTask(household_id=household.id, event_id=event.id, title=clean["title"], due_date=due,
                     time=clean["time"], assignee=clean["assignee"], source="manual")
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def set_task_done(session: Session, household: Household, task_id: int, done: bool) -> EventTask:
    task = get_task(session, household, task_id)
    task.done, task.done_at = done, (utc_now() if done else None)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def delete_task(session: Session, household: Household, task_id: int) -> None:
    session.delete(get_task(session, household, task_id))
    session.commit()


def tasks_due(session: Session, household: Household, day: date,
              assignee: str | None = None) -> list[tuple[EventTask, Event]]:
    rows = session.exec(select(EventTask).where(EventTask.household_id == household.id, EventTask.due_date == day))
    out = []
    for task in rows:
        event = session.get(Event, task.event_id)
        if event is not None and (assignee is None or task.assignee == assignee):
            out.append((task, event))
    return sorted(out, key=lambda pair: (pair[0].time, pair[0].id or 0))


def open_tasks(session: Session, household: Household, today: date) -> list[tuple[EventTask, Event]]:
    """Prep tasks not yet done, of events from today on (for "mark X as done" on any day)."""
    out = []
    for event in list_events(session, household, today):
        out += [(t, event) for t in tasks_of(session, event) if not t.done]
    return out


# --- the AI's prep plan (an approval card) ----------------------------------------------------

def _clean_extras(value: Any, people: list[tuple[str, list[str]]]) -> list[dict[str, Any]]:
    items = list(value or [])
    if len(items) > MAX_EXTRAS:
        raise ServiceError(f"At most {MAX_EXTRAS} extra items.")
    out: list[dict[str, Any]] = []
    for raw in items:
        if not isinstance(raw, dict):
            raise ServiceError("Each extra item needs name, quantity and unit.")
        name = canonical_name(tasks.clean_text(raw.get("name"), "extra item", 60, True))
        qty = raw.get("quantity")
        try:
            quantity = 1.0 if qty in (None, "") else float(qty)
        except (TypeError, ValueError) as exc:
            raise ServiceError(f"Bad quantity for '{name}'.") from exc
        if not 0 < quantity <= 10_000:
            raise ServiceError(f"Bad quantity for '{name}'.")
        quantity, unit = normalise_unit(quantity, raw.get("unit") or "pcs")
        bad = allergen_rules.conflicts(allergen_rules.scan_text(name), people)
        if bad:
            raise ServiceError(f"Allergy conflict: '{name}' contains {_nouns(bad)}, and {_who(bad)}. "
                               "Leave it out or choose something safe.", 422)
        out.append({"name": name, "quantity": meals.round_quantity(quantity, unit), "unit": unit})
    return out


def _with_extras(session: Session, grocery: list[dict[str, Any]],
                 extras: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    prices = meals.price_table(session)
    lines = [dict(line) for line in grocery]
    for extra in extras:
        line = next((x for x in lines if x["name"] == extra["name"] and x["unit"] == extra["unit"]), None)
        if line is None:
            line = {**extra, "est_price_minor": 0}
            lines.append(line)
        else:
            line["quantity"] += extra["quantity"]
        price = prices.get((line["name"], line["unit"]))
        line["est_price_minor"] = (meals.UNKNOWN_PRICE_MINOR if price is None
                                   else round_half_up(line["quantity"] * price))
    return lines, sum(x["est_price_minor"] for x in lines)


def propose_plan(session: Session, household: Household, today: date, args: dict[str, Any]) -> Proposal:
    """Validate a prep plan and create a pending "event_plan" card. Nothing changes until a person approves."""
    try:
        event_id = int(args.get("event_id"))  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ServiceError("event_id is required: use an id from get_events.") from exc
    event = session.get(Event, event_id)
    if event is None or event.household_id != household.id:
        raise ServiceError(f"Unknown event_id {event_id}. Use an id from get_events.", 404)
    if event.date < today:
        raise ServiceError("This event has already passed.")

    raw_tasks = list(args.get("checklist") or [])
    if not raw_tasks:
        raise ServiceError("The checklist needs at least one task.")
    if len(raw_tasks) > MAX_PLAN_TASKS:
        raise ServiceError(f"Keep the checklist to {MAX_PLAN_TASKS} tasks or fewer.")
    protected = tasks.protected_days(session, household)
    label = tasks.staff_label(session, household)
    keep = [t for t in tasks_of(session, event) if t.source != "plan" or t.done]
    if len(keep) + len(raw_tasks) > MAX_TASKS_PER_EVENT:
        raise ServiceError(f"An event can have at most {MAX_TASKS_PER_EVENT} prep tasks.")
    checklist: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    load: dict[date, int] = {}
    for item in raw_tasks:
        clean = _clean_prep(session, household, today, event, item, protected)
        key = (clean["title"].lower(), clean["due_date"])
        if key in seen:
            raise ServiceError(f"'{clean['title']}' is in the checklist twice.")
        seen.add(key)
        if clean["assignee"] == "staff":
            due = parse_date(clean["due_date"])
            if due not in load:
                load[due] = _staff_load(session, household, due, replacing_event=event.id)
            load[due] += 1
            if load[due] > MAX_STAFF_PREP_PER_DAY:
                raise _load_error(due)
        checklist.append({**clean, "assignee_label": label if clean["assignee"] == "staff" else "Family"})
    checklist.sort(key=lambda c: (c["due_date"], c["time"]))

    people = _people(session, household, event)
    members = members_of(session, household)
    default_servings = max(1, len(members) + event.guests)
    raw_menu = list(args.get("menu") or [])
    if len(raw_menu) > MAX_DISHES:
        raise ServiceError(f"At most {MAX_DISHES} dishes.")
    menu: list[dict[str, Any]] = []
    chosen: list[tuple[Recipe, int]] = []
    notes: list[str] = []
    for dish in raw_menu:
        if not isinstance(dish, dict):
            raise ServiceError("Each menu item needs recipe_id and servings.")
        try:
            recipe = session.get(Recipe, int(dish.get("recipe_id")))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            recipe = None
        if recipe is None:
            raise ServiceError(f"Unknown recipe_id {dish.get('recipe_id')}. Use ids from search_recipes.")
        if any(m["recipe_id"] == recipe.id for m in menu):
            raise ServiceError(f"'{recipe.name}' is on the menu twice.")
        bad = allergen_rules.conflicts(all_allergens(recipe), people)
        if bad:
            raise ServiceError(
                f"Allergy conflict: '{recipe.name}' (recipe {recipe.id}) contains {_nouns(bad)}, and {_who(bad)}. "
                "The plan was rejected. Choose another recipe (search_recipes with exclude_allergens).", 422)
        servings = dish.get("servings")
        try:
            servings = default_servings if servings in (None, "") else int(servings)
        except (TypeError, ValueError) as exc:
            raise ServiceError("servings must be a whole number.") from exc
        if not 1 <= servings <= MAX_SERVINGS:
            raise ServiceError(f"servings must be between 1 and {MAX_SERVINGS}.")
        for m in members:
            for dislike in m.dislikes:
                if any(dislike.lower() in i["name"] for i in recipe.ingredients):
                    notes.append(f"{m.name} dislikes {dislike}: '{recipe.name}' contains it.")
        chosen.append((recipe, servings))
        menu.append({"recipe_id": recipe.id, "recipe_name": recipe.name, "servings": servings,
                     "minutes": recipe.minutes})
    extras = _clean_extras(args.get("extras"), people)
    grocery, total = meals.grocery_delta(session, household, chosen)
    grocery, total = _with_extras(session, grocery, extras)

    allergic = [f"{'guests' if name == GUESTS else name} ({', '.join(a.replace('_', ' ') for a in al)})"
                for name, al in people if al]
    checked = f"{len(menu)} dish{'es' if len(menu) != 1 else ''}"
    if extras:
        checked += f" and {len(extras)} extra item{'s' if len(extras) != 1 else ''}"
    check_notes = [f"Checked {checked} against allergies: " + (", ".join(allergic) or "none recorded")
                   + ". No conflicts."] + sorted(set(notes))
    details = {
        "event_id": event.id, "event_title": event.title, "event_date": event.date.isoformat(),
        "event_time": event.time, "guests": event.guests, "guest_allergies": list(event.guest_allergies),
        "checklist": checklist, "menu": menu, "extras": [e["name"] for e in extras],
        "grocery": grocery, "grocery_total_minor": total, "currency": household.currency,
        "allergy_check": {"ok": True, "notes": check_notes},
        "notes": (str(args["notes"]).strip()[:500] or None) if args.get("notes") else None,
    }
    proposal = Proposal(household_id=household.id, kind="event_plan", status="pending",
                        title=f"{event.title}: {nice_date(event.date)}"[:120], payload=details)
    session.add(proposal)
    session.commit()
    session.refresh(proposal)
    return proposal


def summary(details: dict[str, Any]) -> str:
    checklist = details.get("checklist", [])
    staff_items = [c for c in checklist if c.get("assignee") == "staff"]
    part = f"{len(checklist)} prep task{'s' if len(checklist) != 1 else ''}"
    if staff_items:
        part += f" ({len(staff_items)} for {staff_items[0].get('assignee_label', 'the staff')})"
    parts = [part]
    menu = details.get("menu", [])
    if menu:
        people = max(int(d.get("servings", 0)) for d in menu)
        parts.append(f"{len(menu)} dish{'es' if len(menu) != 1 else ''} for {people} "
                     f"{'person' if people == 1 else 'people'}")
    grocery = details.get("grocery", [])
    shop = (f"{len(grocery)} item{'s' if len(grocery) != 1 else ''} to buy, about "
            f"{format_money(details.get('grocery_total_minor', 0), details.get('currency', 'USD'))}"
            if grocery else "nothing to buy")
    return f"{', '.join(parts)}; {shop}."


def approve_plan(session: Session, household: Household, proposal: Proposal) -> Event:
    """Approval side effects (called inside the human approve endpoint; the caller commits)."""
    details = proposal.payload
    today = today_for(household)
    event = session.get(Event, int(details.get("event_id") or 0))
    if event is None or event.household_id != household.id:
        raise Conflict("This event was deleted, so its plan can't be approved. Reject the card.")
    if event.date < today:
        raise Conflict("This event has already passed.")
    people = _people(session, household, event)
    for dish in details.get("menu", []):
        recipe = session.get(Recipe, dish.get("recipe_id"))
        bad = allergen_rules.conflicts(all_allergens(recipe), people) if recipe else []
        if bad:
            raise Conflict(f"Allergies changed since this plan was made: '{dish.get('recipe_name')}' contains "
                           f"{_nouns(bad)}, and {_who(bad)}. Reject this card and ask HomeChef for a new plan.")
    for name in details.get("extras", []):
        bad = allergen_rules.conflicts(allergen_rules.scan_text(name), people)
        if bad:
            raise Conflict(f"Allergies changed since this plan was made: '{name}' contains {_nouns(bad)}, and "
                           f"{_who(bad)}. Reject this card and ask HomeChef for a new plan.")
    protected = tasks.protected_days(session, household)
    for item in details.get("checklist", []):
        if item.get("assignee") == "staff" and parse_date(item["due_date"]).weekday() in protected:
            raise Conflict(f"'{item['title']}' now falls on the helper's weekly day off. "
                           "Reject this card and ask HomeChef for a new plan.")

    # A newer plan replaces the older plan's open work; done tasks and hand-added tasks stay.
    for task in tasks_of(session, event):
        if task.source == "plan" and not task.done:
            session.delete(task)
    for item in _open_shopping(session, household, event.id):
        session.delete(item)
    session.flush()
    for item in details.get("checklist", []):
        session.add(EventTask(household_id=household.id, event_id=event.id, title=item["title"],
                              due_date=parse_date(item["due_date"]), time=item["time"],
                              assignee=item["assignee"], source="plan"))
    if details.get("grocery"):
        grocery_list = meals.active_list(session, household)
        if grocery_list is None:
            grocery_list = GroceryList(household_id=household.id, status="active")
            session.add(grocery_list)
            session.flush()
        for line in details["grocery"]:
            session.add(GroceryItem(grocery_list_id=grocery_list.id, name=line["name"], quantity=line["quantity"],
                                    unit=line["unit"], est_price_minor=line["est_price_minor"], source="event",
                                    event_id=event.id))
    event.plan = {"proposal_id": proposal.id, "approved_at": iso_utc(utc_now()), "menu": details.get("menu", []),
                  "extras": details.get("extras", []), "notes": details.get("notes")}
    event.updated_at = utc_now()
    session.add(event)
    return event


def pending_plan_ids(session: Session, household: Household) -> set[int]:
    """Events that have a plan card waiting for approval."""
    rows = session.exec(select(Proposal).where(Proposal.household_id == household.id, Proposal.kind == "event_plan",
                                               Proposal.status == "pending"))
    return {int(p.payload.get("event_id") or 0) for p in rows}


def overview(session: Session, household: Household, event: Event, today: date,
             waiting: set[int] | None = None) -> dict[str, Any]:
    """A compact view of an event for the AI tools and the morning brief."""
    rows = tasks_of(session, event)
    plan = "approved" if event.plan else "waiting for approval" if event.id in (waiting or set()) else "not planned"
    out: dict[str, Any] = {
        "id": event.id, "title": event.title, "date": event.date.isoformat(), "weekday": weekday_name(event.date),
        "time": event.time or None, "kind": event.kind, "guests": event.guests,
        "guest_allergies": [a.replace("_", " ") for a in event.guest_allergies],
        "days_until": (event.date - today).days, "plan": plan,
        "prep_done": sum(1 for t in rows if t.done), "prep_total": len(rows),
    }
    if event.plan:
        out["menu"] = [d.get("recipe_name") for d in event.plan.get("menu", [])]
    return out

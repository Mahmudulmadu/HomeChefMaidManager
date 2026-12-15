"""Meal plans: validation with the allergy check, grocery delta and approval side effects."""

from __future__ import annotations

import math
from collections import OrderedDict
from datetime import date
from typing import Any

from sqlmodel import Session, select

from ..dates import nice_date, parse_date
from ..errors import ServiceError
from ..models import (
    GroceryItem,
    GroceryList,
    Household,
    IngredientPrice,
    InventoryItem,
    MealPlan,
    MealPlanEntry,
    Proposal,
    Recipe,
)
from ..money import format_money, round_half_up
from . import inventory
from .common import members_of, normalise_unit
from .recipes import member_conflicts, uses_expiring

SLOTS = ("breakfast", "lunch", "dinner")
SLOT_ORDER = {s: n for n, s in enumerate(SLOTS)}
DEFAULT_SERVINGS = 3
UNKNOWN_PRICE_MINOR = 250
MAX_PLAN_DAYS = 7


def price_table(session: Session) -> dict[tuple[str, str], float]:
    return {(p.name, p.unit): p.price_per_unit_minor for p in session.exec(select(IngredientPrice))}


def round_quantity(quantity: float, unit: str) -> float:
    """pcs up to a whole number; g and ml up to the nearest 10."""
    if unit == "pcs":
        return float(math.ceil(quantity - 1e-9))
    return float(math.ceil(quantity / 10 - 1e-9) * 10)


def grocery_delta(session: Session, household: Household,
                  meals: list[tuple[Recipe, int]]) -> tuple[list[dict[str, Any]], int]:
    """What to buy for the meals, after subtracting the inventory. Returns (lines, total_minor)."""
    need: OrderedDict[tuple[str, str], float] = OrderedDict()
    for recipe, servings in meals:
        scale = servings / recipe.servings
        for ing in recipe.ingredients:
            if ing.get("staple"):
                continue
            qty, unit = normalise_unit(float(ing["quantity"]) * scale, ing["unit"])
            key = (ing["name"], unit)
            need[key] = need.get(key, 0.0) + qty
    stock: dict[tuple[str, str], float] = {}
    for item in session.exec(select(InventoryItem).where(InventoryItem.household_id == household.id)):
        stock[(item.name, item.unit)] = stock.get((item.name, item.unit), 0.0) + item.quantity
    prices = price_table(session)
    lines: list[dict[str, Any]] = []
    total = 0
    for (name, unit), qty in need.items():
        missing = qty - stock.get((name, unit), 0.0)
        if missing <= 1e-9:
            continue
        quantity = round_quantity(missing, unit)
        price = prices.get((name, unit))
        est = UNKNOWN_PRICE_MINOR if price is None else round_half_up(quantity * price)
        lines.append({"name": name, "quantity": quantity, "unit": unit, "est_price_minor": est})
        total += est
    return lines, total


def _plan_summary(details: dict[str, Any]) -> str:
    meals = details["meals"]
    counts: dict[str, int] = {}
    for m in meals:
        counts[m["slot"]] = counts.get(m["slot"], 0) + 1
    parts = [f"{n} {slot}{'s' if n != 1 else ''}" for slot, n in sorted(counts.items(), key=lambda x: SLOT_ORDER[x[0]])]
    start, end = parse_date(details["from_date"]), parse_date(details["to_date"])
    span = nice_date(start) if start == end else f"{nice_date(start)} to {nice_date(end)}"
    grocery = details["grocery"]
    shop = (f"{len(grocery)} grocery item{'s' if len(grocery) != 1 else ''}, about "
            f"{format_money(details['grocery_total_minor'], details['currency'])}") if grocery else "nothing to buy"
    return f"{', '.join(parts)} for {span}; {shop}."


def summary(details: dict[str, Any]) -> str:
    return _plan_summary(details)


def propose(session: Session, household: Household, today: date, args: dict[str, Any]) -> Proposal:
    """Validate a plan (ids, slots, dates, allergies) and create a pending meal_plan proposal."""
    try:
        start = parse_date(str(args.get("from_date")))
        end = parse_date(str(args.get("to_date")))
    except ValueError as exc:
        raise ServiceError("from_date and to_date must be YYYY-MM-DD") from exc
    if end < start:
        raise ServiceError("to_date must be on or after from_date")
    if (end - start).days + 1 > MAX_PLAN_DAYS:
        raise ServiceError(f"A plan can cover at most {MAX_PLAN_DAYS} days.")
    if start < today:
        raise ServiceError(f"from_date must be today ({today.isoformat()}) or later.")
    raw_meals = args.get("meals") or []
    if not raw_meals:
        raise ServiceError("meals must not be empty")
    members = members_of(session, household)
    expiring = inventory.expiring_names(session, household, today, 3)
    seen: set[tuple[date, str]] = set()
    entries: list[dict[str, Any]] = []
    chosen: list[tuple[Recipe, int]] = []
    notes: list[str] = []
    for meal in raw_meals:
        try:
            day = parse_date(str(meal.get("date")))
        except ValueError as exc:
            raise ServiceError(f"Bad meal date '{meal.get('date')}'. Use YYYY-MM-DD.") from exc
        if not start <= day <= end:
            raise ServiceError(f"Meal date {day.isoformat()} is outside {start.isoformat()} to {end.isoformat()}.")
        slot = meal.get("slot")
        if slot not in SLOTS:
            raise ServiceError(f"Bad slot '{slot}'. Use breakfast, lunch or dinner.")
        if (day, slot) in seen:
            raise ServiceError(f"Two meals for {slot} on {day.isoformat()}.")
        seen.add((day, slot))
        recipe = session.get(Recipe, int(meal.get("recipe_id") or 0))
        if recipe is None:
            raise ServiceError(f"Unknown recipe_id {meal.get('recipe_id')}. Use ids from search_recipes.")
        if slot not in recipe.slots:
            raise ServiceError(f"'{recipe.name}' is not a {slot} recipe (it suits: {', '.join(recipe.slots)}).")
        bad = member_conflicts(session, household, recipe)
        if bad:
            who = "; ".join(f"{name} is allergic to {allergen.replace('_', ' ')}" for name, allergen in bad)
            raise ServiceError(
                f"Allergy conflict: '{recipe.name}' (recipe {recipe.id}) contains "
                f"{', '.join(sorted({a for _, a in bad})).replace('_', ' ')}, and {who}. "
                "The plan was rejected. Choose another recipe.",
                422,
            )
        servings = meal.get("servings")
        servings = DEFAULT_SERVINGS if servings is None else int(servings)
        if not 1 <= servings <= 20:
            raise ServiceError("servings must be between 1 and 20")
        for m in members:
            for dislike in m.dislikes:
                if any(dislike.lower() in i["name"] for i in recipe.ingredients):
                    notes.append(f"{m.name} dislikes {dislike}: '{recipe.name}' contains it.")
        chosen.append((recipe, servings))
        entries.append({
            "date": day.isoformat(), "slot": slot, "recipe_id": recipe.id, "recipe_name": recipe.name,
            "servings": servings, "why": str(meal.get("why") or "").strip()[:300],
            "uses_expiring": uses_expiring(recipe, expiring),
        })
    entries.sort(key=lambda e: (e["date"], SLOT_ORDER[e["slot"]]))
    grocery, total = grocery_delta(session, household, chosen)
    allergic = [f"{m.name} ({', '.join(a.replace('_', ' ') for a in m.allergies)})" for m in members if m.allergies]
    check_notes = [
        f"Checked {len(entries)} meal{'s' if len(entries) != 1 else ''} against allergies: "
        + (", ".join(allergic) if allergic else "none recorded") + ". No conflicts."
    ]
    check_notes += sorted(set(notes))
    details = {
        "from_date": start.isoformat(), "to_date": end.isoformat(), "meals": entries,
        "grocery": grocery, "grocery_total_minor": total, "currency": household.currency,
        "allergy_check": {"ok": True, "notes": check_notes},
        "notes": (str(args["notes"]).strip()[:500] or None) if args.get("notes") else None,
    }
    days = (end - start).days + 1
    title = f"Meal plan: {days} day{'s' if days != 1 else ''} from {nice_date(start)}"
    proposal = Proposal(household_id=household.id, kind="meal_plan", status="pending", title=title,
                        payload=details)
    session.add(proposal)
    session.commit()
    session.refresh(proposal)
    return proposal


def approve(session: Session, household: Household, proposal: Proposal) -> MealPlan:
    """Side effects of approving a meal_plan proposal (contract 6.2)."""
    details = proposal.payload
    start, end = parse_date(details["from_date"]), parse_date(details["to_date"])
    for old in session.exec(select(MealPlan).where(MealPlan.household_id == household.id,
                                                   MealPlan.status == "approved")):
        if old.start_date <= end and old.end_date >= start:
            old.status = "superseded"
            session.add(old)
    plan = MealPlan(household_id=household.id, proposal_id=proposal.id, status="approved",
                    start_date=start, end_date=end)
    session.add(plan)
    session.flush()
    for e in details["meals"]:
        session.add(MealPlanEntry(meal_plan_id=plan.id, date=parse_date(e["date"]), slot=e["slot"],
                                  recipe_id=e["recipe_id"], servings=e["servings"], why=e.get("why", "")))
    carry: list[GroceryItem] = []
    for old_list in session.exec(select(GroceryList).where(GroceryList.household_id == household.id,
                                                           GroceryList.status == "active")):
        old_list.status = "done"
        session.add(old_list)
        for item in session.exec(select(GroceryItem).where(GroceryItem.grocery_list_id == old_list.id)):
            if not item.checked and item.source != "plan":
                carry.append(item)
    new_list = GroceryList(household_id=household.id, meal_plan_id=plan.id, status="active")
    session.add(new_list)
    session.flush()
    for line in details["grocery"]:
        session.add(GroceryItem(grocery_list_id=new_list.id, name=line["name"], quantity=line["quantity"],
                                unit=line["unit"], est_price_minor=line["est_price_minor"], source="plan"))
    for item in carry:
        session.add(GroceryItem(grocery_list_id=new_list.id, name=item.name, quantity=item.quantity,
                                unit=item.unit, est_price_minor=item.est_price_minor, source=item.source,
                                event_id=item.event_id))
    return plan


def _entries(session: Session, plan: MealPlan) -> list[MealPlanEntry]:
    rows = list(session.exec(select(MealPlanEntry).where(MealPlanEntry.meal_plan_id == plan.id)))
    return sorted(rows, key=lambda e: (e.date, SLOT_ORDER.get(e.slot, 9)))


def current_plan(session: Session, household: Household, today: date) -> MealPlan | None:
    """The approved plan covering today, else the next upcoming approved plan."""
    plans = list(session.exec(select(MealPlan).where(MealPlan.household_id == household.id,
                                                     MealPlan.status == "approved",
                                                     MealPlan.end_date >= today)))
    if not plans:
        return None
    covering = [p for p in plans if p.start_date <= today]
    if covering:
        return max(covering, key=lambda p: p.id or 0)
    return min(plans, key=lambda p: (p.start_date, p.id or 0))


def plan_to_dict(session: Session, household: Household, plan: MealPlan, today: date) -> dict[str, Any]:
    expiring = inventory.expiring_names(session, household, today, 3)
    meals = []
    for e in _entries(session, plan):
        recipe = session.get(Recipe, e.recipe_id)
        meals.append({
            "date": e.date.isoformat(), "slot": e.slot, "recipe_id": e.recipe_id,
            "recipe_name": recipe.name if recipe else "Unknown recipe", "servings": e.servings, "why": e.why,
            "uses_expiring": uses_expiring(recipe, expiring) if recipe else [],
        })
    return {"id": plan.id, "from_date": plan.start_date.isoformat(), "to_date": plan.end_date.isoformat(),
            "meals": meals}


def meals_on(session: Session, household: Household, day: date) -> list[tuple[MealPlanEntry, Recipe]]:
    """Entries of approved plans for a given date, by slot."""
    plan_ids = [p.id for p in session.exec(select(MealPlan).where(MealPlan.household_id == household.id,
                                                                  MealPlan.status == "approved",
                                                                  MealPlan.start_date <= day,
                                                                  MealPlan.end_date >= day))]
    if not plan_ids:
        return []
    rows = session.exec(select(MealPlanEntry).where(MealPlanEntry.meal_plan_id.in_(plan_ids),  # type: ignore[union-attr]
                                                    MealPlanEntry.date == day))
    out: dict[str, tuple[MealPlanEntry, Recipe]] = {}
    for entry in sorted(rows, key=lambda e: e.meal_plan_id):
        recipe = session.get(Recipe, entry.recipe_id)
        if recipe is not None:
            out[entry.slot] = (entry, recipe)  # the newest plan wins for a slot
    return [out[s] for s in sorted(out, key=lambda s: SLOT_ORDER.get(s, 9))]


# ---------- grocery list ----------

def active_list(session: Session, household: Household) -> GroceryList | None:
    return session.exec(select(GroceryList).where(GroceryList.household_id == household.id,
                                                  GroceryList.status == "active")
                        .order_by(GroceryList.id.desc())).first()  # type: ignore[union-attr]


def list_items(session: Session, grocery_list: GroceryList) -> list[GroceryItem]:
    return list(session.exec(select(GroceryItem).where(GroceryItem.grocery_list_id == grocery_list.id)
                             .order_by(GroceryItem.id)))


def item_to_dict(item: GroceryItem) -> dict[str, Any]:
    return {"id": item.id, "name": item.name, "quantity": item.quantity, "unit": item.unit,
            "est_price_minor": item.est_price_minor, "checked": item.checked, "source": item.source}


def list_to_dict(session: Session, household: Household, grocery_list: GroceryList) -> dict[str, Any]:
    items = list_items(session, grocery_list)
    return {"id": grocery_list.id, "items": [item_to_dict(i) for i in items],
            "total_minor": sum(i.est_price_minor for i in items), "currency": household.currency}


def add_grocery_items(session: Session, household: Household, items: list[dict[str, Any]],
                      source: str = "chat") -> GroceryList:
    from .common import canonical_name

    grocery_list = active_list(session, household)
    if grocery_list is None:
        grocery_list = GroceryList(household_id=household.id, status="active")
        session.add(grocery_list)
        session.flush()
    prices = price_table(session)
    existing = list_items(session, grocery_list)
    for raw in items:
        name = canonical_name(str(raw.get("name", "")))
        qty = raw.get("quantity")
        quantity, unit = normalise_unit(float(qty) if qty is not None else 1.0, raw.get("unit") or "pcs")
        match = next((i for i in existing if i.name == name and i.unit == unit and not i.checked), None)
        if match is not None:
            match.quantity += quantity
            item = match
        else:
            item = GroceryItem(grocery_list_id=grocery_list.id, name=name, quantity=quantity, unit=unit,
                               source=source)
            existing.append(item)
        price = prices.get((name, unit))
        item.est_price_minor = UNKNOWN_PRICE_MINOR if price is None else round_half_up(item.quantity * price)
        session.add(item)
    session.commit()
    session.refresh(grocery_list)
    return grocery_list


def set_checked(session: Session, household: Household, item_id: int, checked: bool) -> GroceryItem:
    from ..errors import NotFound

    item = session.get(GroceryItem, item_id)
    if item is None:
        raise NotFound("grocery_item_not_found")
    parent = session.get(GroceryList, item.grocery_list_id)
    if parent is None or parent.household_id != household.id:
        raise NotFound("grocery_item_not_found")
    item.checked = checked
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


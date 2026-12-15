"""Seed the demo household (idempotent). Dates are relative to today in the household time zone.

Run directly:  python -m homechef.seed [--reset]
"""

from __future__ import annotations

import secrets
import sys
from datetime import date, timedelta

from sqlmodel import Session, select

from . import dates, db, seed_data
from .config import get_settings
from .models import (
    Attendance,
    BudgetLimit,
    DayTask,
    Event,
    EventTask,
    Expense,
    Household,
    IngredientPrice,
    InventoryItem,
    Member,
    Memory,
    PayRun,
    Proposal,
    Recipe,
    Staff,
)
from .services import budget, meals
from .services import staff as staff_service


def _skip_sunday(day: date) -> date:
    return day - timedelta(days=1) if day.weekday() == 6 else day


def seed(session: Session, timezone: str | None = None) -> bool:
    """Create the demo data if there is no household yet. Returns True when it seeded."""
    if session.exec(select(Household)).first() is not None:
        return False
    tz = timezone or get_settings().demo_timezone
    if not dates.is_valid_timezone(tz):
        tz = "UTC"
    today = dates.today(tz)
    now = dates.utc_now()

    household = Household(timezone=tz, locale="en", **seed_data.HOUSEHOLD)
    session.add(household)
    session.flush()
    for m in seed_data.MEMBERS:
        session.add(Member(household_id=household.id, **m))
    rosa = Staff(household_id=household.id, currency=household.currency, sathi_token=secrets.token_urlsafe(24),
                 preferred_language="en", active=True, **seed_data.STAFF)
    session.add(rosa)

    for name, qty, unit, category, location, days in seed_data.INVENTORY:
        session.add(InventoryItem(household_id=household.id, name=name, quantity=float(qty), unit=unit,
                                  category=category, location=location,
                                  expiry_date=None if days is None else today + timedelta(days=days)))
    recipes: dict[str, Recipe] = {}
    for r in seed_data.RECIPES:
        recipe = Recipe(**r)
        session.add(recipe)
        recipes[recipe.name] = recipe
    for (name, unit), price in seed_data.PRICES.items():
        session.add(IngredientPrice(name=name, unit=unit, price_per_unit_minor=float(price)))
    for task in seed_data.DAY_TASKS:
        session.add(DayTask(household_id=household.id, **task))
    for item in seed_data.MEMORIES:
        session.add(Memory(household_id=household.id, source="manual", **item))
    for spec in seed_data.EVENTS:
        day = today + timedelta(days=spec["offset"])
        if spec["weekday_only"]:
            day -= timedelta(days=max(0, day.weekday() - 4))  # Saturday or Sunday -> the Friday before
        event = Event(household_id=household.id, title=spec["title"], date=day, time=spec["time"],
                      kind=spec["kind"], guests=spec["guests"], guest_allergies=list(spec["guest_allergies"]),
                      notes=spec["notes"])
        session.add(event)
        session.flush()
        for task in spec["tasks"]:
            session.add(EventTask(household_id=household.id, event_id=event.id, title=task["title"],
                                  due_date=day - timedelta(days=task["days_before"]), time=task["time"],
                                  assignee=task["assignee"], source="manual"))
    session.flush()

    # Attendance for the current month up to yesterday: Sundays off, one absence, one half day.
    month_start = today.replace(day=1)
    day = month_start
    while day < today:
        if day.weekday() == 6:
            session.add(Attendance(staff_id=rosa.id, date=day, status="day_off"))
        day += timedelta(days=1)
    for offset, status, note in ((3, "absent", "Sick"), (6, "half_day", "Left at noon")):
        target = _skip_sunday(today - timedelta(days=offset))
        if month_start <= target < today:
            session.add(Attendance(staff_id=rosa.id, date=target, status=status, note=note))
    session.flush()

    # Approved pay runs for the three previous months, each approved on the month's last day. Like every
    # approved pay run, each one is also a staff expense in the budget.
    month_ends = [today - timedelta(days=today.day)]
    for _ in range(budget.HISTORY_MONTHS - 1):
        month_ends.append(month_ends[-1].replace(day=1) - timedelta(days=1))
    for month_end in reversed(month_ends):
        period = dates.month_str(month_end)
        ago = (today - month_end).days
        details = staff_service.breakdown(session, rosa, period)
        pay_proposal = Proposal(household_id=household.id, kind="salary_settlement", status="approved",
                                title=f"Pay for {rosa.name}: {period}", payload=details,
                                created_at=now - timedelta(days=ago + 1), decided_at=now - timedelta(days=ago))
        session.add(pay_proposal)
        session.flush()
        run = PayRun(staff_id=rosa.id, period=period, status="approved", breakdown=details,
                     net_minor=details["net_minor"], currency=rosa.currency, proposal_id=pay_proposal.id,
                     approved_at=now - timedelta(days=ago))
        session.add(run)
        session.flush()
        budget.record_pay_run(session, household, run, month_end)
    session.flush()

    # Three months of household spending, this month up to today, and the monthly budget.
    for index, back in enumerate(range(budget.HISTORY_MONTHS, -1, -1)):
        first = today.replace(day=1)
        for _ in range(back):
            first = (first - timedelta(days=1)).replace(day=1)
        last_day = dates.days_in_month(first.year, first.month)
        for day, category, description, amounts in seed_data.EXPENSES:
            amount = amounts[index]
            when = first.replace(day=min(day, last_day))
            if amount is None or when > today:
                continue
            session.add(Expense(household_id=household.id, date=when, amount_minor=amount, category=category,
                                description=description, source="manual"))
    for category, limit in seed_data.BUDGET_LIMITS.items():
        session.add(BudgetLimit(household_id=household.id, category=category, monthly_limit_minor=limit))
    session.flush()

    # An approved meal plan for today and tomorrow, so the Day Sheet has meals from the first run.
    plan_meals = []
    for offset, entries in seed_data.SEED_PLAN.items():
        for slot, name, why in entries:
            plan_meals.append({"date": (today + timedelta(days=offset)).isoformat(), "slot": slot,
                               "recipe_id": recipes[name].id, "servings": 3, "why": why})
    session.commit()
    proposal = meals.propose(session, household, today, {
        "from_date": today.isoformat(), "to_date": (today + timedelta(days=1)).isoformat(),
        "meals": plan_meals, "notes": "Starter plan."})
    meals.approve(session, household, proposal)
    proposal.status, proposal.decided_at = "approved", dates.utc_now()
    session.add(proposal)
    session.commit()
    return True


def reset_and_seed() -> None:
    from . import cosmos_store

    cosmos_store.clear()  # no-op without Cosmos DB
    db.drop_tables()
    db.create_tables()
    with Session(db.get_engine()) as session:
        seed(session)


def main(argv: list[str]) -> None:
    db.create_tables()
    if "--reset" in argv:
        reset_and_seed()
        print("Database reset and seeded.")
        return
    with Session(db.get_engine()) as session:
        print("Seeded." if seed(session) else "Already seeded.")


if __name__ == "__main__":
    main(sys.argv[1:])

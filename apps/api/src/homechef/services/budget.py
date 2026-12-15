"""Household budget and expenses (feature 4).

Every total, limit check, projection and trend is computed here, in code; the AI only reads the results
and words them. Amounts are integer minor units of the household currency.

Projection ("on pace"): spent so far + the 3-month average for the days still to come. Weekly shops make a
straight-line projection jumpy, so the household's own pattern is used; with no history, a straight line
is used from day 14 on. Bills, pay, school fees and the like come in lumps, so they are never projected:
they only count when they are spent.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

from sqlmodel import Session, select

from ..dates import days_in_month, nice_date, utc_now
from ..errors import Conflict, NotFound, ServiceError
from ..models import BudgetLimit, Expense, Household, PayRun, Staff
from ..money import format_money, fraction_digits, round_half_up
from .tasks import clean_text

CATEGORIES: dict[str, str] = {
    "groceries": "Groceries",
    "bills": "Bills and utilities",
    "staff": "Staff pay",
    "school": "School and children",
    "transport": "Transport",
    "health": "Health",
    "home": "Home and rent",
    "eating_out": "Eating out",
    "other": "Other",
}
ALIASES = {
    "grocery": "groceries", "food": "groceries", "supermarket": "groceries", "utilities": "bills",
    "utility": "bills", "bill": "bills", "salary": "staff", "salaries": "staff", "pay": "staff",
    "wages": "staff", "helper": "staff", "children": "school", "kids": "school", "education": "school",
    "taxi": "transport", "travel": "transport", "fuel": "transport", "medical": "health", "medicine": "health",
    "rent": "home", "repairs": "home", "house": "home", "restaurant": "eating_out", "restaurants": "eating_out",
    "eating out": "eating_out", "takeaway": "eating_out", "dining": "eating_out",
}
# Words in a description that suggest a category (the offline model and the "guess" in the add form).
CATEGORY_WORDS: tuple[tuple[str, str], ...] = (
    ("eating_out", r"restaurant|takeaway|take-away|delivery|caf[eé]|dinner out|lunch out|eating out|pizza"),
    ("groceries", r"grocer|supermarket|market|vegetables|fruit|bread|milk|eggs|meat|fish"),
    ("bills", r"electric|water bill|gas bill|internet|wi-?fi|phone|mobile|utility|utilities|bill"),
    ("transport", r"transport|taxi|uber|careem|cab|fuel|petrol|diesel|bus|metro|train|parking|toll"),
    ("school", r"school|tuition|books|uniform|lesson|class|kids|children"),
    ("health", r"health|doctor|clinic|pharmacy|medicine|hospital|dentist"),
    ("home", r"rent|plumber|electrician|repair|cleaning supplies|furniture"),
    ("staff", r"salary|wage|helper|maid|nanny|driver pay|staff pay"),
)
PACE_CATEGORIES = {"groceries", "transport", "eating_out", "other"}
HISTORY_MONTHS = 3
UNUSUAL_RATIO = Fraction(13, 10)  # 30 % above the 3-month average
UNUSUAL_MIN_MAJOR = 20  # ... and at least 20 currency units more
NEAR_LIMIT = Fraction(8, 10)
LINEAR_PACE_MIN_DAYS = 14
MAX_AMOUNT_MAJOR = 100_000
MAX_DESCRIPTION = 80
MAX_EXPENSES_PER_MONTH = 500
MAX_DAYS_BACK = 400
MAX_INSIGHTS = 5
LEVEL_ORDER = {"bad": 0, "warn": 1, "info": 2}
# A short way to save, shown with a warning about that category.
SAVING_TIPS = {
    "groceries": "Cook from what is already in the kitchen first, and shop from the list.",
    "eating_out": "Swap one meal out a week for a family favourite cooked at home.",
    "transport": "Group errands into one trip, and share school runs where you can.",
    "bills": "Compare with last month's bill and look for appliances left running.",
    "home": "Get two quotes before repairs that are not urgent.",
    "other": "Look through Other for entries that belong in a category.",
}


# ---------- input ----------

def clean_category(value: Any) -> str:
    raw = " ".join(str(value or "").lower().replace("-", " ").split())
    key = raw.replace(" ", "_")
    if key in CATEGORIES:
        return key
    for k, label in CATEGORIES.items():
        if raw == label.lower():
            return k
    if raw in ALIASES:
        return ALIASES[raw]
    raise ServiceError(f"Unknown category '{value}'. Use one of: {', '.join(CATEGORIES)}.")


def guess_category(text: str) -> str:
    """The likely category of a description ("other" when nothing matches)."""
    low = text.lower()
    for key, words in CATEGORY_WORDS:
        if re.search(rf"\b(?:{words})", low):
            return key
    for word, key in ALIASES.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            return key
    return "other"


def amount_to_minor(value: Any, currency: str, field: str = "amount") -> int:
    """A positive amount in currency units (45, 45.5, "45.50") to minor units, rounded half up."""
    if isinstance(value, bool):
        raise ServiceError(f"{field} must be a number.")
    try:
        amount = Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError) as exc:
        raise ServiceError(f"{field} must be a number, for example 45.50.") from exc
    if not amount.is_finite() or amount <= 0:
        raise ServiceError(f"{field} must be more than 0.")
    if amount > MAX_AMOUNT_MAJOR:
        raise ServiceError(f"{field} is too large (at most {MAX_AMOUNT_MAJOR:,}).")
    digits = fraction_digits(currency)
    minor = int((amount * (10 ** digits)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if minor <= 0:
        raise ServiceError(f"{field} is too small.")
    return minor


def _clean_minor(value: Any, currency: str) -> int:
    try:
        minor = int(value)
    except (TypeError, ValueError) as exc:
        raise ServiceError("amount_minor must be a whole number.") from exc
    if isinstance(value, bool) or minor <= 0:
        raise ServiceError("amount_minor must be more than 0.")
    if minor > MAX_AMOUNT_MAJOR * 10 ** fraction_digits(currency):
        raise ServiceError("amount_minor is too large.")
    return minor


def _clean_day(value: Any, today: date) -> date:
    if value in (None, ""):
        return today
    try:
        day = value if isinstance(value, date) else date.fromisoformat(str(value))
    except ValueError as exc:
        raise ServiceError("date must be YYYY-MM-DD.") from exc
    if day > today:
        raise ServiceError(f"{nice_date(day)} is in the future. Record spending on or before today.")
    if (today - day).days > MAX_DAYS_BACK:
        raise ServiceError("That date is too far back (at most about a year).")
    return day


def month_of(value: str | None, today: date) -> tuple[int, int]:
    if not value:
        return today.year, today.month
    m = re.fullmatch(r"(\d{4})-(\d{2})", str(value).strip())
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise ServiceError("month must be YYYY-MM.", 422)
    year, month = int(m.group(1)), int(m.group(2))
    if (year, month) > (today.year, today.month):
        raise ServiceError("That month has not started yet.", 422)
    return year, month


def _shift(year: int, month: int, back: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) - back
    return index // 12, index % 12 + 1


def month_label(year: int, month: int) -> str:
    return date(year, month, 1).strftime("%B %Y")


# ---------- expenses ----------

def _bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, days_in_month(year, month))


def list_expenses(session: Session, household: Household, year: int, month: int,
                  category: str | None = None) -> list[Expense]:
    first, last = _bounds(year, month)
    stmt = select(Expense).where(Expense.household_id == household.id, Expense.date >= first, Expense.date <= last)
    if category:
        stmt = stmt.where(Expense.category == category)
    return list(session.exec(stmt.order_by(Expense.date.desc(), Expense.id.desc())))  # type: ignore[union-attr]


def to_dict(e: Expense) -> dict[str, Any]:
    return {"id": e.id, "date": e.date.isoformat(), "amount_minor": e.amount_minor, "category": e.category,
            "category_label": CATEGORIES.get(e.category, e.category), "description": e.description,
            "source": e.source, "locked": e.pay_run_id is not None}


def get_expense(session: Session, household: Household, expense_id: int) -> Expense:
    e = session.get(Expense, expense_id)
    if e is None or e.household_id != household.id:
        raise NotFound("expense_not_found")
    return e


def add_expense(session: Session, household: Household, today: date, args: dict[str, Any],
                source: str = "manual") -> Expense:
    """args: date (default today), amount (currency units) or amount_minor, category, description."""
    day = _clean_day(args.get("date"), today)
    if args.get("amount_minor") is not None:
        minor = _clean_minor(args["amount_minor"], household.currency)
    else:
        minor = amount_to_minor(args.get("amount"), household.currency)
    category = clean_category(args.get("category") or "other")
    description = clean_text(args.get("description"), "description", MAX_DESCRIPTION, required=False)
    if len(list_expenses(session, household, day.year, day.month)) >= MAX_EXPENSES_PER_MONTH:
        raise Conflict(f"{month_label(day.year, day.month)} already has {MAX_EXPENSES_PER_MONTH} expenses.")
    e = Expense(household_id=household.id, date=day, amount_minor=minor, category=category,
                description=description or CATEGORIES[category], source=source)
    session.add(e)
    session.commit()
    session.refresh(e)
    return e


def _locked(e: Expense) -> None:
    if e.pay_run_id is not None:
        raise Conflict("This entry comes from an approved pay run. It cannot be changed here.")


def update_expense(session: Session, household: Household, today: date, expense_id: int,
                   changes: dict[str, Any]) -> Expense:
    e = get_expense(session, household, expense_id)
    _locked(e)
    if "date" in changes:
        e.date = _clean_day(changes["date"], today)
    if changes.get("amount_minor") is not None:
        e.amount_minor = _clean_minor(changes["amount_minor"], household.currency)
    elif changes.get("amount") is not None:
        e.amount_minor = amount_to_minor(changes["amount"], household.currency)
    if "category" in changes:
        e.category = clean_category(changes["category"])
    if "description" in changes:
        e.description = clean_text(changes["description"], "description", MAX_DESCRIPTION, required=False) \
            or CATEGORIES[e.category]
    e.updated_at = utc_now()
    session.add(e)
    session.commit()
    session.refresh(e)
    return e


def delete_expense(session: Session, household: Household, expense_id: int) -> None:
    e = get_expense(session, household, expense_id)
    _locked(e)
    session.delete(e)
    session.commit()


def record_pay_run(session: Session, household: Household, run: PayRun, day: date) -> Expense | None:
    """An approved pay run becomes a staff expense on the day it is approved (once; no commit)."""
    if run.id is None or run.net_minor <= 0:
        return None
    existing = session.exec(select(Expense).where(Expense.pay_run_id == run.id)).first()
    if existing is not None:
        return existing
    worker = session.get(Staff, run.staff_id)
    year, month = (int(x) for x in run.period.split("-"))
    e = Expense(household_id=household.id, date=day, amount_minor=run.net_minor, category="staff",
                description=f"{worker.name if worker else 'Staff'}'s pay for {month_label(year, month)}",
                source="pay_run", pay_run_id=run.id)
    session.add(e)
    return e


# ---------- limits ----------

def limits(session: Session, household: Household) -> dict[str, int]:
    rows = session.exec(select(BudgetLimit).where(BudgetLimit.household_id == household.id))
    return {r.category: r.monthly_limit_minor for r in rows}


def set_limit(session: Session, household: Household, category: str, limit_minor: int | None) -> int | None:
    """Set a category's monthly limit; None or 0 removes it."""
    category = clean_category(category)
    row = session.exec(select(BudgetLimit).where(BudgetLimit.household_id == household.id,
                                                 BudgetLimit.category == category)).first()
    if not limit_minor:
        if row is not None:
            session.delete(row)
            session.commit()
        return None
    if limit_minor < 0 or limit_minor > MAX_AMOUNT_MAJOR * 10 * 10 ** fraction_digits(household.currency):
        raise ServiceError("The budget must be between 0 and 1,000,000.")
    if row is None:
        row = BudgetLimit(household_id=household.id, category=category, monthly_limit_minor=limit_minor)
    else:
        row.monthly_limit_minor, row.updated_at = limit_minor, utc_now()
    session.add(row)
    session.commit()
    return limit_minor


# ---------- the month in numbers ----------

def month_totals(session: Session, household: Household, year: int, month: int) -> dict[str, int]:
    totals: dict[str, int] = {}
    for e in list_expenses(session, household, year, month):
        totals[e.category] = totals.get(e.category, 0) + e.amount_minor
    return totals


def _pct(part: int, whole: int) -> int:
    return round_half_up(Fraction(part * 100, whole)) if whole else 0


def summary(session: Session, household: Household, today: date, year: int, month: int) -> dict[str, Any]:
    cur = household.currency
    money = lambda v: format_money(v, cur)  # noqa: E731
    current = (year, month) == (today.year, today.month)
    days = days_in_month(year, month)
    elapsed = today.day if current else days
    remaining = days - elapsed
    totals = month_totals(session, household, year, month)
    history = [month_totals(session, household, *_shift(year, month, back)) for back in range(1, HISTORY_MONTHS + 1)]
    caps = limits(session, household)
    min_diff = UNUSUAL_MIN_MAJOR * 10 ** fraction_digits(cur)

    rows: list[dict[str, Any]] = []
    insights: list[dict[str, Any]] = []
    projected_total = 0
    for key, label in CATEGORIES.items():
        spent, limit = totals.get(key, 0), caps.get(key)
        cap = limit or 0
        past = [h[key] for h in history if h.get(key)]
        average = round_half_up(Fraction(sum(past), len(past))) if len(past) >= 2 else None
        avg = average or 0
        if not (spent or limit or past):
            continue
        projected = None
        if current and key in PACE_CATEGORIES and remaining > 0:
            if average is not None:
                projected = spent + round_half_up(Fraction(average * remaining, days))
            elif elapsed >= LINEAR_PACE_MIN_DAYS and spent:
                projected = round_half_up(Fraction(spent * days, elapsed))
        expected = projected if projected is not None else (max(spent, average or 0) if current else spent)
        projected_total += expected
        status = "no_limit"
        if limit:
            # "near" only matters while the month is still running.
            status = ("over" if spent > limit else "near" if current and spent >= limit * NEAR_LIMIT
                      else "pace" if projected is not None and projected > limit else "ok")
        compare = projected if projected is not None else spent
        unusual = (average is not None and compare > average * UNUSUAL_RATIO and compare - average >= min_diff)
        rows.append({"category": key, "label": label, "spent_minor": spent, "limit_minor": limit,
                     "used_pct": _pct(spent, limit) if limit else None, "projected_minor": projected,
                     "previous_minor": history[0].get(key, 0), "average_minor": average, "status": status,
                     "unusual": unusual})
        # One insight per category, the most useful first.
        if status == "over":
            insights.append({"level": "bad", "category": key,
                             "text": f"{label} is over budget: {money(spent)} of {money(limit)}."})
        elif status == "pace":
            insights.append({"level": "warn", "category": key,
                             "text": f"{label} is on pace for about {money(projected)} this month, above the "
                                     f"{money(limit)} budget."})
        elif unusual:
            what = f"on pace for {money(compare)}" if projected is not None else money(compare)
            insights.append({"level": "warn", "category": key,
                             "text": f"{label} is up {_pct(compare - avg, avg)}% on the 3-month average ({what} "
                                     f"against {money(avg)})."})
        elif status == "near":
            left = f", with {remaining} day{'s' if remaining != 1 else ''} to go" if current and remaining else ""
            insights.append({"level": "info", "category": key,
                             "text": f"{label} has used {_pct(spent, cap)}% of its {money(cap)} budget{left}."})

    total_spent = sum(totals.values())
    total_limit = sum(caps.values())
    total_status = "no_limit"
    if total_limit:
        total_status = ("over" if total_spent > total_limit
                        else "near" if current and total_spent >= total_limit * NEAR_LIMIT
                        else "pace" if current and projected_total > total_limit else "ok")
    if total_limit and total_spent > total_limit:
        insights.insert(0, {"level": "bad", "category": None,
                            "text": f"Total spending is over the monthly budget: {money(total_spent)} of "
                                    f"{money(total_limit)}."})
    elif current and total_limit and projected_total > total_limit:
        insights.append({"level": "warn", "category": None,
                         "text": f"This month is on pace for about {money(projected_total)}, above the total "
                                 f"budget of {money(total_limit)}."})
    elif not current and total_limit:
        insights.append({"level": "info", "category": None,
                         "text": f"{month_label(year, month)} finished {money(total_limit - total_spent)} under "
                                 f"the total budget ({money(total_spent)} of {money(total_limit)})."})
    for i in insights:
        i["tip"] = SAVING_TIPS.get(i["category"] or "") if i["level"] != "info" else None
    insights.sort(key=lambda i: LEVEL_ORDER[i["level"]])
    previous_total = sum(history[0].values())
    trend = [{"month": "{:04d}-{:02d}".format(*_shift(year, month, back)),
              "total_spent_minor": sum(history[back - 1].values())} for back in range(HISTORY_MONTHS, 0, -1)]
    trend.append({"month": f"{year:04d}-{month:02d}", "total_spent_minor": total_spent})
    return {
        "month": f"{year:04d}-{month:02d}", "label": month_label(year, month), "currency": cur,
        "current": current, "days_in_month": days, "days_elapsed": elapsed,
        "total_spent_minor": total_spent, "total_limit_minor": total_limit or None, "total_status": total_status,
        "projected_total_minor": projected_total if current else None,
        "previous_total_minor": previous_total, "trend": trend, "categories": rows,
        "insights": insights[:MAX_INSIGHTS],
        "expense_count": len(list_expenses(session, household, year, month)),
    }


def alerts(session: Session, household: Household, today: date, limit: int = 2) -> list[str]:
    """The most important warnings of this month, for the morning brief."""
    s = summary(session, household, today, today.year, today.month)
    return [i["text"] for i in s["insights"] if i["level"] in ("bad", "warn")][:limit]


def overview(session: Session, household: Household, today: date, year: int, month: int) -> dict[str, Any]:
    """A compact summary with formatted money, for the AI (it never does the sums)."""
    s = summary(session, household, today, year, month)
    cur = household.currency

    def m(v: int | None) -> str | None:
        return None if v is None else format_money(v, cur)

    return {
        "month": s["month"], "label": s["label"], "current_month": s["current"],
        "days": f"day {s['days_elapsed']} of {s['days_in_month']}" if s["current"] else "full month",
        "total_spent": m(s["total_spent_minor"]), "total_budget": m(s["total_limit_minor"]),
        "projected_total": m(s["projected_total_minor"]), "previous_month_total": m(s["previous_total_minor"]),
        "categories": [{"category": r["category"], "label": r["label"], "spent": m(r["spent_minor"]),
                        "budget": m(r["limit_minor"]), "used_pct": r["used_pct"],
                        "projected": m(r["projected_minor"]), "three_month_average": m(r["average_minor"]),
                        "status": r["status"]} for r in s["categories"]],
        "insights": [i["text"] + (f" Saving idea: {i['tip']}" if i["tip"] else "") for i in s["insights"]],
        "expense_count": s["expense_count"],
    }


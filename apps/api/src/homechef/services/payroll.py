"""Deterministic staff pay (contract section 5). Code only, never the model."""

from __future__ import annotations

from datetime import date
from fractions import Fraction
from typing import Any

from ..dates import days_in_month, month_days
from ..money import format_money, round_half_up

STATUSES = ("present", "absent", "paid_leave", "unpaid_leave", "half_day", "day_off")

RULE = (
    "Unrecorded days count as present. Present, paid leave and day off are paid. "
    "Unpaid days = absent + unpaid leave + 0.5 x half days. "
    "Deduction = monthly salary x unpaid days / days in the month, rounded half up to the minor unit. "
    "Net = salary - deduction + adjustments (never below zero)."
)


def deduction_minor(salary_minor: int, unpaid_days: Fraction, days: int) -> int:
    return round_half_up(Fraction(salary_minor) * unpaid_days / days)


def compute(*, staff_id: int, staff_name: str, salary_minor: int, currency: str, year: int, month: int,
            records: dict[date, str], adjustments_minor: int | None = None,
            adjustment_note: str | None = None) -> dict[str, Any]:
    """Return a PayBreakdown dict for the period YYYY-MM."""
    days = days_in_month(year, month)
    counts = {s: 0 for s in STATUSES}
    for day in month_days(year, month):
        status = records.get(day, "present")
        counts[status if status in counts else "present"] += 1
    unpaid = Fraction(counts["absent"] + counts["unpaid_leave"]) + Fraction(counts["half_day"], 2)
    deduction = deduction_minor(salary_minor, unpaid, days)
    adjustments = int(adjustments_minor or 0)
    net = max(0, salary_minor - deduction + adjustments)
    unpaid_text = f"{float(unpaid):g}"
    parts = []
    if counts["absent"]:
        parts.append(f"{counts['absent']} absent")
    if counts["unpaid_leave"]:
        parts.append(f"{counts['unpaid_leave']} unpaid leave")
    if counts["half_day"]:
        parts.append(f"{counts['half_day']} half day{'s' if counts['half_day'] != 1 else ''}")
    lines = [{"label": "Monthly salary", "amount_minor": salary_minor}]
    detail = f" ({', '.join(parts)})" if parts else ""
    lines.append({
        "label": f"Deduction: {unpaid_text} unpaid day{'s' if unpaid != 1 else ''} of {days}{detail}",
        "amount_minor": -deduction,
    })
    if adjustments:
        note = (adjustment_note or "").strip()
        lines.append({"label": f"Adjustment{': ' + note if note else ''}", "amount_minor": adjustments})
    lines.append({"label": "Net pay", "amount_minor": net})
    return {
        "staff_id": staff_id,
        "staff_name": staff_name,
        "period": f"{year:04d}-{month:02d}",
        "days_in_month": days,
        "monthly_salary_minor": salary_minor,
        "unpaid_days": float(unpaid),
        "deduction_minor": deduction,
        "adjustments_minor": adjustments,
        "adjustment_note": (adjustment_note or None) if adjustments or adjustment_note else None,
        "net_minor": net,
        "currency": currency,
        "lines": lines,
        "attendance_counts": counts,
        "rule": RULE,
    }


def summary(details: dict[str, Any]) -> str:
    return (f"{details['staff_name']}, {details['period']}: net "
            f"{format_money(details['net_minor'], details['currency'])} "
            f"({float(details['unpaid_days']):g} unpaid day{'s' if details['unpaid_days'] != 1 else ''}, "
            f"deduction {format_money(details['deduction_minor'], details['currency'])}).")

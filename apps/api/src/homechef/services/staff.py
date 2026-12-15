"""Staff, attendance and pay runs."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlmodel import Session, select

from ..dates import days_in_month, month_days, month_str, parse_month, utc_now
from ..errors import Conflict, ServiceError
from ..models import Attendance, Household, PayRun, Proposal, Staff
from . import payroll

STATUSES = payroll.STATUSES


def sathi_path(staff: Staff) -> str:
    return f"/sathi/?t={staff.sathi_token}"


def record_on(session: Session, staff: Staff, day: date) -> Attendance | None:
    return session.exec(select(Attendance).where(Attendance.staff_id == staff.id, Attendance.date == day)).first()


def today_status(session: Session, staff: Staff, today: date) -> str | None:
    rec = record_on(session, staff, today)
    return rec.status if rec else None


def to_dict(session: Session, staff: Staff, today: date) -> dict[str, Any]:
    return {
        "id": staff.id, "name": staff.name, "role": staff.role,
        "monthly_salary_minor": staff.monthly_salary_minor, "currency": staff.currency,
        "weekly_day_off": staff.weekly_day_off, "sathi_path": sathi_path(staff),
        "today_status": today_status(session, staff, today),
    }


def records_between(session: Session, staff: Staff, start: date, end: date) -> dict[date, Attendance]:
    rows = session.exec(select(Attendance).where(Attendance.staff_id == staff.id, Attendance.date >= start,
                                                 Attendance.date <= end))
    return {r.date: r for r in rows}


def month_grid(session: Session, staff: Staff, month: str) -> dict[str, Any]:
    try:
        year, mon = parse_month(month)
    except ValueError as exc:
        raise ServiceError("month must be YYYY-MM", 422) from exc
    days = month_days(year, mon)
    recs = records_between(session, staff, days[0], days[-1])
    return {
        "staff_id": staff.id,
        "month": f"{year:04d}-{mon:02d}",
        "days": [{"date": d.isoformat(), "status": recs[d].status if d in recs else None,
                  "note": recs[d].note if d in recs else None} for d in days],
    }


def set_attendance(session: Session, staff: Staff, day: date, status: str | None,
                   note: str | None) -> dict[str, Any]:
    """Upsert a record; a null status deletes it."""
    if status is not None and status not in STATUSES:
        raise ServiceError(f"status must be one of: {', '.join(STATUSES)}", 422)
    rec = record_on(session, staff, day)
    clean_note = (note or "").strip()[:300] or None
    if status is None:
        if rec is not None:
            session.delete(rec)
        session.commit()
        return {"date": day.isoformat(), "status": None, "note": None}
    if rec is None:
        rec = Attendance(staff_id=staff.id, date=day, status=status, note=clean_note)
    else:
        rec.status, rec.note = status, clean_note
    session.add(rec)
    session.commit()
    return {"date": day.isoformat(), "status": status, "note": clean_note}


def month_counts_to(session: Session, staff: Staff, day: date) -> dict[str, int]:
    """Counts from the 1st of the month up to and including `day`; unrecorded days count as present."""
    recs = records_between(session, staff, day.replace(day=1), day)
    counts = {s: 0 for s in STATUSES}
    for n in range(1, day.day + 1):
        d = day.replace(day=n)
        counts[recs[d].status if d in recs else "present"] += 1
    return counts


def breakdown(session: Session, staff: Staff, month: str, adjustments_minor: int | None = None,
              adjustment_note: str | None = None) -> dict[str, Any]:
    try:
        year, mon = parse_month(month)
    except ValueError as exc:
        raise ServiceError("month must be YYYY-MM", 422) from exc
    start = date(year, mon, 1)
    end = date(year, mon, days_in_month(year, mon))
    recs = {d: r.status for d, r in records_between(session, staff, start, end).items()}
    return payroll.compute(staff_id=staff.id, staff_name=staff.name, salary_minor=staff.monthly_salary_minor,
                           currency=staff.currency, year=year, month=mon, records=recs,
                           adjustments_minor=adjustments_minor, adjustment_note=adjustment_note)


def propose_pay(session: Session, household: Household, staff: Staff, month: str, today: date,
                adjustments_minor: int | None = None, adjustment_note: str | None = None) -> Proposal:
    """Compute section 5 and create a salary_settlement proposal plus an awaiting_approval pay_run."""
    try:
        year, mon = parse_month(month)
    except ValueError as exc:
        raise ServiceError("month must be YYYY-MM", 422) from exc
    period = f"{year:04d}-{mon:02d}"
    if period > month_str(today):
        raise ServiceError(f"{period} is in the future; pay can be prepared up to {month_str(today)}.", 422)
    approved = session.exec(select(PayRun).where(PayRun.staff_id == staff.id, PayRun.period == period,
                                                 PayRun.status == "approved")).first()
    if approved is not None:
        raise Conflict(f"Pay for {staff.name} for {period} is already approved.")
    # A newer request replaces an older pending one for the same staff and period.
    for old in session.exec(select(PayRun).where(PayRun.staff_id == staff.id, PayRun.period == period,
                                                 PayRun.status == "awaiting_approval")):
        old.status = "rejected"
        session.add(old)
        if old.proposal_id:
            prop = session.get(Proposal, old.proposal_id)
            if prop is not None and prop.status == "pending":
                prop.status, prop.decided_at = "rejected", utc_now()
                session.add(prop)
    details = breakdown(session, staff, period, adjustments_minor, adjustment_note)
    proposal = Proposal(household_id=household.id, kind="salary_settlement", status="pending",
                        title=f"Pay for {staff.name}: {period}", payload=details)
    session.add(proposal)
    session.flush()
    session.add(PayRun(staff_id=staff.id, period=period, status="awaiting_approval", breakdown=details,
                       net_minor=details["net_minor"], currency=staff.currency, proposal_id=proposal.id))
    session.commit()
    session.refresh(proposal)
    return proposal


def pay_runs(session: Session, staff: Staff) -> list[dict[str, Any]]:
    from ..dates import iso_utc

    rows = session.exec(select(PayRun).where(PayRun.staff_id == staff.id))
    ordered = sorted(rows, key=lambda r: (r.period, r.id or 0), reverse=True)
    return [{"id": r.id, "period": r.period, "status": r.status, "net_minor": r.net_minor,
             "currency": r.currency, "approved_at": iso_utc(r.approved_at)} for r in ordered]

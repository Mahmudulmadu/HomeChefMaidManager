"""Staff, attendance and pay."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from ..dates import month_str, parse_date
from ..errors import ServiceError
from ..schemas import (
    ApprovalCard,
    AttendanceDay,
    AttendanceMonth,
    AttendanceUpdate,
    PayBreakdown,
    PayRunCreate,
    PayRunSummary,
)
from ..schemas import Staff as StaffOut
from ..security import require_passcode
from ..services import proposals, staff
from ..services.common import get_household, staff_by_id, staff_of, today_for
from .deps import SessionDep

router = APIRouter(dependencies=[Depends(require_passcode)])


@router.get("/staff", response_model=list[StaffOut])
def list_staff(session: SessionDep) -> list[dict[str, Any]]:
    household = get_household(session)
    today = today_for(household)
    return [staff.to_dict(session, s, today) for s in staff_of(session, household)]


@router.get("/staff/{staff_id}/attendance", response_model=AttendanceMonth)
def attendance_month(staff_id: int, session: SessionDep, month: str | None = None) -> dict[str, Any]:
    household = get_household(session)
    member = staff_by_id(session, household, staff_id)
    return staff.month_grid(session, member, month or month_str(today_for(household)))


@router.put("/staff/{staff_id}/attendance/{day}", response_model=AttendanceDay)
def put_attendance(staff_id: int, day: str, body: AttendanceUpdate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    member = staff_by_id(session, household, staff_id)
    try:
        when = parse_date(day)
    except ValueError as exc:
        raise ServiceError("date must be YYYY-MM-DD", 422) from exc
    return staff.set_attendance(session, member, when, body.status, body.note)


@router.get("/staff/{staff_id}/pay-preview", response_model=PayBreakdown)
def pay_preview(staff_id: int, session: SessionDep, month: str | None = None) -> dict[str, Any]:
    household = get_household(session)
    member = staff_by_id(session, household, staff_id)
    return staff.breakdown(session, member, month or month_str(today_for(household)))


@router.post("/staff/{staff_id}/pay-runs", response_model=ApprovalCard)
def create_pay_run(staff_id: int, body: PayRunCreate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    member = staff_by_id(session, household, staff_id)
    proposal = staff.propose_pay(session, household, member, body.month, today_for(household),
                                 body.adjustments_minor, body.adjustment_note)
    return proposals.card(proposal)


@router.get("/staff/{staff_id}/pay-runs", response_model=list[PayRunSummary])
def list_pay_runs(staff_id: int, session: SessionDep) -> list[dict[str, Any]]:
    member = staff_by_id(session, get_household(session), staff_id)
    return staff.pay_runs(session, member)

"""Approval cards. Only the human approve/reject endpoints change a proposal's state."""

from __future__ import annotations

from typing import Any

from sqlmodel import Session, select

from ..dates import iso_utc, utc_now
from ..errors import Conflict, NotFound
from ..models import Household, PayRun, Proposal
from . import budget, events, meals, memory, payroll
from .common import today_for


def card(proposal: Proposal) -> dict[str, Any]:
    details = proposal.payload
    if proposal.kind == "meal_plan":
        summary = meals.summary(details)
    elif proposal.kind == "memory":
        summary = memory.summary(details)
    elif proposal.kind == "event_plan":
        summary = events.summary(details)
    else:
        summary = payroll.summary(details)
    return {
        "id": proposal.id, "kind": proposal.kind, "status": proposal.status, "title": proposal.title,
        "summary": summary, "details": details, "created_at": iso_utc(proposal.created_at),
        "decided_at": iso_utc(proposal.decided_at),
    }


def get(session: Session, household: Household, proposal_id: int) -> Proposal:
    proposal = session.get(Proposal, proposal_id)
    if proposal is None or proposal.household_id != household.id:
        raise NotFound("proposal_not_found")
    return proposal


def list_cards(session: Session, household: Household, status: str | None) -> list[dict[str, Any]]:
    stmt = select(Proposal).where(Proposal.household_id == household.id)
    if status:
        stmt = stmt.where(Proposal.status == status)
    rows = session.exec(stmt.order_by(Proposal.id.desc()))  # type: ignore[union-attr]
    return [card(p) for p in rows]


def pending(session: Session, household: Household) -> list[Proposal]:
    return list(session.exec(select(Proposal).where(Proposal.household_id == household.id,
                                                    Proposal.status == "pending").order_by(Proposal.id)))


def _pay_run(session: Session, proposal: Proposal) -> PayRun | None:
    return session.exec(select(PayRun).where(PayRun.proposal_id == proposal.id)).first()


def approve(session: Session, household: Household, proposal_id: int) -> dict[str, Any]:
    """Called only by POST /api/approvals/{id}/approve (a human action)."""
    proposal = get(session, household, proposal_id)
    if proposal.status != "pending":
        raise Conflict("proposal_not_pending")
    now = utc_now()
    if proposal.kind == "meal_plan":
        meals.approve(session, household, proposal)
    elif proposal.kind == "salary_settlement":
        run = _pay_run(session, proposal)
        if run is None:
            raise Conflict("pay_run_missing")
        approved = session.exec(select(PayRun).where(PayRun.staff_id == run.staff_id, PayRun.period == run.period,
                                                     PayRun.status == "approved")).first()
        if approved is not None:
            raise Conflict(f"Pay for {run.period} is already approved.")
        run.status, run.approved_at = "approved", now
        session.add(run)
        budget.record_pay_run(session, household, run, today_for(household))  # the pay becomes a staff expense
    elif proposal.kind == "memory":
        memory.activate(session, household, proposal)
    elif proposal.kind == "event_plan":
        events.approve_plan(session, household, proposal)
    proposal.status, proposal.decided_at = "approved", now
    session.add(proposal)
    session.commit()
    session.refresh(proposal)
    return card(proposal)


def reject(session: Session, household: Household, proposal_id: int) -> dict[str, Any]:
    proposal = get(session, household, proposal_id)
    if proposal.status != "pending":
        raise Conflict("proposal_not_pending")
    if proposal.kind == "salary_settlement":
        run = _pay_run(session, proposal)
        if run is not None:
            run.status = "rejected"
            session.add(run)
    proposal.status, proposal.decided_at = "rejected", utc_now()
    session.add(proposal)
    session.commit()
    session.refresh(proposal)
    return card(proposal)

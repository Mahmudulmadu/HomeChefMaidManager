"""Sathi, the worker assistant. Authenticated by the worker's link token, never by the employer passcode."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from .. import allowance
from ..llm.spend import track_cost
from ..models import Household
from ..schemas import AskRequest, AskResponse, DaySheet
from ..security import ai_rate_limit, limiter
from ..services import day, sathi
from ..services.common import today_for
from .deps import SessionDep

router = APIRouter()


@router.get("/sathi/{token}/day-sheet", response_model=DaySheet)
def day_sheet(token: str, session: SessionDep) -> dict[str, Any]:
    worker = sathi.staff_for_token(session, token)
    household = session.get(Household, worker.household_id)
    return day.day_sheet(session, household, worker, today_for(household))


@router.post("/sathi/{token}/ask", response_model=AskResponse)
def ask(token: str, body: AskRequest, request: Request, session: SessionDep) -> dict[str, Any]:
    worker = sathi.staff_for_token(session, token)
    ai_rate_limit(request)
    limiter.hit_daily(f"sathi:{worker.id}")
    question = body.message.strip()
    if not question:
        from ..errors import ServiceError

        raise ServiceError("message must not be empty", 422)
    visitor = allowance.begin(request)
    with track_cost() as cost:
        result = sathi.ask(session, worker, body.conversation_id, question)
    allowance.finish(visitor, cost[0])
    return result

"""Morning brief."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request

from .. import allowance
from ..llm.spend import track_cost
from ..schemas import Brief as BriefOut
from ..security import ai_rate_limit, require_passcode
from ..services import brief
from ..services.common import get_household, today_for
from .deps import SessionDep

router = APIRouter(dependencies=[Depends(require_passcode)])


@router.get("/brief/today", response_model=BriefOut | None)
def get_brief(session: SessionDep) -> dict[str, Any] | None:
    household = get_household(session)
    found = brief.get_today(session, household, today_for(household))
    return brief.to_dict(found) if found else None


@router.post("/brief/today/generate", response_model=BriefOut, dependencies=[Depends(ai_rate_limit)])
def generate_brief(request: Request, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    visitor = allowance.begin(request)
    with track_cost() as cost:
        result = brief.to_dict(brief.generate(session, household, today_for(household)))
    allowance.finish(visitor, cost[0])
    return result

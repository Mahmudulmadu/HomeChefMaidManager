"""Health, household and recipes."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends

from .. import __version__, cosmos_store
from ..config import get_settings
from ..dates import is_valid_timezone
from ..errors import ServiceError
from ..llm import client as llm_client
from ..models import Household
from ..schemas import Health, HouseholdUpdate
from ..schemas import Household as HouseholdOut
from ..schemas import Recipe as RecipeOut
from ..security import require_passcode
from ..services import recipes, staff
from ..services.common import get_household, members_of, staff_of, today_for
from .deps import SessionDep

public = APIRouter()
router = APIRouter(dependencies=[Depends(require_passcode)])


@public.get("/health", response_model=Health)
def health() -> dict[str, Any]:
    settings = get_settings()
    spend = llm_client.get_meter().snapshot()
    return {"status": "ok", "llm_mode": settings.llm_mode,
            "store": "cosmos" if cosmos_store.enabled() else "sqlite",
            "ai_spent_usd": round(spend["spent_usd"], 4), "ai_budget_usd": spend["budget_usd"],
            "version": __version__}


def household_dict(session: SessionDep, household: Household) -> dict[str, Any]:
    today = today_for(household)
    return {
        "id": household.id, "name": household.name, "currency": household.currency,
        "timezone": household.timezone, "city": household.city, "house_notes": household.house_notes,
        "emergency_number": household.emergency_number, "today": today.isoformat(),
        "members": [{"id": m.id, "name": m.name, "role": m.role, "allergies": m.allergies,
                     "dislikes": m.dislikes, "diet": m.diet} for m in members_of(session, household)],
        "staff": [staff.to_dict(session, s, today) for s in staff_of(session, household)],
    }


@router.get("/household", response_model=HouseholdOut)
def get_household_route(session: SessionDep) -> dict[str, Any]:
    return household_dict(session, get_household(session))


@router.put("/household", response_model=HouseholdOut)
def update_household(body: HouseholdUpdate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    data = body.model_dump(exclude_unset=True)
    if data.get("currency") is not None:
        currency = data["currency"].strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise ServiceError("currency must be an ISO 4217 code such as USD", 422)
        household.currency = currency
        # v0.1 converts 1:1: the salary amount stays and is read in the new currency.
        for s in staff_of(session, household, active_only=False):
            s.currency = currency
            session.add(s)
    if data.get("timezone") is not None:
        if not is_valid_timezone(data["timezone"].strip()):
            raise ServiceError("timezone must be an IANA name such as Asia/Dubai", 422)
        household.timezone = data["timezone"].strip()
    for key in ("city", "house_notes", "emergency_number"):
        if data.get(key) is not None:
            setattr(household, key, data[key].strip())
    session.add(household)
    session.commit()
    session.refresh(household)
    return household_dict(session, household)


@router.get("/recipes", response_model=list[RecipeOut])
def list_recipes(session: SessionDep) -> list[dict[str, Any]]:
    return [recipes.to_dict(r) for r in recipes.list_recipes(session)]

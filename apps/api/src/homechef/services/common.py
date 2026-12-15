"""Shared lookups."""

from __future__ import annotations

import re
from datetime import date

from sqlmodel import Session, select

from .. import dates
from ..errors import NotFound, ServiceError
from ..models import Household, Member, Staff

UNIT_ALIASES = {
    "g": ("g", 1.0), "gram": ("g", 1.0), "grams": ("g", 1.0), "kg": ("g", 1000.0),
    "ml": ("ml", 1.0), "l": ("ml", 1000.0), "litre": ("ml", 1000.0), "liter": ("ml", 1000.0),
    "pcs": ("pcs", 1.0), "pc": ("pcs", 1.0), "piece": ("pcs", 1.0), "pieces": ("pcs", 1.0),
    "": ("pcs", 1.0),
}

_IRREGULAR = {"leaves": "leaf", "loaves": "loaf", "knives": "knife", "children": "child"}
_KEEP = {"hummus", "couscous", "asparagus", "molasses", "swiss", "lentils"}


def get_household(session: Session) -> Household:
    household = session.exec(select(Household).order_by(Household.id)).first()
    if household is None:
        raise NotFound("household_not_found")
    return household


def today_for(household: Household) -> date:
    return dates.today(household.timezone)


def members_of(session: Session, household: Household) -> list[Member]:
    return list(session.exec(select(Member).where(Member.household_id == household.id).order_by(Member.id)))


def staff_of(session: Session, household: Household, active_only: bool = True) -> list[Staff]:
    stmt = select(Staff).where(Staff.household_id == household.id)
    if active_only:
        stmt = stmt.where(Staff.active == True)  # noqa: E712
    return list(session.exec(stmt.order_by(Staff.id)))


def staff_by_name(session: Session, household: Household, name: str) -> Staff:
    wanted = name.strip().lower()
    candidates = staff_of(session, household)
    for staff in candidates if wanted else []:
        full = staff.name.lower()
        if wanted == full or wanted == full.split()[0] or wanted.split()[0] == full.split()[0]:
            return staff
    names = ", ".join(s.name for s in candidates) or "none"
    raise ServiceError(f"No staff member called '{name}'. Staff: {names}.", 404)


def staff_by_id(session: Session, household: Household, staff_id: int) -> Staff:
    staff = session.get(Staff, staff_id)
    if staff is None or staff.household_id != household.id:
        raise NotFound("staff_not_found")
    return staff


def singular(word: str) -> str:
    if word in _IRREGULAR:
        return _IRREGULAR[word]
    if word in _KEEP or len(word) <= 3:
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("oes") and len(word) > 4:
        return word[:-2]
    if word.endswith(("ches", "shes", "sses", "xes")):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def canonical_name(name: str) -> str:
    """Lowercase canonical singular: 'Chicken Breasts ' -> 'chicken breast'."""
    words = re.sub(r"\s+", " ", name.strip().lower()).split(" ")
    if not words or not words[0]:
        raise ServiceError("name must not be empty", 422)
    words[-1] = singular(words[-1])
    return " ".join(words)


def normalise_unit(quantity: float, unit: str | None) -> tuple[float, str]:
    key = (unit or "").strip().lower()
    if key not in UNIT_ALIASES:
        raise ServiceError(f"Unknown unit '{unit}'. Use g, ml or pcs.", 422)
    base, factor = UNIT_ALIASES[key]
    return quantity * factor, base

"""Demo controls: the owner's reset (admin key), a visitor's start-again (passcode) and the demo's status."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from .. import allowance
from ..config import get_settings
from ..demo_state import get_state
from ..schemas import DemoInfo, Ok
from ..security import require_admin_key, require_passcode

router = APIRouter()


@router.post("/demo/reset", response_model=Ok, dependencies=[Depends(require_admin_key)])
def reset() -> dict[str, bool]:
    get_state().reset()
    return {"ok": True}


@router.post("/demo/start-over", response_model=Ok, dependencies=[Depends(require_passcode)])
def start_over() -> dict[str, bool]:
    """Fresh sample data for everyone (DEMO_VISITOR_RESET). At most once in 5 minutes."""
    if not get_settings().demo_visitor_reset:
        raise HTTPException(status_code=403, detail="start_over_disabled")
    get_state().visitor_reset()
    return {"ok": True}


@router.get("/demo/info", response_model=DemoInfo, dependencies=[Depends(require_passcode)])
def info(request: Request) -> dict[str, Any]:
    """The sample data's day, how it resets, and this visitor's AI use today."""
    return {**get_state().info(), "allowance": allowance.summary(request)}

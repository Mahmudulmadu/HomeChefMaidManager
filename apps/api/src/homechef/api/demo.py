"""Demo reset (admin key)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ..schemas import Ok
from ..security import require_admin_key
from ..seed import reset_and_seed

router = APIRouter()


@router.post("/demo/reset", response_model=Ok, dependencies=[Depends(require_admin_key)])
def reset() -> dict[str, bool]:
    reset_and_seed()
    return {"ok": True}

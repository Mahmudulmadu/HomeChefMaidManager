"""Household memory: what the family wants HomeChef to remember (see, add, edit, delete)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response

from ..schemas import Memory, MemoryCreate, MemoryUpdate
from ..security import require_passcode
from ..services import memory
from ..services.common import get_household
from .deps import SessionDep

router = APIRouter(dependencies=[Depends(require_passcode)])


@router.get("/memories", response_model=list[Memory])
def list_memories(session: SessionDep) -> list[dict[str, Any]]:
    return [memory.to_dict(m) for m in memory.list_memories(session, get_household(session))]


@router.post("/memories", response_model=Memory)
def create_memory(body: MemoryCreate, session: SessionDep) -> dict[str, Any]:
    return memory.to_dict(memory.create(session, get_household(session), body.model_dump(), source="manual"))


@router.patch("/memories/{memory_id}", response_model=Memory)
def update_memory(memory_id: int, body: MemoryUpdate, session: SessionDep) -> dict[str, Any]:
    data = body.model_dump(exclude_unset=True, exclude_none=True)
    return memory.to_dict(memory.update(session, get_household(session), memory_id, data))


@router.delete("/memories/{memory_id}", status_code=204)
def delete_memory(memory_id: int, session: SessionDep) -> Response:
    memory.delete(session, get_household(session), memory_id)
    return Response(status_code=204)

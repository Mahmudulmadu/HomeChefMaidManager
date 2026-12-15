"""Household task planner: recurring tasks and the day's checklist."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from ..schemas import Task, TaskChecklist, TaskCreate, TaskDoneRequest, TaskUpdate, TodayTask
from ..security import require_passcode
from ..services import checklist, tasks
from ..services.common import get_household, today_for
from .deps import SessionDep

router = APIRouter(dependencies=[Depends(require_passcode)])


@router.get("/tasks", response_model=list[Task])
def list_tasks(session: SessionDep) -> list[dict[str, Any]]:
    household = get_household(session)
    label = tasks.staff_label(session, household)
    return [tasks.to_dict(t, label) for t in tasks.list_tasks(session, household)]


@router.get("/tasks/day", response_model=TaskChecklist)
def day_checklist(session: SessionDep, day: date | None = Query(default=None, alias="date")) -> dict[str, Any]:
    """The checklist for a date (default: the household's today): staff and family tasks with done ticks."""
    household = get_household(session)
    return checklist.day_checklist(session, household, day or today_for(household))


@router.post("/tasks", response_model=Task)
def create_task(body: TaskCreate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    task = tasks.create_task(session, household, body.model_dump())
    return tasks.to_dict(task, tasks.staff_label(session, household))


@router.patch("/tasks/{task_id}", response_model=Task)
def update_task(task_id: int, body: TaskUpdate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    task = tasks.update_task(session, household, task_id, body.model_dump(exclude_unset=True, exclude_none=True))
    return tasks.to_dict(task, tasks.staff_label(session, household))


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, session: SessionDep) -> Response:
    tasks.delete_task(session, get_household(session), task_id)
    return Response(status_code=204)


@router.put("/tasks/{task_id}/done", response_model=TodayTask)
def set_done(task_id: int, body: TaskDoneRequest, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    task = tasks.set_done(session, household, task_id, body.date, body.done)
    return tasks.to_dict(task, tasks.staff_label(session, household), body.done)

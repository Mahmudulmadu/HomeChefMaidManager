"""Family calendar: events, their prep tasks and the approved prep plan (the AI proposes plans in Chat)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from ..schemas import Event, EventCreate, EventTask, EventTaskCreate, EventTaskDone, EventUpdate
from ..security import require_passcode
from ..services import events, tasks
from ..services.common import get_household, today_for
from .deps import SessionDep

router = APIRouter(dependencies=[Depends(require_passcode)])


@router.get("/events", response_model=list[Event])
def list_events(session: SessionDep, include_past: bool = Query(default=False)) -> list[dict[str, Any]]:
    """Upcoming events (from today on, by date and time); with include_past, past events too."""
    household = get_household(session)
    today = today_for(household)
    return [events.to_dict(session, household, e, today)
            for e in events.list_events(session, household, today, include_past)]


@router.post("/events", response_model=Event)
def create_event(body: EventCreate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    today = today_for(household)
    event = events.create_event(session, household, today, body.model_dump())
    return events.to_dict(session, household, event, today)


@router.patch("/events/{event_id}", response_model=Event)
def update_event(event_id: int, body: EventUpdate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    today = today_for(household)
    event = events.update_event(session, household, today, event_id,
                                body.model_dump(exclude_unset=True, exclude_none=True))
    return events.to_dict(session, household, event, today)


@router.delete("/events/{event_id}", status_code=204)
def delete_event(event_id: int, session: SessionDep) -> Response:
    """Deletes the event, its prep tasks and its unbought shopping."""
    events.delete_event(session, get_household(session), event_id)
    return Response(status_code=204)


@router.post("/events/{event_id}/tasks", response_model=EventTask)
def add_task(event_id: int, body: EventTaskCreate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    task = events.add_task(session, household, today_for(household), event_id, body.model_dump())
    return events.task_to_dict(task, tasks.staff_label(session, household))


@router.put("/events/tasks/{task_id}/done", response_model=EventTask)
def set_task_done(task_id: int, body: EventTaskDone, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    task = events.set_task_done(session, household, task_id, body.done)
    return events.task_to_dict(task, tasks.staff_label(session, household))


@router.delete("/events/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, session: SessionDep) -> Response:
    events.delete_task(session, get_household(session), task_id)
    return Response(status_code=204)

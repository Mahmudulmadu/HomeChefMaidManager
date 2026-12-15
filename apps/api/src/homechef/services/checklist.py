"""The family's checklist for one day: the recurring tasks, plus the prep tasks of events due that day."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlmodel import Session

from ..errors import ServiceError
from ..models import Household
from . import events, tasks


def day_checklist(session: Session, household: Household, day: date) -> dict[str, Any]:
    base = tasks.day_checklist(session, household, day)
    label = tasks.staff_label(session, household)
    items: list[dict[str, Any]] = [{**t, "event_id": None, "event_title": None} for t in base["tasks"]]
    for task, event in events.tasks_due(session, household, day):
        items.append({"id": task.id, "title": task.title, "time": task.time, "notes": "", "days": [],
                      "assignee": task.assignee, "assignee_label": label if task.assignee == "staff" else "Family",
                      "done": task.done, "event_id": event.id, "event_title": event.title})
    items.sort(key=lambda t: (t["time"], t["event_id"] is not None, t["id"]))
    return {"date": base["date"], "tasks": items, "done_count": sum(1 for t in items if t["done"]),
            "total": len(items)}


def find_item(session: Session, household: Household, title: Any, day: date) -> tuple[str, Any]:
    """("routine", DayTask) or ("event", EventTask) by (part of) the title: the day's tasks first, then any
    open prep task of an upcoming event. Errors name the choices."""
    if not " ".join(str(title or "").split()):
        raise ServiceError("Say which task.")
    pool: list[tuple[str, Any]] = [("routine", t) for t in tasks.tasks_on(session, household, day)]
    pool += [("event", t) for t, _ in events.tasks_due(session, household, day)]
    found = tasks.match_title(pool, lambda x: x[1].title, title)
    if not found:
        due_ids = {t.id for kind, t in pool if kind == "event"}
        later = [("event", t) for t, _ in events.open_tasks(session, household, day) if t.id not in due_ids]
        found = tasks.match_title(later, lambda x: x[1].title, title)
        pool += later
    if len(found) == 1:
        return found[0]
    if not found:
        names = ", ".join(dict.fromkeys(t.title for _, t in pool)) or "none"
        raise ServiceError(f"No task matches '{title}'. Tasks: {names}.")
    raise ServiceError("Which one? " + ", ".join(t.title for _, t in found) + ".")

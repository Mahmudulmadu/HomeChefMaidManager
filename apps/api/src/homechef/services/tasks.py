"""Household task planner: recurring tasks for the staff or the family, and today's checklist.

Rules (code, not the model):
- `time` is HH:MM (24 h); `days` are weekdays 0 = Monday .. 6 = Sunday, at least one.
- `assignee` is "staff" (on the worker's Day Sheet) or "family" (only on the family's pages).
- A staff task is never scheduled on the weekly day off that every helper shares: the day off is protected.
- Ticking a task off is the family's checklist. The worker's Sathi page shows tasks but never reports back.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from typing import Any

from sqlmodel import Session, select

from ..dates import WEEKDAYS
from ..errors import NotFound, ServiceError
from ..models import DayTask, Household, TaskDone
from .common import staff_of

ASSIGNEES = ("staff", "family")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
DAY_NAMES = [d.lower() for d in WEEKDAYS]


def clean_text(value: Any, field: str, max_len: int, required: bool) -> str:
    text = " ".join(str(value or "").split())
    if required and not text:
        raise ServiceError(f"{field} is required.")
    if len(text) > max_len:
        raise ServiceError(f"{field} is too long (at most {max_len} characters).")
    return text


def clean_time(value: Any) -> str:
    text = str(value or "").strip()
    if len(text) == 4 and text[1] == ":":
        text = "0" + text  # 7:30 -> 07:30
    if not TIME_RE.match(text):
        raise ServiceError("time must be HH:MM in 24-hour time, for example 07:30 or 18:00.")
    return text


def _clean_days(value: Any) -> list[int]:
    days: set[int] = set()
    for d in value or []:
        if isinstance(d, str) and d.strip().lower() in DAY_NAMES:
            days.add(DAY_NAMES.index(d.strip().lower()))
        elif isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6:
            days.add(d)
        else:
            raise ServiceError("days must be weekdays: 0-6 (0 = Monday) or names such as 'monday'.")
    if not days:
        raise ServiceError("Choose at least one day.")
    return sorted(days)


def clean_assignee(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text not in ASSIGNEES:
        raise ServiceError("assignee must be 'staff' or 'family'.")
    return text


def protected_days(session: Session, household: Household) -> set[int]:
    """Weekdays on which no helper works (the shared weekly day off). Empty if there is no staff."""
    team = staff_of(session, household)
    if not team:
        return set()
    days = {st.weekly_day_off % 7 for st in team}
    return days if len(team) == 1 else {d for d in days if all(st.weekly_day_off % 7 == d for st in team)}


def check_day_off(session: Session, household: Household, assignee: str, days: list[int]) -> None:
    if assignee != "staff":
        return
    clash = sorted(set(days) & protected_days(session, household))
    if clash:
        names = ", ".join(WEEKDAYS[d] for d in clash)
        raise ServiceError(f"{names} is the helper's weekly day off. Staff tasks can't be scheduled on it.")


def staff_label(session: Session, household: Household) -> str:
    team = staff_of(session, household)
    return team[0].name if len(team) == 1 else "Staff"


def list_tasks(session: Session, household: Household) -> list[DayTask]:
    rows = session.exec(select(DayTask).where(DayTask.household_id == household.id))
    return sorted(rows, key=lambda t: (t.time, t.id or 0))


def tasks_on(session: Session, household: Household, day: date, assignee: str | None = None) -> list[DayTask]:
    return [t for t in list_tasks(session, household)
            if day.weekday() in t.days and (assignee is None or t.assignee == assignee)]


def done_ids(session: Session, household: Household, day: date) -> set[int]:
    rows = session.exec(select(TaskDone).where(TaskDone.household_id == household.id, TaskDone.day == day))
    return {r.task_id for r in rows}


def get_task(session: Session, household: Household, task_id: int) -> DayTask:
    task = session.get(DayTask, task_id)
    if task is None or task.household_id != household.id:
        raise NotFound("task_not_found")
    return task


def to_dict(task: DayTask, label: str, done: bool | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"id": task.id, "title": task.title, "time": task.time, "notes": task.notes,
                           "days": list(task.days), "assignee": task.assignee,
                           "assignee_label": label if task.assignee == "staff" else "Family"}
    if done is not None:
        out["done"] = done
    return out


def day_checklist(session: Session, household: Household, day: date) -> dict[str, Any]:
    label = staff_label(session, household)
    done = done_ids(session, household, day)
    tasks = [to_dict(t, label, t.id in done) for t in tasks_on(session, household, day)]
    return {"date": day.isoformat(), "tasks": tasks, "done_count": sum(1 for t in tasks if t["done"]),
            "total": len(tasks)}


def create_task(session: Session, household: Household, data: dict[str, Any]) -> DayTask:
    assignee = clean_assignee(data.get("assignee", "staff"))
    days = _clean_days(data.get("days"))
    check_day_off(session, household, assignee, days)
    task = DayTask(household_id=household.id, title=clean_text(data.get("title"), "title", 80, True),
                   time=clean_time(data.get("time")), notes=clean_text(data.get("notes"), "notes", 300, False),
                   days=days, assignee=assignee)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def update_task(session: Session, household: Household, task_id: int, data: dict[str, Any]) -> DayTask:
    task = get_task(session, household, task_id)
    if "title" in data:
        task.title = clean_text(data["title"], "title", 80, True)
    if "time" in data:
        task.time = clean_time(data["time"])
    if "notes" in data:
        task.notes = clean_text(data["notes"], "notes", 300, False)
    if "days" in data:
        task.days = _clean_days(data["days"])
    if "assignee" in data:
        task.assignee = clean_assignee(data["assignee"])
    if "days" in data or "assignee" in data:
        check_day_off(session, household, task.assignee, task.days)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def delete_task(session: Session, household: Household, task_id: int) -> None:
    task = get_task(session, household, task_id)
    for row in session.exec(select(TaskDone).where(TaskDone.task_id == task.id)):
        session.delete(row)
    session.flush()
    session.delete(task)
    session.commit()


def set_done(session: Session, household: Household, task_id: int, day: date, done: bool) -> DayTask:
    task = get_task(session, household, task_id)
    if day.weekday() not in task.days:
        raise ServiceError(f"'{task.title}' is not scheduled on {WEEKDAYS[day.weekday()]}.")
    row = session.exec(select(TaskDone).where(TaskDone.task_id == task.id, TaskDone.day == day)).first()
    if done and row is None:
        session.add(TaskDone(household_id=household.id, task_id=task.id, day=day))
    elif not done and row is not None:
        session.delete(row)
    session.commit()
    return task


def match_title[T](pool: list[T], title_of: Callable[[T], str], wanted: str) -> list[T]:
    """Items whose title is `wanted`, else contains it, else contains all of its words (3+ letters)."""
    wanted = " ".join(str(wanted or "").lower().split())
    if not wanted:
        return []
    exact = [x for x in pool if title_of(x).lower() == wanted]
    found = exact or [x for x in pool if wanted in title_of(x).lower()]
    if not found:
        words = [w for w in re.findall(r"[a-z]+", wanted) if len(w) > 2]
        found = [x for x in pool if words and all(w in title_of(x).lower() for w in words)]
    return found


def find_by_title(session: Session, household: Household, title: str, day: date | None = None) -> DayTask:
    """Match a task by (part of) its title, preferring tasks scheduled on `day`. Errors name the choices."""
    if not " ".join(str(title or "").split()):
        raise ServiceError("Say which task.")
    pool = tasks_on(session, household, day) if day else list_tasks(session, household)
    found = match_title(pool, lambda t: t.title, title)
    if len(found) == 1:
        return found[0]
    if not found:
        names = ", ".join(t.title for t in pool) or "none"
        raise ServiceError(f"No task matches '{title}'. Tasks: {names}.")
    raise ServiceError("Which one? " + ", ".join(t.title for t in found) + ".")

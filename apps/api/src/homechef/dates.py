"""Household-local dates. HC_TODAY=YYYY-MM-DD pins "today" for tests and demos."""

from __future__ import annotations

import calendar
import os
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def zone(tz: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def is_valid_timezone(tz: str) -> bool:
    try:
        ZoneInfo(tz)
        return True
    except (ZoneInfoNotFoundError, ValueError):
        return False


def now_local(tz: str) -> datetime:
    """Current local time; with HC_TODAY the date is pinned and the time of day is kept."""
    now = datetime.now(zone(tz))
    pinned = os.environ.get("HC_TODAY", "").strip()
    if pinned:
        try:
            d = date.fromisoformat(pinned)
            return now.replace(year=d.year, month=d.month, day=d.day)
        except ValueError:
            pass
    return now


def today(tz: str) -> date:
    return now_local(tz).date()


def utc_now() -> datetime:
    """Aware UTC timestamp (SQLModel stores aware datetimes as UTC)."""
    return datetime.now(UTC)


def iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.isoformat()


def parse_date(value: str) -> date:
    return date.fromisoformat(value.strip())


def parse_month(value: str) -> tuple[int, int]:
    """Parse YYYY-MM. Raises ValueError."""
    value = value.strip()
    if len(value) != 7 or value[4] != "-":
        raise ValueError("month must be YYYY-MM")
    year, month = int(value[:4]), int(value[5:])
    if not 1 <= month <= 12:
        raise ValueError("month must be YYYY-MM")
    return year, month


def month_str(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def days_in_month(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def month_days(year: int, month: int) -> list[date]:
    return [date(year, month, day) for day in range(1, days_in_month(year, month) + 1)]


def previous_month(d: date) -> date:
    first = d.replace(day=1)
    return (first - timedelta(days=1)).replace(day=1)


def weekday_name(d: date) -> str:
    return WEEKDAYS[d.weekday()]


def nice_date(d: date) -> str:
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}"

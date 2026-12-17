"""SQLModel tables (contract section 4). Money is integer minor units plus an ISO 4217 code."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from .dates import utc_now


def _json(default: Any = list) -> Any:
    return Field(default_factory=default, sa_column=Column(JSON, nullable=False))


class Household(SQLModel, table=True):
    __tablename__ = "household"
    id: int | None = Field(default=None, primary_key=True)
    name: str
    currency: str = "USD"
    timezone: str = "UTC"
    city: str = ""
    house_notes: str = ""
    emergency_number: str = ""
    locale: str = "en"


class Member(SQLModel, table=True):
    __tablename__ = "member"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    name: str
    role: str = "adult"
    allergies: list[str] = _json()
    dislikes: list[str] = _json()
    diet: str | None = None


class Staff(SQLModel, table=True):
    __tablename__ = "staff"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    name: str
    role: str = "helper"
    monthly_salary_minor: int
    currency: str = "USD"
    weekly_day_off: int = 6
    sathi_token: str = Field(index=True, unique=True)
    preferred_language: str = "en"
    active: bool = True


class InventoryItem(SQLModel, table=True):
    __tablename__ = "inventory_item"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    name: str
    quantity: float
    unit: str
    category: str = "other"
    location: str = "fridge"
    expiry_date: date | None = None
    updated_at: datetime = Field(default_factory=utc_now)


class Recipe(SQLModel, table=True):
    __tablename__ = "recipe"
    id: int | None = Field(default=None, primary_key=True)
    name: str
    servings: int
    minutes: int
    slots: list[str] = _json()
    tags: list[str] = _json()
    ingredients: list[dict[str, Any]] = _json()
    steps: list[str] = _json()
    allergens: list[str] = _json()


class IngredientPrice(SQLModel, table=True):
    __tablename__ = "ingredient_price"
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    unit: str
    price_per_unit_minor: float


class Proposal(SQLModel, table=True):
    __tablename__ = "proposal"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    kind: str
    status: str = "pending"
    title: str
    payload: dict[str, Any] = _json(dict)
    created_at: datetime = Field(default_factory=utc_now)
    decided_at: datetime | None = None


class MealPlan(SQLModel, table=True):
    __tablename__ = "meal_plan"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    proposal_id: int | None = Field(default=None, foreign_key="proposal.id")
    status: str = "approved"
    start_date: date
    end_date: date


class MealPlanEntry(SQLModel, table=True):
    __tablename__ = "meal_plan_entry"
    id: int | None = Field(default=None, primary_key=True)
    meal_plan_id: int = Field(foreign_key="meal_plan.id", index=True)
    date: date
    slot: str
    recipe_id: int = Field(foreign_key="recipe.id")
    servings: int = 3
    why: str = ""


class GroceryList(SQLModel, table=True):
    __tablename__ = "grocery_list"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    meal_plan_id: int | None = Field(default=None, foreign_key="meal_plan.id")
    status: str = "active"


class GroceryItem(SQLModel, table=True):
    __tablename__ = "grocery_item"
    id: int | None = Field(default=None, primary_key=True)
    grocery_list_id: int = Field(foreign_key="grocery_list.id", index=True)
    name: str
    quantity: float
    unit: str
    est_price_minor: int = 0
    checked: bool = False
    source: str = "manual"
    event_id: int | None = None  # set for shopping added by an approved event plan (no FK: kept if bought)


class Attendance(SQLModel, table=True):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("staff_id", "date"),)
    id: int | None = Field(default=None, primary_key=True)
    staff_id: int = Field(foreign_key="staff.id", index=True)
    date: date
    status: str
    note: str | None = None


class PayRun(SQLModel, table=True):
    __tablename__ = "pay_run"
    id: int | None = Field(default=None, primary_key=True)
    staff_id: int = Field(foreign_key="staff.id", index=True)
    period: str
    status: str = "awaiting_approval"
    breakdown: dict[str, Any] = _json(dict)
    net_minor: int
    currency: str = "USD"
    proposal_id: int | None = Field(default=None, foreign_key="proposal.id")
    approved_at: datetime | None = None


class Brief(SQLModel, table=True):
    __tablename__ = "brief"
    __table_args__ = (UniqueConstraint("household_id", "date"),)
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    date: date
    text: str
    facts: dict[str, Any] = _json(dict)
    generated_at: datetime = Field(default_factory=utc_now)


class DayTask(SQLModel, table=True):
    """A recurring household task. `days` are weekdays (0 = Monday). `assignee` is "staff" (shown on the
    worker's Day Sheet) or "family" (shown only to the family)."""

    __tablename__ = "day_task"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    title: str
    time: str
    notes: str = ""
    days: list[int] = _json()
    assignee: str = "staff"


class Memory(SQLModel, table=True):
    """Something the family wants HomeChef to remember (a preference, routine or house rule).
    Only the family adds it, or approves the AI's suggestion; the worker never sees it."""

    __tablename__ = "memory"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    text: str
    category: str = "other"
    source: str = "manual"  # manual (typed by the family) | chat (an approved AI suggestion)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Event(SQLModel, table=True):
    """A family calendar event: guests, a birthday, a school event, an outing.

    `plan` holds the approved prep plan (menu, notes, approval time); it is empty until a person approves
    an "event_plan" card. The prep tasks are EventTask rows; the shopping is GroceryItem rows with event_id.
    """

    __tablename__ = "event"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    title: str
    date: date
    time: str = ""  # HH:MM, or "" when there is no set time
    kind: str = "other"  # guests | birthday | school | outing | other
    guests: int = 0  # people coming who are not household members
    guest_allergies: list[str] = _json()  # allergen vocabulary, checked like the members' allergies
    notes: str = ""
    plan: dict[str, Any] = _json(dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class EventTask(SQLModel, table=True):
    """A one-off prep task for an event, due on one date. From an approved plan or added by the family.
    Staff tasks also appear on the worker's Day Sheet on their due date (without the done state)."""

    __tablename__ = "event_task"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    event_id: int = Field(foreign_key="event.id", index=True)
    title: str
    due_date: date
    time: str
    assignee: str = "family"  # staff | family
    source: str = "plan"  # plan (an approved event_plan card) | manual (added by the family)
    done: bool = False
    done_at: datetime | None = None


class TaskDone(SQLModel, table=True):
    """A task ticked off for one date (the family's checklist; the worker's Sathi page never reports)."""

    __tablename__ = "task_done"
    __table_args__ = (UniqueConstraint("task_id", "day"),)
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    task_id: int = Field(foreign_key="day_task.id", index=True)
    day: date
    done_at: datetime = Field(default_factory=utc_now)


class Conversation(SQLModel, table=True):
    __tablename__ = "conversation"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    audience: str = "employer"
    staff_id: int | None = Field(default=None, foreign_key="staff.id")
    created_at: datetime = Field(default_factory=utc_now)


class Message(SQLModel, table=True):
    __tablename__ = "message"
    id: int | None = Field(default=None, primary_key=True)
    conversation_id: int = Field(foreign_key="conversation.id", index=True)
    role: str
    text: str
    proposal_ids: list[int] = _json()
    # The agents of the team that wrote this reply, in order (llm/team.py); empty for user messages.
    agents: list[str] = Field(default_factory=list,
                              sa_column=Column(JSON, nullable=False, server_default="[]"))
    # The steps the team took for this reply: {"agent", "tool", "ok"} (+ "target" for a handoff).
    steps: list[dict[str, Any]] = Field(default_factory=list,
                                        sa_column=Column(JSON, nullable=False, server_default="[]"))
    created_at: datetime = Field(default_factory=utc_now)


class Expense(SQLModel, table=True):
    """Household spending, in integer minor units of the household currency (feature 4)."""

    __tablename__ = "expense"
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    date: date
    amount_minor: int
    category: str = "other"
    description: str = ""
    source: str = "manual"  # manual | chat | pay_run
    # Set when an approved pay run made the entry: such entries are locked (change the pay run instead).
    pay_run_id: int | None = Field(default=None, foreign_key="pay_run.id", index=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class BudgetLimit(SQLModel, table=True):
    """A monthly spending limit for one category."""

    __tablename__ = "budget_limit"
    __table_args__ = (UniqueConstraint("household_id", "category"),)
    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    category: str
    monthly_limit_minor: int
    updated_at: datetime = Field(default_factory=utc_now)

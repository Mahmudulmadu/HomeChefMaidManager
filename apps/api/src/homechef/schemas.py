"""Request and response models. Field by field the same as the TypeScript shapes of contract section 7."""

from __future__ import annotations

import datetime as dt
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

AttendanceStatus = Literal["present", "absent", "paid_leave", "unpaid_leave", "half_day", "day_off"]
Slot = Literal["breakfast", "lunch", "dinner"]
Location = Literal["fridge", "freezer", "pantry"]


class Health(BaseModel):
    status: Literal["ok"]
    llm_mode: Literal["azure", "fake"]
    store: Literal["cosmos", "sqlite"]
    ai_spent_usd: float
    ai_budget_usd: float
    version: str


class Member(BaseModel):
    id: int
    name: str
    role: Literal["adult", "child"]
    allergies: list[str]
    dislikes: list[str]
    diet: str | None


class Staff(BaseModel):
    id: int
    name: str
    role: str
    monthly_salary_minor: int
    currency: str
    weekly_day_off: int
    sathi_path: str
    today_status: AttendanceStatus | None


class Household(BaseModel):
    id: int
    name: str
    currency: str
    timezone: str
    city: str
    house_notes: str
    emergency_number: str
    today: str
    members: list[Member]
    staff: list[Staff]


class HouseholdUpdate(BaseModel):
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    timezone: str | None = Field(default=None, max_length=64)
    city: str | None = Field(default=None, max_length=100)
    house_notes: str | None = Field(default=None, max_length=2000)
    emergency_number: str | None = Field(default=None, max_length=40)


class InventoryItem(BaseModel):
    id: int
    name: str
    quantity: float
    unit: str
    category: str
    location: Location
    expiry_date: str | None
    days_left: int | None


class InventoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    quantity: float = Field(ge=0)
    unit: str = Field(max_length=10)
    category: str | None = Field(default=None, max_length=40)
    location: Location | None = None
    expiry_date: date | None = None


class InventoryUpdate(BaseModel):
    quantity: float | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=10)
    location: Location | None = None
    expiry_date: date | None = None
    name: str | None = Field(default=None, min_length=1, max_length=80)


class Ingredient(BaseModel):
    name: str
    quantity: float
    unit: str
    staple: bool


class Recipe(BaseModel):
    id: int
    name: str
    servings: int
    minutes: int
    slots: list[str]
    tags: list[str]
    ingredients: list[Ingredient]
    steps: list[str]
    allergens: list[str]


class MealEntry(BaseModel):
    date: str
    slot: Slot
    recipe_id: int
    recipe_name: str
    servings: int
    why: str
    uses_expiring: list[str]


class GroceryLine(BaseModel):
    name: str
    quantity: float
    unit: str
    est_price_minor: int


class AllergyCheck(BaseModel):
    ok: bool
    notes: list[str]


class MealPlanDetails(BaseModel):
    from_date: str
    to_date: str
    meals: list[MealEntry]
    grocery: list[GroceryLine]
    grocery_total_minor: int
    currency: str
    allergy_check: AllergyCheck
    notes: str | None


class PayLine(BaseModel):
    label: str
    amount_minor: int


class PayBreakdown(BaseModel):
    staff_id: int
    staff_name: str
    period: str
    days_in_month: int
    monthly_salary_minor: int
    unpaid_days: float
    deduction_minor: int
    adjustments_minor: int
    adjustment_note: str | None
    net_minor: int
    currency: str
    lines: list[PayLine]
    attendance_counts: dict[str, int]
    rule: str


MemoryCategory = Literal["food", "routine", "shopping", "home", "other"]


class MemoryDetails(BaseModel):
    """A memory the AI suggests; it is saved only when a person approves the card."""

    text: str
    category: MemoryCategory
    action: Literal["remember", "forget"] = "remember"  # "forget": approving the card deletes the memory
    memory_id: int | None = None  # the memory to delete (forget cards only)


class Memory(BaseModel):
    id: int
    text: str
    category: MemoryCategory
    source: Literal["manual", "chat"]
    created_at: str
    updated_at: str


class MemoryCreate(BaseModel):
    text: str = Field(min_length=3, max_length=160)
    category: MemoryCategory = "other"


class MemoryUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=3, max_length=160)
    category: MemoryCategory | None = None


EventKind = Literal["guests", "birthday", "school", "outing", "other"]
Assignee = Literal["staff", "family"]


class EventDish(BaseModel):
    recipe_id: int
    recipe_name: str
    servings: int
    minutes: int


class PlanTask(BaseModel):
    title: str
    due_date: str
    time: str
    assignee: Assignee
    assignee_label: str


class EventPlanDetails(BaseModel):
    """A prep plan the AI proposes for an event; nothing changes until a person approves the card."""

    event_id: int
    event_title: str
    event_date: str
    event_time: str
    guests: int
    guest_allergies: list[str]
    checklist: list[PlanTask]
    menu: list[EventDish]
    extras: list[str]
    grocery: list[GroceryLine]
    grocery_total_minor: int
    currency: str
    allergy_check: AllergyCheck
    notes: str | None


class EventTask(BaseModel):
    id: int
    event_id: int
    title: str
    due_date: str
    time: str
    assignee: Assignee
    assignee_label: str
    source: Literal["plan", "manual"]
    done: bool


class EventPlan(BaseModel):
    """The approved plan of an event. `warnings` is a live allergy re-check (allergies can change)."""

    menu: list[EventDish]
    extras: list[str]
    notes: str | None
    approved_at: str | None
    warnings: list[str]


class Event(BaseModel):
    id: int
    title: str
    date: str
    time: str
    kind: EventKind
    guests: int
    guest_allergies: list[str]
    notes: str
    days_until: int
    plan: EventPlan | None
    tasks: list[EventTask]
    done_count: int
    total: int


class EventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    date: date
    time: str = Field(default="", max_length=5, description="HH:MM, 24-hour, or empty")
    kind: EventKind = "other"
    guests: int = Field(default=0, ge=0, le=50)
    guest_allergies: list[str] = Field(default_factory=list, max_length=12)
    notes: str = Field(default="", max_length=300)


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    date: dt.date | None = None  # dt.: a field named "date" with a default would shadow the type
    time: str | None = Field(default=None, max_length=5)
    kind: EventKind | None = None
    guests: int | None = Field(default=None, ge=0, le=50)
    guest_allergies: list[str] | None = Field(default=None, max_length=12)
    notes: str | None = Field(default=None, max_length=300)


class EventTaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    due_date: date
    time: str = Field(min_length=4, max_length=5, description="HH:MM, 24-hour")
    assignee: Assignee = "family"


class EventTaskDone(BaseModel):
    done: bool


BudgetStatus = Literal["over", "near", "pace", "ok", "no_limit"]


class Expense(BaseModel):
    id: int
    date: str
    amount_minor: int
    category: str
    category_label: str
    description: str
    source: Literal["manual", "chat", "pay_run"]
    locked: bool  # made by an approved pay run: change the pay run instead


class ExpenseCreate(BaseModel):
    date: dt.date | None = None  # default: today
    amount_minor: int = Field(gt=0, le=1_000_000_000)
    category: str = Field(min_length=1, max_length=40)
    description: str = Field(default="", max_length=80)


class ExpenseUpdate(BaseModel):
    date: dt.date | None = None
    amount_minor: int | None = Field(default=None, gt=0, le=1_000_000_000)
    category: str | None = Field(default=None, min_length=1, max_length=40)
    description: str | None = Field(default=None, max_length=80)


class BudgetLimitSet(BaseModel):
    monthly_limit_minor: int | None = Field(default=None, ge=0, le=10_000_000_000)  # null or 0 removes it


class BudgetLimit(BaseModel):
    category: str
    monthly_limit_minor: int | None


class BudgetCategory(BaseModel):
    category: str
    label: str
    spent_minor: int
    limit_minor: int | None
    used_pct: int | None
    projected_minor: int | None  # this month only, for day-to-day categories
    previous_minor: int
    average_minor: int | None  # the 3 months before, when 2 or more had spending
    status: BudgetStatus
    unusual: bool


class BudgetInsight(BaseModel):
    level: Literal["bad", "warn", "info"]
    category: str | None
    text: str
    tip: str | None


class MonthTotal(BaseModel):
    month: str
    total_spent_minor: int


class CategoryOption(BaseModel):
    key: str
    label: str


class BudgetSummary(BaseModel):
    """One month in numbers. Every figure is computed by the server; the AI only words them."""

    month: str
    label: str
    currency: str
    current: bool
    days_in_month: int
    days_elapsed: int
    total_spent_minor: int
    total_limit_minor: int | None
    total_status: BudgetStatus
    projected_total_minor: int | None
    previous_total_minor: int
    trend: list[MonthTotal]  # the 3 months before, then this month (oldest first)
    categories: list[BudgetCategory]
    insights: list[BudgetInsight]
    expense_count: int
    category_options: list[CategoryOption]
    limits: dict[str, int]


class ApprovalCard(BaseModel):
    id: int
    kind: Literal["meal_plan", "salary_settlement", "memory", "event_plan"]
    status: Literal["pending", "approved", "rejected"]
    title: str
    summary: str
    details: MealPlanDetails | PayBreakdown | MemoryDetails | EventPlanDetails
    created_at: str
    decided_at: str | None


class AgentTag(BaseModel):
    key: str
    label: str


class Allowance(BaseModel):
    """A visitor's AI use today (allowance.py); a limit of 0 means no limit."""

    requests: int
    requests_limit: int
    usd: float
    usd_limit: float
    resets: str


class DemoInfo(BaseModel):
    seeded_on: str
    daily_reset: bool
    visitor_reset: bool
    timezone: str
    allowance: Allowance


class AgentStep(BaseModel):
    """One step the team took for a reply: which agent, what it did, and whether it worked."""

    agent: str
    action: str
    ok: bool


class ChatMessage(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    text: str
    cards: list[ApprovalCard]
    agents: list[AgentTag] = []
    steps: list[AgentStep] = []
    created_at: str


class AgentInfo(BaseModel):
    key: str
    label: str
    purpose: str
    tier: Literal["fast", "strong"]
    tools: list[str]


class AgentTeam(BaseModel):
    """The AI team for the Settings page. `mode` single: one agent with every tool."""

    mode: Literal["multi", "single"]
    llm_mode: str
    agents: list[AgentInfo]


class ChatRequest(BaseModel):
    conversation_id: int | None = None
    message: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    conversation_id: int
    message: ChatMessage


class ChatHistory(BaseModel):
    conversation_id: int
    messages: list[ChatMessage]


class MealPlan(BaseModel):
    id: int
    from_date: str
    to_date: str
    meals: list[MealEntry]


class GroceryItem(BaseModel):
    id: int
    name: str
    quantity: float
    unit: str
    est_price_minor: int
    checked: bool
    source: str


class GroceryItemUpdate(BaseModel):
    checked: bool


class GroceryList(BaseModel):
    id: int
    items: list[GroceryItem]
    total_minor: int
    currency: str


class AttendanceDay(BaseModel):
    date: str
    status: AttendanceStatus | None
    note: str | None


class AttendanceMonth(BaseModel):
    staff_id: int
    month: str
    days: list[AttendanceDay]


class AttendanceUpdate(BaseModel):
    status: AttendanceStatus | None = None
    note: str | None = Field(default=None, max_length=300)


class PayRunCreate(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    adjustments_minor: int | None = Field(default=None, ge=-10_000_000, le=10_000_000)
    adjustment_note: str | None = Field(default=None, max_length=200)


class PayRunSummary(BaseModel):
    id: int
    period: str
    status: Literal["awaiting_approval", "approved", "rejected"]
    net_minor: int
    currency: str
    approved_at: str | None


class Brief(BaseModel):
    date: str
    text: str
    generated_at: str
    facts: dict[str, Any]


class DayMeal(BaseModel):
    slot: str  # breakfast | lunch | dinner | event
    event: str | None = None  # the event's title, for a dish of an approved event plan
    recipe_name: str
    servings: int
    minutes: int
    ingredients: list[Ingredient]
    steps: list[str]
    allergy_warnings: list[str]


class DayTask(BaseModel):
    id: int
    kind: Literal["routine", "event"]  # a recurring task, or a prep task of an event (ids are per kind)
    time: str
    title: str
    notes: str


class Task(BaseModel):
    """A recurring household task (the planner). days: 0 = Monday .. 6 = Sunday."""

    id: int
    title: str
    time: str
    notes: str
    days: list[int]
    assignee: Assignee
    assignee_label: str


class TodayTask(Task):
    """A checklist row: a recurring task, or (event_id set) a prep task of an event due that day."""

    done: bool
    event_id: int | None = None
    event_title: str | None = None


class TaskChecklist(BaseModel):
    date: str
    tasks: list[TodayTask]
    done_count: int
    total: int


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    time: str = Field(min_length=4, max_length=5, description="HH:MM, 24-hour")
    days: list[int] = Field(min_length=1, max_length=7)
    assignee: Assignee = "staff"
    notes: str = Field(default="", max_length=300)


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    time: str | None = Field(default=None, min_length=4, max_length=5)
    days: list[int] | None = Field(default=None, min_length=1, max_length=7)
    assignee: Assignee | None = None
    notes: str | None = Field(default=None, max_length=300)


class TaskDoneRequest(BaseModel):
    date: date
    done: bool


class DaySheet(BaseModel):
    date: str
    worker_name: str
    household_name: str
    greeting: str
    allergy_alerts: list[str]
    tasks: list[DayTask]
    meals: list[DayMeal]
    house_notes: list[str]
    rights_and_help: list[str]
    emergency_number: str


class AskRequest(BaseModel):
    conversation_id: int | None = None
    message: str = Field(min_length=1, max_length=500)


class AskResponse(BaseModel):
    conversation_id: int
    reply: str


class Ok(BaseModel):
    ok: bool

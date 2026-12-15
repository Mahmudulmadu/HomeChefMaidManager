"""Household budget and expenses: spending entries, monthly limits and the month in numbers."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from ..schemas import BudgetLimit, BudgetLimitSet, BudgetSummary, Expense, ExpenseCreate, ExpenseUpdate
from ..security import require_passcode
from ..services import budget
from ..services.common import get_household, today_for
from .deps import SessionDep

router = APIRouter(dependencies=[Depends(require_passcode)])


@router.get("/expenses", response_model=list[Expense])
def list_expenses(session: SessionDep, month: str | None = Query(default=None, description="YYYY-MM"),
                  category: str | None = Query(default=None)) -> list[dict[str, Any]]:
    """A month's spending, newest first (default: this month)."""
    household = get_household(session)
    year, mon = budget.month_of(month, today_for(household))
    key = budget.clean_category(category) if category else None
    return [budget.to_dict(e) for e in budget.list_expenses(session, household, year, mon, key)]


@router.post("/expenses", response_model=Expense)
def add_expense(body: ExpenseCreate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    return budget.to_dict(budget.add_expense(session, household, today_for(household), body.model_dump()))


@router.patch("/expenses/{expense_id}", response_model=Expense)
def update_expense(expense_id: int, body: ExpenseUpdate, session: SessionDep) -> dict[str, Any]:
    """Entries made by an approved pay run are locked (409)."""
    household = get_household(session)
    e = budget.update_expense(session, household, today_for(household), expense_id,
                              body.model_dump(exclude_unset=True, exclude_none=True))
    return budget.to_dict(e)


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, session: SessionDep) -> Response:
    budget.delete_expense(session, get_household(session), expense_id)
    return Response(status_code=204)


@router.get("/budget", response_model=BudgetSummary)
def get_budget(session: SessionDep, month: str | None = Query(default=None, description="YYYY-MM")) -> dict[str, Any]:
    """Totals against the budget, a projection for this month, the 3-month trend and warnings."""
    household = get_household(session)
    today = today_for(household)
    year, mon = budget.month_of(month, today)
    return {**budget.summary(session, household, today, year, mon),
            "category_options": [{"key": k, "label": v} for k, v in budget.CATEGORIES.items()],
            "limits": budget.limits(session, household)}


@router.put("/budget/limits/{category}", response_model=BudgetLimit)
def set_limit(category: str, body: BudgetLimitSet, session: SessionDep) -> dict[str, Any]:
    """Set a category's monthly budget; null or 0 removes it."""
    key = budget.clean_category(category)
    return {"category": key,
            "monthly_limit_minor": budget.set_limit(session, get_household(session), key, body.monthly_limit_minor)}

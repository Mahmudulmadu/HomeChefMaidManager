"""Inventory, meal plan and grocery list."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response

from ..schemas import GroceryItem, GroceryItemUpdate, GroceryList, InventoryCreate, InventoryItem, InventoryUpdate
from ..schemas import MealPlan as MealPlanOut
from ..security import require_passcode
from ..services import inventory, meals
from ..services.common import get_household, today_for
from .deps import SessionDep

router = APIRouter(dependencies=[Depends(require_passcode)])


@router.get("/inventory", response_model=list[InventoryItem])
def list_inventory(session: SessionDep) -> list[dict[str, Any]]:
    household = get_household(session)
    today = today_for(household)
    return [inventory.to_dict(i, today) for i in inventory.list_items(session, household)]


@router.post("/inventory", response_model=InventoryItem)
def create_inventory(body: InventoryCreate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    item = inventory.create_item(session, household, body.model_dump())
    return inventory.to_dict(item, today_for(household))


@router.patch("/inventory/{item_id}", response_model=InventoryItem)
def update_inventory(item_id: int, body: InventoryUpdate, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    item = inventory.update_item(session, household, item_id, body.model_dump(exclude_unset=True))
    return inventory.to_dict(item, today_for(household))


@router.delete("/inventory/{item_id}", status_code=204)
def delete_inventory(item_id: int, session: SessionDep) -> Response:
    inventory.delete_item(session, get_household(session), item_id)
    return Response(status_code=204)


@router.get("/meal-plan/current", response_model=MealPlanOut | None)
def current_meal_plan(session: SessionDep) -> dict[str, Any] | None:
    household = get_household(session)
    today = today_for(household)
    plan = meals.current_plan(session, household, today)
    return meals.plan_to_dict(session, household, plan, today) if plan else None


@router.get("/grocery-list/current", response_model=GroceryList | None)
def current_grocery_list(session: SessionDep) -> dict[str, Any] | None:
    household = get_household(session)
    gl = meals.active_list(session, household)
    return meals.list_to_dict(session, household, gl) if gl else None


@router.patch("/grocery-list/items/{item_id}", response_model=GroceryItem)
def check_grocery_item(item_id: int, body: GroceryItemUpdate, session: SessionDep) -> dict[str, Any]:
    item = meals.set_checked(session, get_household(session), item_id, body.checked)
    return meals.item_to_dict(item)

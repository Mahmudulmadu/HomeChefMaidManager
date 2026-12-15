"""Inventory: list, edit and the tool-driven adjustments."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlmodel import Session, select

from ..dates import utc_now
from ..errors import NotFound, ServiceError
from ..models import Household, InventoryItem
from .common import canonical_name, normalise_unit

LOCATIONS = ("fridge", "freezer", "pantry")


def days_left(item: InventoryItem, today: date) -> int | None:
    return None if item.expiry_date is None else (item.expiry_date - today).days


def to_dict(item: InventoryItem, today: date) -> dict[str, Any]:
    return {
        "id": item.id,
        "name": item.name,
        "quantity": round(item.quantity, 3),
        "unit": item.unit,
        "category": item.category,
        "location": item.location,
        "expiry_date": item.expiry_date.isoformat() if item.expiry_date else None,
        "days_left": days_left(item, today),
    }


def list_items(session: Session, household: Household) -> list[InventoryItem]:
    items = list(session.exec(select(InventoryItem).where(InventoryItem.household_id == household.id)))
    return sorted(items, key=lambda i: (i.expiry_date is None, i.expiry_date or date.max, i.name))


def expiring(session: Session, household: Household, today: date, within_days: int) -> list[InventoryItem]:
    return [
        i for i in list_items(session, household)
        if i.expiry_date is not None and (i.expiry_date - today).days <= within_days
    ]


def expiring_names(session: Session, household: Household, today: date, within_days: int = 3) -> set[str]:
    return {i.name for i in expiring(session, household, today, within_days)}


def get_item(session: Session, household: Household, item_id: int) -> InventoryItem:
    item = session.get(InventoryItem, item_id)
    if item is None or item.household_id != household.id:
        raise NotFound("inventory_item_not_found")
    return item


def _check_location(location: str) -> str:
    if location not in LOCATIONS:
        raise ServiceError("location must be fridge, freezer or pantry", 422)
    return location


def create_item(session: Session, household: Household, data: dict[str, Any]) -> InventoryItem:
    quantity, unit = normalise_unit(float(data["quantity"]), data.get("unit"))
    if quantity < 0:
        raise ServiceError("quantity must not be negative", 422)
    item = InventoryItem(
        household_id=household.id,
        name=canonical_name(data["name"]),
        quantity=quantity,
        unit=unit,
        category=(data.get("category") or "other").strip().lower() or "other",
        location=_check_location(data.get("location") or "fridge"),
        expiry_date=data.get("expiry_date"),
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def update_item(session: Session, household: Household, item_id: int, data: dict[str, Any]) -> InventoryItem:
    item = get_item(session, household, item_id)
    if data.get("name") is not None:
        item.name = canonical_name(data["name"])
    if data.get("quantity") is not None or data.get("unit") is not None:
        qty = float(data["quantity"]) if data.get("quantity") is not None else item.quantity
        quantity, unit = normalise_unit(qty, data.get("unit") if data.get("unit") is not None else item.unit)
        if quantity < 0:
            raise ServiceError("quantity must not be negative", 422)
        item.quantity, item.unit = quantity, unit
    if data.get("location") is not None:
        item.location = _check_location(data["location"])
    if "expiry_date" in data:
        item.expiry_date = data["expiry_date"]
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def delete_item(session: Session, household: Household, item_id: int) -> None:
    item = get_item(session, household, item_id)
    session.delete(item)
    session.commit()


def search(session: Session, household: Household, query: str | None, location: str) -> list[InventoryItem]:
    items = list_items(session, household)
    if location and location != "any":
        items = [i for i in items if i.location == location]
    if query:
        words = [w for w in canonical_name(query).split() if w]
        items = [i for i in items if any(w in i.name or w in i.category for w in words)]
    return items


def adjust(session: Session, household: Household, changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply used_all / used_some / added / discarded changes. Returns one result per change."""
    results: list[dict[str, Any]] = []
    for change in changes:
        try:
            name = canonical_name(str(change.get("name", "")))
        except ServiceError as exc:
            results.append({"name": change.get("name"), "error": exc.detail})
            continue
        action = change.get("action")
        qty_raw = change.get("quantity")
        matches = [i for i in list_items(session, household) if i.name == name]
        if action not in ("used_all", "used_some", "added", "discarded"):
            results.append({"name": name, "error": f"unknown action '{action}'"})
            continue
        quantity: float | None = None
        unit: str | None = None
        if qty_raw is not None:
            try:
                quantity, unit = normalise_unit(float(qty_raw), change.get("unit") or (
                    matches[0].unit if matches else "pcs"))
            except ServiceError as exc:
                results.append({"name": name, "error": exc.detail})
                continue
            if quantity < 0:
                results.append({"name": name, "error": "quantity must not be negative"})
                continue
        if action == "added":
            target = next((i for i in matches if unit is None or i.unit == unit), None)
            add_qty = quantity if quantity is not None else 1.0
            if target is not None:
                target.quantity += add_qty
                target.updated_at = utc_now()
                session.add(target)
                results.append({"name": name, "action": action, "quantity": round(target.quantity, 3),
                                "unit": target.unit})
            else:
                item = InventoryItem(household_id=household.id, name=name, quantity=add_qty, unit=unit or "pcs",
                                     category="other", location="fridge")
                session.add(item)
                results.append({"name": name, "action": action, "quantity": add_qty, "unit": unit or "pcs",
                                "created": True})
            continue
        if not matches:
            results.append({"name": name, "error": "not in the inventory"})
            continue
        if action == "used_all" or (action == "discarded" and quantity is None):
            for item in matches:
                session.delete(item)
            results.append({"name": name, "action": action, "removed": True})
            continue
        if quantity is None:
            results.append({"name": name, "error": "quantity is required for used_some"})
            continue
        remaining = quantity
        for item in matches:
            if unit is not None and item.unit != unit:
                continue
            take = min(item.quantity, remaining)
            item.quantity -= take
            remaining -= take
            item.updated_at = utc_now()
            if item.quantity <= 1e-9:
                session.delete(item)
            else:
                session.add(item)
        left = sum(i.quantity for i in matches if (unit is None or i.unit == unit) and i.quantity > 1e-9)
        results.append({"name": name, "action": action, "quantity_left": round(left, 3), "unit": unit})
    session.commit()
    return results

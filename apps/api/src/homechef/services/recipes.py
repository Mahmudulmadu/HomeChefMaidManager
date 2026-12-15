"""Recipes, allergen derivation and search (household allergens are filtered out by the server)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any

from sqlmodel import Session, select

from .. import allergens as allergen_rules
from ..models import Household, Recipe
from . import inventory
from .common import members_of


def to_dict(recipe: Recipe) -> dict[str, Any]:
    return {
        "id": recipe.id,
        "name": recipe.name,
        "servings": recipe.servings,
        "minutes": recipe.minutes,
        "slots": list(recipe.slots),
        "tags": list(recipe.tags),
        "ingredients": [
            {"name": i["name"], "quantity": float(i["quantity"]), "unit": i["unit"], "staple": bool(i.get("staple"))}
            for i in recipe.ingredients
        ],
        "steps": list(recipe.steps),
        "allergens": sorted(all_allergens(recipe)),
    }


def all_allergens(recipe: Recipe) -> set[str]:
    return allergen_rules.recipe_allergens(recipe.allergens, [i["name"] for i in recipe.ingredients])


def list_recipes(session: Session) -> list[Recipe]:
    return list(session.exec(select(Recipe).order_by(Recipe.id)))


def household_allergens(session: Session, household: Household) -> set[str]:
    return {a for m in members_of(session, household) for a in m.allergies}


def member_conflicts(session: Session, household: Household, recipe: Recipe) -> list[tuple[str, str]]:
    members = [(m.name, m.allergies) for m in members_of(session, household)]
    return allergen_rules.conflicts(all_allergens(recipe), members)


def uses_expiring(recipe: Recipe, expiring: set[str]) -> list[str]:
    return sorted({i["name"] for i in recipe.ingredients if not i.get("staple") and i["name"] in expiring})


def search(session: Session, household: Household, today: date, query: str | None,
           max_results: int, exclude: Iterable[str] = ()) -> list[dict[str, Any]]:
    """Recipes without the household's allergens (and without `exclude`, e.g. the guests' allergies)."""
    blocked = household_allergens(session, household) | {a for a in exclude if a in allergen_rules.VOCABULARY}
    expiring = inventory.expiring_names(session, household, today, 3)
    dislikes = {d.lower(): m.name for m in members_of(session, household) for d in m.dislikes}
    words = [w for w in (query or "").lower().split() if len(w) > 1]
    results = []
    for recipe in list_recipes(session):
        if all_allergens(recipe) & blocked:
            continue
        haystack = " ".join([recipe.name.lower(), *recipe.tags, *[i["name"] for i in recipe.ingredients]])
        if words and not any(w in haystack for w in words):
            continue
        ingredient_names = [i["name"] for i in recipe.ingredients if not i.get("staple")]
        disliked_by = sorted({who for d, who in dislikes.items() if any(d in n for n in ingredient_names)})
        results.append({
            "id": recipe.id,
            "name": recipe.name,
            "minutes": recipe.minutes,
            "slots": list(recipe.slots),
            "main_ingredients": ingredient_names[:6],
            "uses_expiring": uses_expiring(recipe, expiring),
            "disliked_by": disliked_by,
        })
    results.sort(key=lambda r: (-len(r["uses_expiring"]), r["id"]))
    return results[: max(1, min(int(max_results), 20))]

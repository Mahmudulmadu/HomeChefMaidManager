from sqlmodel import select

from homechef.allergens import recipe_allergens, scan_text
from homechef.llm.tools import ToolContext, dispatch
from homechef.models import Proposal, Recipe
from homechef.services.common import get_household, today_for


def _ctx(session):
    hh = get_household(session)
    return ToolContext(session=session, household=hh, today=today_for(hh))


def test_keyword_scan():
    assert scan_text("peanut butter") == {"peanut"}
    assert scan_text("Chicken satay") == {"peanut"}
    assert scan_text("groundnut oil") == {"peanut"}
    assert scan_text("egg noodles") == {"egg", "wheat"}
    assert scan_text("eggplant") == set()
    assert scan_text("coconut milk") == set()
    assert scan_text("cheddar cheese") == {"milk"}
    assert scan_text("prawns") == {"shellfish"}
    assert recipe_allergens(["soy"], ["tahini", "rice"]) == {"soy", "sesame"}


def _peanut_recipe(session):
    return session.exec(select(Recipe).where(Recipe.name == "Chicken satay with peanut sauce")).one()


def test_plan_meals_rejects_allergy_conflict(session):
    satay = _peanut_recipe(session)
    before = len(session.exec(select(Proposal)).all())
    out = dispatch(_ctx(session), "plan_meals", {
        "from_date": "2026-12-10", "to_date": "2026-12-10", "notes": None,
        "meals": [{"date": "2026-12-10", "slot": "dinner", "recipe_id": satay.id, "servings": None, "why": "x"}]})
    assert "error" in out
    assert "Chicken satay with peanut sauce" in out["error"] and "Mia" in out["error"]
    assert len(session.exec(select(Proposal)).all()) == before


def test_keyword_only_allergen_is_caught(session):
    sneaky = Recipe(name="Groundnut stew", servings=3, minutes=30, slots=["dinner"], tags=[], steps=["Cook."],
                    allergens=[], ingredients=[{"name": "groundnut paste", "quantity": 50, "unit": "g",
                                                "staple": False}])
    session.add(sneaky)
    session.commit()
    out = dispatch(_ctx(session), "plan_meals", {
        "from_date": "2026-12-11", "to_date": "2026-12-11", "notes": None,
        "meals": [{"date": "2026-12-11", "slot": "dinner", "recipe_id": sneaky.id, "servings": 3, "why": "x"}]})
    assert "Allergy conflict" in out["error"] and "Mia" in out["error"]


def test_search_recipes_filters_household_allergens(session):
    out = dispatch(_ctx(session), "search_recipes", {"query": None, "max_results": 20})
    names = {r["name"] for r in out["recipes"]}
    assert "Chicken satay with peanut sauce" not in names
    assert "Peanut noodle salad" not in names
    assert len(names) == 18
    peanut = dispatch(_ctx(session), "search_recipes", {"query": "peanut", "max_results": 20})
    assert peanut["recipes"] == []


def test_recipes_endpoint_lists_allergens(client):
    recipes = client.get("/api/recipes").json()
    assert len(recipes) == 20
    by_name = {r["name"]: r for r in recipes}
    assert "peanut" in by_name["Peanut noodle salad"]["allergens"]
    assert sum(1 for r in recipes if "peanut" in r["allergens"]) == 2

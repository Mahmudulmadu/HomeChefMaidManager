from sqlmodel import select

from homechef.models import InventoryItem, Recipe
from homechef.services.common import get_household
from homechef.services.meals import grocery_delta, round_quantity


def _clear_inventory(session):
    for item in session.exec(select(InventoryItem)).all():
        session.delete(item)
    session.commit()


def test_round_quantity():
    assert round_quantity(0.2, "pcs") == 1
    assert round_quantity(2.0, "pcs") == 2
    assert round_quantity(271, "g") == 280
    assert round_quantity(270, "ml") == 270
    assert round_quantity(0.4, "g") == 10


def test_delta_scales_subtracts_rounds_and_prices(session):
    hh = get_household(session)
    _clear_inventory(session)
    session.add(InventoryItem(household_id=hh.id, name="chicken breast", quantity=100, unit="g"))
    session.add(InventoryItem(household_id=hh.id, name="onion", quantity=1, unit="pcs"))
    session.add(InventoryItem(household_id=hh.id, name="yogurt", quantity=500, unit="g"))
    session.commit()
    curry = session.exec(select(Recipe).where(Recipe.name == "Chicken and spinach curry")).one()  # serves 4
    lines, total = grocery_delta(session, hh, [(curry, 3)])
    got = {(line["name"], line["unit"]): (line["quantity"], line["est_price_minor"]) for line in lines}
    assert got == {
        ("chicken breast", "g"): (280.0, 308),  # 375 - 100 = 275 -> 280 g x 1.1
        ("spinach", "g"): (150.0, 90),
        ("onion", "pcs"): (1.0, 30),            # 1.5 - 1 = 0.5 -> 1
        ("garlic", "pcs"): (3.0, 30),           # 2.25 -> 3
        ("ginger", "g"): (20.0, 20),            # 15 -> 20
        ("tomato", "pcs"): (2.0, 100),
    }
    assert total == 308 + 90 + 30 + 30 + 20 + 100
    assert not any(line["name"] in ("salt", "vegetable oil", "curry powder") for line in lines)  # staples


def test_delta_normalises_units_and_unknown_price(session):
    hh = get_household(session)
    _clear_inventory(session)
    recipe = Recipe(name="Test bowl", servings=3, minutes=5, slots=["lunch"], tags=[], steps=["Mix."], allergens=[],
                    ingredients=[{"name": "rice", "quantity": 0.5, "unit": "kg", "staple": False},
                                 {"name": "stock", "quantity": 1, "unit": "l", "staple": False},
                                 {"name": "dragon fruit", "quantity": 1, "unit": "pcs", "staple": False},
                                 {"name": "salt", "quantity": 5, "unit": "g", "staple": True}])
    session.add(recipe)
    session.commit()
    lines, total = grocery_delta(session, hh, [(recipe, 3), (recipe, 3)])
    got = {line["name"]: line for line in lines}
    assert got["rice"]["quantity"] == 1000 and got["rice"]["unit"] == "g"
    assert got["rice"]["est_price_minor"] == 300
    assert got["stock"]["unit"] == "ml" and got["stock"]["est_price_minor"] == 250  # unknown price
    assert got["dragon fruit"]["quantity"] == 2 and got["dragon fruit"]["est_price_minor"] == 250
    assert "salt" not in got
    assert total == 300 + 250 + 250

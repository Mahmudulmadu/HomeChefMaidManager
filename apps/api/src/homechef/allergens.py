"""Allergen vocabulary and the allergy check (contract section 4)."""

from __future__ import annotations

import re
from collections.abc import Iterable

VOCABULARY = ["peanut", "tree_nut", "milk", "egg", "wheat", "soy", "fish", "shellfish", "sesame"]

KEYWORDS: dict[str, list[str]] = {
    "peanut": ["peanut", "groundnut", "satay"],
    "tree_nut": ["almond", "cashew", "walnut", "pistachio", "hazelnut", "pecan"],
    "milk": ["milk", "butter", "cheese", "cream", "yogurt", "ghee", "paneer"],
    "egg": ["egg", "mayonnaise"],
    "wheat": ["flour", "bread", "pasta", "noodle", "couscous", "tortilla"],
    "soy": ["soy", "tofu", "edamame"],
    "fish": ["fish", "salmon", "tuna", "anchovy"],
    "shellfish": ["shrimp", "prawn", "crab", "lobster"],
    "sesame": ["sesame", "tahini"],
}

# Plant "milks" and "butters" that are not dairy. Removed before the milk scan only.
_NOT_DAIRY = ["peanut butter", "almond butter", "cashew butter", "cocoa butter", "coconut milk",
              "coconut cream", "almond milk", "oat milk", "soy milk", "rice milk"]

_PATTERNS = {
    allergen: [re.compile(rf"\b{re.escape(word)}(?:s|es)?\b") for word in words]
    for allergen, words in KEYWORDS.items()
}

ALLERGEN_TEXT: dict[str, tuple[str, str]] = {
    "peanut": ("peanuts", "peanuts, peanut butter or peanut oil"),
    "tree_nut": ("tree nuts", "almonds, cashews, walnuts or other tree nuts"),
    "milk": ("milk", "milk, butter, cheese, cream, yogurt or ghee"),
    "egg": ("eggs", "eggs or mayonnaise"),
    "wheat": ("wheat", "flour, bread, pasta, noodles or tortillas"),
    "soy": ("soy", "soy sauce, tofu or edamame"),
    "fish": ("fish", "fish or fish sauce"),
    "shellfish": ("shellfish", "shrimp, prawns, crab or lobster"),
    "sesame": ("sesame", "sesame seeds, sesame oil or tahini"),
}


def scan_text(text: str) -> set[str]:
    """Allergens whose keywords appear in a piece of text (e.g. an ingredient name)."""
    lowered = text.lower()
    found = {a for a, pats in _PATTERNS.items() if a != "milk" and any(p.search(lowered) for p in pats)}
    dairy_text = lowered
    for phrase in _NOT_DAIRY:
        dairy_text = dairy_text.replace(phrase, " ")
    if any(p.search(dairy_text) for p in _PATTERNS["milk"]):
        found.add("milk")
    return found


def recipe_allergens(declared: Iterable[str], ingredient_names: Iterable[str]) -> set[str]:
    """Union of the declared allergens and a keyword scan of the ingredient names."""
    result = {a for a in declared if a in VOCABULARY}
    for name in ingredient_names:
        result |= scan_text(name)
    return result


def conflicts(allergens: set[str], members: Iterable[tuple[str, Iterable[str]]]) -> list[tuple[str, str]]:
    """(member name, allergen) pairs where a member is allergic to one of the allergens."""
    out: list[tuple[str, str]] = []
    for name, member_allergies in members:
        for allergen in member_allergies:
            if allergen in allergens:
                out.append((name, allergen))
    return out


def alert_line(member_name: str, allergen: str) -> str:
    noun, items = ALLERGEN_TEXT.get(allergen, (allergen.replace("_", " "), allergen.replace("_", " ")))
    return f"{member_name} is allergic to {noun}. Do not use {items} in any food for the family."


def guest_alert_line(event_title: str, allergen: str) -> str:
    noun, items = ALLERGEN_TEXT.get(allergen, (allergen.replace("_", " "), allergen.replace("_", " ")))
    return f"A guest at {event_title} is allergic to {noun}. Do not use {items} in any food for the event."

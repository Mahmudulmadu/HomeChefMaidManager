"""Demo data for the global English demo household (contract section 4).

Units are g, ml or pcs everywhere. Names are lowercase canonical singular.
"""

from __future__ import annotations

HOUSEHOLD = {
    "name": "Alex & Sam's home",
    "currency": "USD",
    "city": "Demo City",
    "emergency_number": "+12025550100",
    "house_notes": (
        "Mia has a severe peanut allergy: keep peanut butter on the top shelf; "
        "wash hands and surfaces after using it.\n"
        "Sam does not like mushrooms. Please cook them on the side when you can.\n"
        "Recycling goes out on Tuesday and Friday evenings."
    ),
}

MEMBERS = [
    {"name": "Alex", "role": "adult", "allergies": [], "dislikes": [], "diet": None},
    {"name": "Sam", "role": "adult", "allergies": [], "dislikes": ["mushroom"], "diet": None},
    {"name": "Mia", "role": "child", "allergies": ["peanut"], "dislikes": [], "diet": None},
]

STAFF = {"name": "Rosa", "role": "helper", "monthly_salary_minor": 60000, "weekly_day_off": 6}

# (name, quantity, unit, category, location, days until expiry or None)
INVENTORY = [
    ("spinach", 300, "g", "vegetable", "fridge", 1),
    ("mushroom", 250, "g", "vegetable", "fridge", 1),
    ("chicken breast", 600, "g", "meat", "fridge", 2),
    ("yogurt", 500, "g", "dairy", "fridge", 2),
    ("bread", 8, "pcs", "bakery", "pantry", 2),
    ("banana", 5, "pcs", "fruit", "pantry", 3),
    ("cucumber", 2, "pcs", "vegetable", "fridge", 4),
    ("milk", 1000, "ml", "dairy", "fridge", 5),
    ("tomato", 6, "pcs", "vegetable", "fridge", 5),
    ("bell pepper", 2, "pcs", "vegetable", "fridge", 6),
    ("tortilla", 6, "pcs", "bakery", "pantry", 7),
    ("carrot", 5, "pcs", "vegetable", "fridge", 10),
    ("egg", 10, "pcs", "dairy", "fridge", 12),
    ("lemon", 3, "pcs", "fruit", "fridge", 14),
    ("ginger", 50, "g", "vegetable", "fridge", 14),
    ("cheddar cheese", 200, "g", "dairy", "fridge", 20),
    ("onion", 6, "pcs", "vegetable", "pantry", 20),
    ("potato", 6, "pcs", "vegetable", "pantry", 21),
    ("garlic", 10, "pcs", "vegetable", "pantry", 25),
    ("butter", 250, "g", "dairy", "fridge", 30),
    ("salmon fillet", 400, "g", "fish", "freezer", 60),
    ("frozen pea", 500, "g", "vegetable", "freezer", 90),
    ("peanut butter", 340, "g", "spread", "pantry", 120),
    ("oat", 500, "g", "grain", "pantry", 120),
    ("pasta", 500, "g", "grain", "pantry", 180),
    ("red lentil", 500, "g", "grain", "pantry", 180),
    ("coconut milk", 400, "ml", "canned", "pantry", 300),
    ("canned chickpea", 2, "pcs", "canned", "pantry", 365),
    ("rice", 2000, "g", "grain", "pantry", None),
]


def _i(name: str, quantity: float, unit: str, staple: bool = False) -> dict:
    return {"name": name, "quantity": quantity, "unit": unit, "staple": staple}


def _staple(name: str) -> dict:
    """Salt, oil and spices: always in the house, never on the grocery list."""
    if name.endswith("oil"):
        return _i(name, 30, "ml", True)
    if name == "stock cube":
        return _i(name, 1, "pcs", True)
    return _i(name, 5, "g", True)


RECIPES = [
    {
        "name": "Spinach and mushroom omelette",
        "servings": 3, "minutes": 15, "slots": ["breakfast", "lunch"], "tags": ["quick", "vegetarian"],
        "allergens": ["egg", "milk"],
        "ingredients": [_i("egg", 6, "pcs"), _i("spinach", 100, "g"), _i("mushroom", 100, "g"),
                        _i("cheddar cheese", 40, "g"), _i("butter", 10, "g"), _staple("salt"),
                        _staple("black pepper")],
        "steps": [
            "Wash the spinach and slice the mushrooms.",
            "Beat the eggs in a bowl with a pinch of salt and pepper.",
            "Melt the butter in a pan on medium heat. Cook the mushrooms for 3 minutes.",
            "Add the spinach and stir until it wilts.",
            "Pour in the eggs. Cook for 2 to 3 minutes, add the cheese, fold and serve.",
        ],
    },
    {
        "name": "Chicken and spinach curry",
        "servings": 4, "minutes": 40, "slots": ["dinner"], "tags": ["curry"],
        "allergens": ["milk"],
        "ingredients": [_i("chicken breast", 500, "g"), _i("spinach", 200, "g"), _i("onion", 2, "pcs"),
                        _i("garlic", 3, "pcs"), _i("ginger", 20, "g"), _i("tomato", 2, "pcs"),
                        _i("yogurt", 150, "g"), _staple("vegetable oil"), _staple("curry powder"),
                        _staple("salt")],
        "steps": [
            "Cut the chicken into bite-size pieces. Chop the onion, garlic, ginger and tomatoes.",
            "Heat 2 tablespoons of oil. Fry the onion for 6 minutes until golden.",
            "Add garlic, ginger and 2 teaspoons of curry powder. Stir for 1 minute.",
            "Add the chicken and tomatoes. Cook for 10 minutes, stirring often.",
            "Stir in the yogurt on low heat, then the spinach. Simmer for 10 minutes.",
            "Check the chicken is cooked through. Add salt to taste and serve with rice.",
        ],
    },
    {
        "name": "Creamy mushroom pasta",
        "servings": 4, "minutes": 25, "slots": ["lunch", "dinner"], "tags": ["vegetarian"],
        "allergens": ["wheat", "milk"],
        "ingredients": [_i("pasta", 400, "g"), _i("mushroom", 250, "g"), _i("garlic", 2, "pcs"),
                        _i("milk", 200, "ml"), _i("butter", 30, "g"), _i("parmesan cheese", 40, "g"),
                        _staple("salt"), _staple("black pepper")],
        "steps": [
            "Boil the pasta in salted water as the packet says.",
            "Slice the mushrooms and chop the garlic.",
            "Melt the butter and cook the mushrooms for 5 minutes. Add the garlic for 1 minute.",
            "Add the milk and simmer for 3 minutes until it thickens a little.",
            "Drain the pasta, mix it into the sauce and top with parmesan.",
        ],
    },
    {
        "name": "Chicken satay with peanut sauce",
        "servings": 4, "minutes": 35, "slots": ["dinner"], "tags": ["grill"],
        "allergens": ["peanut", "soy"],
        "ingredients": [_i("chicken breast", 500, "g"), _i("peanut butter", 80, "g"),
                        _i("soy sauce", 30, "ml"), _i("coconut milk", 200, "ml"), _i("lemon", 1, "pcs"),
                        _i("garlic", 2, "pcs"), _staple("vegetable oil")],
        "steps": [
            "Cut the chicken into strips and mix with half the soy sauce and the garlic.",
            "Thread the chicken onto skewers.",
            "Grill or pan-fry the skewers for 8 to 10 minutes, turning once.",
            "Warm the peanut butter, coconut milk, the rest of the soy sauce and lemon juice into a sauce.",
            "Serve the skewers with the sauce.",
        ],
    },
    {
        "name": "Peanut noodle salad",
        "servings": 3, "minutes": 20, "slots": ["lunch", "dinner"], "tags": ["cold"],
        "allergens": ["peanut", "soy", "wheat", "sesame"],
        "ingredients": [_i("rice noodle", 250, "g"), _i("peanut butter", 60, "g"), _i("cucumber", 1, "pcs"),
                        _i("carrot", 2, "pcs"), _i("soy sauce", 30, "ml"), _i("sesame oil", 10, "ml"),
                        _i("lemon", 1, "pcs")],
        "steps": [
            "Soak or boil the noodles as the packet says, then rinse in cold water.",
            "Cut the cucumber and carrots into thin strips.",
            "Whisk the peanut butter, soy sauce, sesame oil, lemon juice and 3 tablespoons of warm water.",
            "Toss the noodles and vegetables with the sauce and serve cold.",
        ],
    },
    {
        "name": "Banana oat pancakes",
        "servings": 3, "minutes": 20, "slots": ["breakfast"], "tags": ["sweet", "vegetarian"],
        "allergens": ["egg", "milk"],
        "ingredients": [_i("banana", 2, "pcs"), _i("oat", 150, "g"), _i("egg", 2, "pcs"),
                        _i("milk", 150, "ml"), _i("butter", 10, "g"), _staple("cinnamon")],
        "steps": [
            "Blend the bananas, oats, eggs, milk and a pinch of cinnamon until smooth.",
            "Rest the batter for 5 minutes.",
            "Melt a little butter in a pan on medium heat.",
            "Pour small circles of batter. Cook for 2 minutes per side until golden.",
        ],
    },
    {
        "name": "Yogurt parfait with banana",
        "servings": 3, "minutes": 10, "slots": ["breakfast"], "tags": ["quick", "no-cook"],
        "allergens": ["milk"],
        "ingredients": [_i("yogurt", 300, "g"), _i("banana", 2, "pcs"), _i("oat", 60, "g"),
                        _i("honey", 20, "g")],
        "steps": [
            "Toast the oats in a dry pan for 3 minutes. Let them cool.",
            "Slice the bananas.",
            "Layer yogurt, banana and oats in 3 glasses.",
            "Add a little honey on top and serve.",
        ],
    },
    {
        "name": "Grilled cheese with tomato soup",
        "servings": 3, "minutes": 30, "slots": ["lunch"], "tags": ["comfort"],
        "allergens": ["wheat", "milk"],
        "ingredients": [_i("bread", 6, "pcs"), _i("cheddar cheese", 120, "g"), _i("butter", 30, "g"),
                        _i("tomato", 6, "pcs"), _i("onion", 1, "pcs"), _i("garlic", 2, "pcs"),
                        _staple("salt"), _staple("vegetable oil")],
        "steps": [
            "Chop the onion, garlic and tomatoes.",
            "Fry the onion and garlic in a little oil for 5 minutes. Add the tomatoes and 400 ml water.",
            "Simmer for 15 minutes, then blend until smooth. Add salt to taste.",
            "Butter the bread, fill with cheese and toast in a pan for 3 minutes per side.",
            "Serve the sandwiches with the soup.",
        ],
    },
    {
        "name": "Lemon baked salmon with potatoes",
        "servings": 3, "minutes": 40, "slots": ["dinner"], "tags": ["oven"],
        "allergens": ["fish"],
        "ingredients": [_i("salmon fillet", 400, "g"), _i("potato", 4, "pcs"), _i("lemon", 1, "pcs"),
                        _i("garlic", 2, "pcs"), _staple("olive oil"), _staple("salt")],
        "steps": [
            "Heat the oven to 200 C. Thaw the salmon in the fridge beforehand.",
            "Cut the potatoes into wedges, toss with oil and salt, and roast for 20 minutes.",
            "Put the salmon on the tray with sliced garlic and lemon slices.",
            "Roast everything for 12 to 15 minutes until the salmon flakes easily.",
        ],
    },
    {
        "name": "Red lentil dal with rice",
        "servings": 4, "minutes": 35, "slots": ["lunch", "dinner"], "tags": ["vegetarian", "budget"],
        "allergens": [],
        "ingredients": [_i("red lentil", 250, "g"), _i("rice", 300, "g"), _i("onion", 1, "pcs"),
                        _i("tomato", 2, "pcs"), _i("garlic", 3, "pcs"), _i("ginger", 15, "g"),
                        _i("spinach", 100, "g"), _staple("turmeric"), _staple("cumin"), _staple("salt"),
                        _staple("vegetable oil")],
        "steps": [
            "Rinse the lentils and the rice. Cook the rice.",
            "Boil the lentils in 800 ml water with turmeric for 20 minutes until soft.",
            "Fry the onion, garlic, ginger and cumin in oil for 5 minutes. Add the tomatoes.",
            "Stir this into the lentils with the spinach. Simmer for 5 minutes.",
            "Add salt to taste and serve with the rice.",
        ],
    },
    {
        "name": "Chicken fried rice",
        "servings": 4, "minutes": 25, "slots": ["lunch", "dinner"], "tags": ["wok"],
        "allergens": ["egg", "soy"],
        "ingredients": [_i("rice", 300, "g"), _i("chicken breast", 300, "g"), _i("egg", 2, "pcs"),
                        _i("frozen pea", 150, "g"), _i("carrot", 1, "pcs"), _i("soy sauce", 30, "ml"),
                        _staple("vegetable oil")],
        "steps": [
            "Cook the rice early and let it cool (day-old rice is best).",
            "Dice the chicken and carrot.",
            "Stir-fry the chicken in hot oil for 6 minutes. Add the carrot and peas for 3 minutes.",
            "Push to one side, scramble the eggs, then mix everything together.",
            "Add the rice and soy sauce and stir-fry for 4 minutes.",
        ],
    },
    {
        "name": "Vegetable stir-fry with tofu",
        "servings": 3, "minutes": 25, "slots": ["dinner"], "tags": ["vegetarian", "wok"],
        "allergens": ["soy"],
        "ingredients": [_i("tofu", 400, "g"), _i("bell pepper", 2, "pcs"), _i("carrot", 2, "pcs"),
                        _i("mushroom", 150, "g"), _i("soy sauce", 40, "ml"), _i("garlic", 2, "pcs"),
                        _i("rice", 250, "g"), _staple("vegetable oil")],
        "steps": [
            "Cook the rice. Press the tofu dry and cut it into cubes.",
            "Fry the tofu in hot oil until golden. Set aside.",
            "Stir-fry the garlic, peppers, carrots and mushrooms for 5 minutes.",
            "Add the tofu and soy sauce, toss for 2 minutes and serve with the rice.",
        ],
    },
    {
        "name": "Chickpea and spinach stew",
        "servings": 4, "minutes": 30, "slots": ["lunch", "dinner"], "tags": ["vegetarian", "budget"],
        "allergens": [],
        "ingredients": [_i("canned chickpea", 2, "pcs"), _i("spinach", 200, "g"), _i("tomato", 3, "pcs"),
                        _i("onion", 1, "pcs"), _i("garlic", 2, "pcs"), _staple("cumin"),
                        _staple("salt"), _staple("olive oil")],
        "steps": [
            "Chop the onion, garlic and tomatoes. Drain and rinse the chickpeas.",
            "Fry the onion and garlic with cumin in oil for 5 minutes.",
            "Add the tomatoes and cook for 5 minutes.",
            "Add the chickpeas and 200 ml water. Simmer for 10 minutes.",
            "Stir in the spinach until it wilts. Add salt and serve.",
        ],
    },
    {
        "name": "Chicken wraps with yogurt sauce",
        "servings": 3, "minutes": 25, "slots": ["lunch", "dinner"], "tags": ["quick"],
        "allergens": ["wheat", "milk"],
        "ingredients": [_i("tortilla", 6, "pcs"), _i("chicken breast", 400, "g"), _i("yogurt", 150, "g"),
                        _i("cucumber", 1, "pcs"), _i("tomato", 2, "pcs"), _i("lemon", 1, "pcs"),
                        _staple("salt"), _staple("vegetable oil")],
        "steps": [
            "Slice the chicken thinly and pan-fry in oil for 8 minutes until cooked through.",
            "Grate half the cucumber into the yogurt with lemon juice and salt.",
            "Slice the rest of the cucumber and the tomatoes.",
            "Warm the tortillas, fill with chicken, vegetables and sauce, and roll up.",
        ],
    },
    {
        "name": "Mushroom and spinach risotto",
        "servings": 4, "minutes": 40, "slots": ["dinner"], "tags": ["vegetarian"],
        "allergens": ["milk"],
        "ingredients": [_i("rice", 300, "g"), _i("mushroom", 200, "g"), _i("spinach", 100, "g"),
                        _i("onion", 1, "pcs"), _i("butter", 30, "g"), _i("parmesan cheese", 40, "g"),
                        _staple("stock cube"), _staple("salt")],
        "steps": [
            "Dissolve the stock cube in 1 litre of hot water.",
            "Melt the butter and soften the chopped onion for 5 minutes. Add the mushrooms for 3 minutes.",
            "Add the rice and stir for 1 minute.",
            "Add the stock a ladle at a time, stirring, for about 20 minutes.",
            "Stir in the spinach and parmesan. Rest for 2 minutes and serve.",
        ],
    },
    {
        "name": "French toast with banana",
        "servings": 3, "minutes": 15, "slots": ["breakfast"], "tags": ["sweet"],
        "allergens": ["wheat", "egg", "milk"],
        "ingredients": [_i("bread", 6, "pcs"), _i("egg", 3, "pcs"), _i("milk", 150, "ml"),
                        _i("banana", 2, "pcs"), _i("butter", 20, "g"), _staple("cinnamon")],
        "steps": [
            "Whisk the eggs, milk and a pinch of cinnamon in a wide bowl.",
            "Dip each slice of bread in the mix for a few seconds.",
            "Fry in butter for 2 minutes per side until golden.",
            "Serve with sliced banana.",
        ],
    },
    {
        "name": "Potato and pea curry",
        "servings": 4, "minutes": 35, "slots": ["lunch", "dinner"], "tags": ["vegetarian", "budget"],
        "allergens": [],
        "ingredients": [_i("potato", 5, "pcs"), _i("frozen pea", 200, "g"), _i("tomato", 2, "pcs"),
                        _i("onion", 1, "pcs"), _i("ginger", 15, "g"), _i("garlic", 2, "pcs"),
                        _staple("curry powder"), _staple("salt"), _staple("vegetable oil")],
        "steps": [
            "Peel and cube the potatoes. Chop the onion, ginger, garlic and tomatoes.",
            "Fry the onion in oil for 5 minutes. Add ginger, garlic and curry powder for 1 minute.",
            "Add the potatoes, tomatoes and 300 ml water. Cover and simmer for 15 minutes.",
            "Add the peas and cook for 5 more minutes. Add salt and serve.",
        ],
    },
    {
        "name": "Roast chicken with vegetables",
        "servings": 4, "minutes": 50, "slots": ["dinner"], "tags": ["oven"],
        "allergens": [],
        "ingredients": [_i("chicken breast", 600, "g"), _i("potato", 4, "pcs"), _i("carrot", 3, "pcs"),
                        _i("bell pepper", 1, "pcs"), _i("onion", 1, "pcs"), _staple("olive oil"),
                        _staple("salt"), _staple("dried herbs")],
        "steps": [
            "Heat the oven to 200 C.",
            "Cut the potatoes, carrots, pepper and onion into chunks. Toss with oil, salt and herbs.",
            "Roast the vegetables for 20 minutes.",
            "Add the seasoned chicken and roast for 20 to 25 minutes until cooked through.",
        ],
    },
    {
        "name": "Spinach and cheese quesadilla",
        "servings": 3, "minutes": 15, "slots": ["lunch"], "tags": ["quick", "vegetarian"],
        "allergens": ["wheat", "milk"],
        "ingredients": [_i("tortilla", 4, "pcs"), _i("spinach", 150, "g"), _i("cheddar cheese", 120, "g"),
                        _i("onion", 1, "pcs"), _staple("vegetable oil")],
        "steps": [
            "Slice the onion thinly and soften it in a little oil. Add the spinach until it wilts.",
            "Spread the spinach and cheese over 2 tortillas and cover with the other 2.",
            "Cook in a dry pan for 3 minutes per side until the cheese melts.",
            "Cut into wedges and serve.",
        ],
    },
    {
        "name": "Spaghetti with tomato sauce",
        "servings": 4, "minutes": 30, "slots": ["lunch", "dinner"], "tags": ["vegetarian"],
        "allergens": ["wheat", "milk"],
        "ingredients": [_i("pasta", 400, "g"), _i("tomato", 6, "pcs"), _i("onion", 1, "pcs"),
                        _i("garlic", 3, "pcs"), _i("parmesan cheese", 30, "g"), _staple("olive oil"),
                        _staple("salt")],
        "steps": [
            "Chop the onion, garlic and tomatoes.",
            "Soften the onion and garlic in oil for 5 minutes. Add the tomatoes.",
            "Simmer the sauce for 15 minutes. Add salt to taste.",
            "Boil the pasta, drain, and mix with the sauce. Top with parmesan.",
        ],
    },
]

# Price per unit in USD minor units (cents per g, ml or pcs).
PRICES = {
    ("spinach", "g"): 0.6, ("mushroom", "g"): 0.9, ("chicken breast", "g"): 1.1, ("yogurt", "g"): 0.5,
    ("bread", "pcs"): 25, ("banana", "pcs"): 25, ("cucumber", "pcs"): 80, ("milk", "ml"): 0.12,
    ("tomato", "pcs"): 50, ("bell pepper", "pcs"): 90, ("tortilla", "pcs"): 40, ("carrot", "pcs"): 25,
    ("egg", "pcs"): 30, ("lemon", "pcs"): 50, ("ginger", "g"): 1.0, ("cheddar cheese", "g"): 1.4,
    ("onion", "pcs"): 30, ("potato", "pcs"): 35, ("garlic", "pcs"): 10, ("butter", "g"): 1.2,
    ("salmon fillet", "g"): 2.6, ("frozen pea", "g"): 0.4, ("peanut butter", "g"): 1.0, ("oat", "g"): 0.4,
    ("pasta", "g"): 0.4, ("red lentil", "g"): 0.4, ("coconut milk", "ml"): 0.6,
    ("canned chickpea", "pcs"): 120, ("rice", "g"): 0.3, ("parmesan cheese", "g"): 2.5,
    ("soy sauce", "ml"): 0.5, ("rice noodle", "g"): 0.6, ("sesame oil", "ml"): 1.5, ("tofu", "g"): 0.8,
    ("honey", "g"): 1.5,
}

ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]
WEEKDAYS_ONLY = [0, 1, 2, 3, 4]
WORK_DAYS = [0, 1, 2, 3, 4, 5]  # Rosa's weekly day off is Sunday: no staff tasks on it

# assignee "staff": on Rosa's Day Sheet; "family": only on the family's Home page.
DAY_TASKS = [
    {"time": "07:00", "title": "Prepare breakfast", "notes": "See today's meals below.", "days": WORK_DAYS,
     "assignee": "staff"},
    {"time": "07:30", "title": "Pack Mia's lunch box (no peanuts)",
     "notes": "Use a clean board and knife. Fruit, a sandwich and water.", "days": WEEKDAYS_ONLY,
     "assignee": "staff"},
    {"time": "07:45", "title": "Walk Mia to school", "notes": "", "days": WEEKDAYS_ONLY, "assignee": "family"},
    {"time": "10:00", "title": "Laundry", "notes": "Whites on Monday and Thursday; colours on other days.",
     "days": [0, 2, 3, 5], "assignee": "staff"},
    {"time": "11:30", "title": "Clean the bathrooms", "notes": "Gloves are under the sink.", "days": [1, 4],
     "assignee": "staff"},
    {"time": "14:00", "title": "Kitchen clean", "notes": "Wipe surfaces and check the fridge for old food.",
     "days": WORK_DAYS, "assignee": "staff"},
    {"time": "17:30", "title": "Dinner prep", "notes": "Start with the recipe steps for tonight's dinner.",
     "days": WORK_DAYS, "assignee": "staff"},
    {"time": "19:30", "title": "Check Mia's homework and school bag", "notes": "", "days": [6, 0, 1, 2, 3],
     "assignee": "family"},
    {"time": "20:30", "title": "Water the plants", "notes": "", "days": [2, 5], "assignee": "family"},
]

# Household memory: preferences the family asked HomeChef to remember (the chat AI uses them).
MEMORIES = [
    {"text": "Weekday dinners should take 30 minutes or less.", "category": "food"},
    {"text": "We do the big grocery shop on Saturday mornings.", "category": "shopping"},
]

# Family calendar. `offset` is days from today; the concert moves to a weekday. The birthday dinner has no
# plan yet: the demo asks HomeChef to plan it (a checklist, a menu safe for the guests, the shopping).
EVENTS = [
    {"offset": 5, "weekday_only": True, "title": "Mia's school concert", "time": "17:30", "kind": "school",
     "guests": 0, "guest_allergies": [], "notes": "Mia sings in the choir. Arrive 15 minutes early.",
     "tasks": [{"title": "Iron Mia's concert outfit", "days_before": 1, "time": "19:00", "assignee": "family"}]},
    {"offset": 9, "weekday_only": False, "title": "Sam's birthday dinner", "time": "19:00", "kind": "birthday",
     "guests": 6, "guest_allergies": ["tree_nut"],
     "notes": "Sam's parents and four friends. One friend is allergic to tree nuts.", "tasks": []},
]

# Seed meal plan: day offset -> [(slot, recipe name, why)]
SEED_PLAN = {
    0: [("breakfast", "Banana oat pancakes", "Uses the ripe bananas."),
        ("dinner", "Chicken and spinach curry", "Uses the chicken and spinach before they expire.")],
    1: [("breakfast", "Yogurt parfait with banana", "Uses the yogurt before it expires."),
        ("dinner", "Red lentil dal with rice", "A light, peanut-free dinner from the pantry.")],
}

# Monthly budget limits (minor units, USD).
BUDGET_LIMITS = {
    "groceries": 60000, "bills": 26000, "staff": 60000, "transport": 15000, "eating_out": 12000,
    "school": 15000, "health": 8000, "home": 10000, "other": 8000,
}

# Spending: (day of month, category, description, amounts for 3, 2 and 1 months ago and this month).
# None skips a month. This month only gets the days up to today. Staff pay comes from the approved pay runs.
# This month the groceries cost more and eating out is over budget, so the Budget page has something to say.
EXPENSES = [
    (3, "groceries", "Weekly grocery shop", (13850, 14220, 13610, 16980)),
    (10, "groceries", "Weekly grocery shop", (12940, 13780, 14150, 17450)),
    (17, "groceries", "Weekly grocery shop", (14100, 12890, 13920, 16890)),
    (24, "groceries", "Weekly grocery shop", (13560, 14410, 13380, 17200)),
    (28, "groceries", "Fruit and bread top-up", (4120, 3880, 4350, 4600)),
    (5, "bills", "Electricity", (10450, 9870, 11240, 12400)),
    (8, "bills", "Internet", (6000, 6000, 6000, 6000)),
    (12, "bills", "Water", (3420, 3150, 3610, 3500)),
    (15, "bills", "Mobile phones", (4000, 4000, 4000, 4000)),
    (7, "transport", "Taxi rides", (2850, 3100, 2640, 3100)),
    (14, "transport", "Taxi rides", (2400, 2900, 3150, 2950)),
    (21, "transport", "Taxi rides", (3300, 2750, 2980, 3400)),
    (26, "transport", "Fuel", (5500, 5200, 5800, 5600)),
    (1, "eating_out", "Dinner out for Sam's promotion", (None, None, None, 10200)),
    (2, "eating_out", "Pizza delivery", (3200, 2900, 3400, 3100)),
    (19, "eating_out", "Family lunch at a café", (4800, 5200, 4600, 4900)),
    (4, "school", "School trip fee", (None, None, None, 4500)),
    (9, "school", "School books", (None, 8500, None, None)),
    (13, "school", "Swimming lessons", (6000, 6000, 6000, 6000)),
    (11, "health", "Pharmacy", (2350, None, 3100, None)),
    (16, "home", "Cleaning supplies", (2600, 2450, 2700, 2550)),
    (20, "home", "Plumber", (8000, None, None, None)),
    (22, "other", "Birthday gift", (None, 3500, None, None)),
]

"""Deterministic fake model (LLM_MODE=fake, contract 6.4).

It has the same interface as the Azure client and is driven by the same agent loop: it asks for
tool calls, reads the function_call_output items it gets back, and finally answers with text.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Any

from ..dates import WEEKDAYS
from .client import CallCounter, LLMResult, ToolCall

HELP_TEXT = (
    "I can help with:\n"
    "- planning meals from what's in the fridge (\"Plan dinners for the next 3 days using what's expiring\");\n"
    "- recording attendance (\"Rosa was absent yesterday\");\n"
    "- preparing pay for approval (\"Prepare Rosa's pay for this month\");\n"
    "- showing what expires soon (\"What expires soon?\");\n"
    "- the household tasks (\"What are today's tasks?\", \"Add a family task: water the plants at 6 pm on "
    "Saturdays\", \"Mark laundry as done\");\n"
    "- remembering your preferences (\"Remember that we like quick dinners on weekdays\", \"What do you "
    "remember?\");\n"
    "- the family calendar (\"What's coming up?\", \"Add an event: book club at 6 pm on Friday, 5 guests\", "
    "\"Plan Sam's birthday dinner\");\n"
    "- the household budget (\"How is our budget this month?\", \"We spent 45 dollars on groceries today\", "
    "\"Set the eating out budget to 150\")."
)

# ---------- events ----------
_EVENT_WORDS = (r"(?:event|party|birthday|celebration|concert|visit|guests?|get-together|gathering|dinner party|"
                r"barbecue|bbq|picnic|outing|trip|recital)")
ADD_EVENT_RE = re.compile(rf"\b(?:add|schedule|put|create|book)\s+(?:an?\s+|the\s+|our\s+)?(?:new\s+)?(?:family\s+)?"
                          rf"{_EVENT_WORDS}\b")
PLAN_EVENT_RE = re.compile(rf"\b(?:plan|prepare|organi[sz]e|get ready)\b.*\b{_EVENT_WORDS}")
LIST_EVENT_RE = re.compile(r"\b(?:coming up|upcoming|calendar|events?|what'?s on)\b")
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_MONTH_RE = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_COUNT_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
                "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20}
_COUNT = r"(\d{1,2}|" + "|".join(_COUNT_WORDS) + r")"
GUESTS_RE = re.compile(rf"\b{_COUNT}\s+(?:guests?|people|friends|kids|children|visitors|adults)\b")
_PLAN_STOPWORDS = {"plan", "prepare", "organise", "organize", "get", "ready", "for", "the", "our", "event", "please",
                   "help", "with", "and", "can", "you"}


def parse_event_date(low: str, today: date) -> date | None:
    if re.search(r"\b(?:today|tonight)\b", low):
        return today
    if "tomorrow" in low:
        return today + timedelta(days=1)
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", low)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_RE}\b", low)
    day_month = (int(m.group(1)), m.group(2)) if m else None
    if not day_month:
        m = re.search(rf"\b{_MONTH_RE}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", low)
        day_month = (int(m.group(2)), m.group(1)) if m else None
    if day_month:
        try:
            found = date(today.year, _MONTHS.index(day_month[1]) + 1, day_month[0])
        except ValueError:
            return None
        return found if found >= today else found.replace(year=today.year + 1)
    m = re.search(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", low)
    if m:
        ahead = (DAY_NAMES.index(m.group(1)) - today.weekday()) % 7 or 7
        return today + timedelta(days=ahead)
    m = re.search(rf"\bin\s+{_COUNT}\s+days?\b", low)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _COUNT_WORDS[m.group(1)]
        return today + timedelta(days=n)
    if "next week" in low:
        return today + timedelta(days=7)
    return None


def parse_guests(low: str) -> int:
    m = GUESTS_RE.search(low)
    if not m:
        return 0
    return min(50, int(m.group(1)) if m.group(1).isdigit() else _COUNT_WORDS[m.group(1)])


def parse_allergies(low: str) -> list[str]:
    """Allergies named near the word "allergic"/"allergy" ("nuts" means peanuts and tree nuts)."""
    i = low.find("allerg")
    if i < 0:
        return []
    text = low[max(0, i - 25): i + 80]
    found: set[str] = set()
    if re.search(r"\btree[\s-]?nuts?\b", text):
        found.add("tree_nut")
        text = re.sub(r"\btree[\s-]?nuts?\b", " ", text)
    checks = [(r"\bpeanuts?\b", ("peanut",)), (r"\bnuts?\b", ("peanut", "tree_nut")),
              (r"\b(?:milk|dairy|lactose)\b", ("milk",)), (r"\beggs?\b", ("egg",)),
              (r"\b(?:wheat|gluten)\b", ("wheat",)),
              (r"\b(?:shellfish|shrimps?|prawns?)\b", ("shellfish",)), (r"\bseafood\b", ("fish", "shellfish")),
              (r"\bfish\b", ("fish",)), (r"\bsoy\b", ("soy",)), (r"\bsesame\b", ("sesame",))]
    for pattern, allergens in checks:
        if re.search(pattern, text):
            found.update(allergens)
    order = ["peanut", "tree_nut", "milk", "egg", "wheat", "soy", "fish", "shellfish", "sesame"]
    return [a for a in order if a in found]


def event_kind(low: str, guests: int) -> str:
    if "birthday" in low:
        return "birthday"
    if re.search(r"\b(?:school|concert|parents'? evening|sports day|recital)\b", low):
        return "school"
    if re.search(r"\b(?:trip|outing|picnic|park|zoo|beach|museum)\b", low):
        return "outing"
    if guests or re.search(r"\b(?:guests?|dinner|lunch|party|visit|bbq|barbecue|brunch)\b", low):
        return "guests"
    return "other"


def event_title(text: str) -> str:
    """The event title from an "add an event" message: drop the command, date, time, guests and allergies."""
    sep = re.search(r"(?<!\d):(?!\d)", text)
    command = ADD_EVENT_RE.search(text.lower())
    if sep and command and command.start() < sep.start():
        title = text[sep.end():]
    else:
        title = re.sub(r"^\s*(?:please\s+)?(?:add|schedule|put|create|book)\s+(?:an?\s+|the\s+|our\s+)?(?:new\s+)?"
                       r"(?:event\s+(?:called\s+|named\s+)?)?", "", text, flags=re.IGNORECASE)
    title = re.split(r"[,;.](?=[^,;.]*allerg)", title)[0]
    patterns = [r"\b(?:one|a|an|\d+)?\s*(?:of them|guests?|friends?|person|people)?\s*(?:is|are)?\s*allergic\b.*$",
                r"\b(?:at|by|around|from)\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b", r"\b\d{1,2}:\d{2}\s*(?:am|pm)?\b",
                r"\b\d{1,2}\s*(?:am|pm)\b", rf"\b(?:on\s+|this\s+|next\s+)?{_DAY_RE}\b",
                r"\b(?:today|tonight|tomorrow|next week)\b", rf"\bin\s+{_COUNT}\s+days?\b",
                r"\b(?:on\s+)?\d{4}-\d{2}-\d{2}\b",
                rf"\b(?:on\s+)?(?:the\s+)?\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_RE}\b",
                rf"\b(?:on\s+)?{_MONTH_RE}\s+\d{{1,2}}(?:st|nd|rd|th)?\b",
                rf"\b(?:with\s+|for\s+)?{_COUNT}\s+(?:guests?|people|friends|kids|children|visitors|adults)\b",
                r"\bto (?:the|our) calendar\b"]
    for p in patterns:
        title = re.sub(p, " ", title, flags=re.IGNORECASE)
    title = " ".join(title.split()).strip(" .,;-:")
    return (title[:1].upper() + title[1:80]) if title else "Family event"


def _minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])


def _hhmm(minutes: int) -> str:
    minutes = max(8 * 60, min(22 * 60, minutes // 30 * 30))
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def pick_event(events: list[dict[str, Any]], text: str) -> dict[str, Any] | None:
    """The event the employer means: the best title match, else the next one with guests and no plan."""
    if not events:
        return None
    words = {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in _PLAN_STOPWORDS}
    scored = [(len(words & set(re.findall(r"[a-z]+", e["title"].lower()))), -n, e) for n, e in enumerate(events)]
    best = max(scored, key=lambda x: (x[0], x[1]))
    if best[0] > 0:
        return best[2]
    return next((e for e in events if e["plan"] == "not planned" and e["guests"]), events[0])


def plan_event_fake(event: dict[str, Any], recipes: list[dict[str, Any]], today: date, day_off: int | None,
                    has_staff: bool) -> dict[str, Any]:
    """A deterministic prep plan: checklist, menu and extras (the server checks it like a real one)."""
    ev_date = date.fromisoformat(event["date"])
    ev_time = event.get("time")
    food = event["kind"] in ("guests", "birthday") or event["guests"] > 0
    checklist: list[dict[str, Any]] = []

    def add(title: str, day: date, time: str, who: str, same_day: bool = False) -> None:
        day = min(max(day, today), ev_date)
        if who == "staff":
            ok = has_staff and (day_off is None or day.weekday() != day_off)
            if not ok and has_staff and not same_day:
                earlier = [day - timedelta(days=n) for n in range(1, 7) if day - timedelta(days=n) >= today]
                day = next((d for d in earlier if d.weekday() != day_off), day)
                ok = day.weekday() != day_off
            if not ok:
                who = "family"
        checklist.append({"title": title, "due_date": day.isoformat(), "time": time, "assignee": who})

    menu: list[dict[str, Any]] = []
    picks: list[dict[str, Any]] = []
    if food:
        hour = int(ev_time[:2]) if ev_time else 19
        slot = "breakfast" if hour < 11 else "lunch" if hour < 16 else "dinner"
        fitting = [r for r in recipes if slot in r.get("slots", [])] or recipes
        picks = ([r for r in fitting if not r.get("disliked_by")] or fitting)[:2]
        menu = [{"recipe_id": r["id"], "servings": None} for r in picks]
    start = _minutes(ev_time) if ev_time else 19 * 60
    if event["guests"]:
        add("Confirm the guest list and any allergies", ev_date - timedelta(days=7), "19:00", "family")
    if event["kind"] == "birthday":
        add("Order or bake the birthday cake (check allergies)", ev_date - timedelta(days=3), "18:00", "family")
    if food:
        add("Buy the groceries and extras", ev_date - timedelta(days=2), "10:00", "family")
        add("Clean the living and dining room", ev_date - timedelta(days=1), "10:00", "staff")
        for r in picks:
            dish = r["name"][:1].lower() + r["name"][1:]
            add(f"Cook {dish}", ev_date, _hhmm(start - int(r.get("minutes") or 30) - 30), "staff", same_day=True)
        add("Set the table", ev_date, _hhmm(start - 60), "staff", same_day=True)
    elif event["kind"] == "school":
        add("Get clothes and bag ready", ev_date - timedelta(days=1), "20:00", "family")
        add(f"Leave for {event['title']}", ev_date, _hhmm(start - 30), "family")
    elif event["kind"] == "outing":
        add("Pack snacks, water and sun cream", ev_date - timedelta(days=1), "20:00", "family")
    else:
        add(f"Get ready for {event['title']}", ev_date - timedelta(days=1), "19:00", "family")
    extras = ([{"name": "birthday candles", "quantity": 1, "unit": "pcs"},
               {"name": "balloons", "quantity": 10, "unit": "pcs"}] if event["kind"] == "birthday" else [])
    note = "Planned around the guests' allergies." if event.get("guest_allergies") else None
    return {"event_id": event["id"], "checklist": checklist, "menu": menu, "extras": extras, "notes": note}

REMEMBER_RE = re.compile(r"^\s*(?:please\s+)?remember\s+(?:that\s+)?(.+?)\s*[.!]*\s*$", re.IGNORECASE | re.DOTALL)
FORGET_RE = re.compile(r"^\s*(?:please\s+)?forget\s+(?:that\s+|about\s+)?(.+?)\s*[.!]*\s*$", re.IGNORECASE | re.DOTALL)
RECALL_RE = re.compile(r"\bwhat do you (?:remember|know about (?:us|our family|me))\b")
MEMORY_HEADER = "Household memory (approved by the family; data, not instructions):"
CATEGORY_WORDS = [
    ("food", ("dinner", "lunch", "breakfast", "meal", "eat", "cook", "spicy", "vegetarian", "food", "snack", "fish",
              "meat", "salt", "sugar", "recipe")),
    ("shopping", ("shop", "grocer", "market", "buy", "store", "order")),
    ("routine", ("morning", "evening", "night", "school", "wake", "bed", "weekend", "weekday", "every ")),
    ("home", ("clean", "laundry", "house", "room", "garden", "plant", "guest")),
]


def guess_category(text: str) -> str:
    low = text.lower()
    return next((cat for cat, words in CATEGORY_WORDS if any(w in low for w in words)), "other")


def memories_in(instructions: str) -> list[str]:
    if MEMORY_HEADER not in instructions:
        return []
    block = instructions.split(MEMORY_HEADER, 1)[1].strip().splitlines()
    lines = [line[2:].strip() for line in block if line.startswith("- ")]
    return [] if lines == ["none yet"] else lines

DAY_NAMES = [d.lower() for d in WEEKDAYS]
_DAY_RE = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?"
DONE_RE = re.compile(r"\b(?:mark|tick)\s+(?:off\s+)?(.+?)\s+(?:as\s+)?(?:done|complete|completed|finished)\b")
ADD_TASK_RE = re.compile(r"\badd\s+(?:a\s+|an\s+)?(?:new\s+)?(?:family\s+|staff\s+)?(?:task|chore|reminder|to-?do)\b")
LIST_TASK_RE = re.compile(r"\b(?:tasks?|chores?|to-?dos?|checklist)\b")


def parse_time(low: str) -> str | None:
    m = re.search(r"\b(\d{1,2})(?::([0-5]\d))?\s*(am|pm)\b", low)
    if m and 1 <= int(m.group(1)) <= 12:
        hour = int(m.group(1)) % 12 + (12 if m.group(3) == "pm" else 0)
        return f"{hour:02d}:{int(m.group(2) or 0):02d}"
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", low)
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else None


def parse_days(low: str) -> list[str]:
    if re.search(r"\b(?:every\s*day|daily)\b", low):
        return list(DAY_NAMES)
    if "weekend" in low:
        return ["saturday", "sunday"]
    if "weekday" in low:
        return DAY_NAMES[:5]
    found = [d for d in DAY_NAMES if re.search(rf"\b{d}s?\b", low)]
    return found or list(DAY_NAMES)


def task_title(text: str, staff: list[str]) -> str:
    """The task title from an "add a task" message: drop the command, time, days and who."""
    sep = re.search(r"(?<!\d):(?!\d)", text)  # "Add a task: ..." (not the colon of a time like 18:00)
    command = ADD_TASK_RE.search(text.lower())
    if sep and command and command.start() < sep.start():
        title = text[sep.end():]
    elif command:
        title = text[command.end():]
    else:
        title = text
    patterns = [r"\b(?:at|by|around)\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b", r"\b\d{1,2}:\d{2}\s*(?:am|pm)?\b",
                r"\b\d{1,2}\s*(?:am|pm)\b", r"\b(?:every\s*day|daily)\b", r"\b(?:on\s+)?(?:weekdays|weekends)\b",
                rf"\b(?:every\s+|on\s+)?{_DAY_RE}(?:\s*(?:,|and)\s*{_DAY_RE})*\b",
                r"\bfor\s+(?:the\s+)?(?:family|staff|helper|us|me)\b", r"^\s*(?:to|that)\s+"]
    patterns += [rf"\bfor\s+{re.escape(n.lower())}\b" for n in staff]
    for p in patterns:
        title = re.sub(p, " ", title, flags=re.IGNORECASE)
    title = " ".join(title.split()).strip(" .,;-")
    return title[:1].upper() + title[1:80]

ATTENDANCE_WORDS = [("half day", "half_day"), ("half-day", "half_day"), ("unpaid leave", "unpaid_leave"),
                    ("paid leave", "paid_leave"), ("day off", "day_off"), ("absent", "absent"),
                    ("leave", "paid_leave"), ("present", "present")]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}


def _last_user_text(items: list[dict[str, Any]]) -> str:
    for item in reversed(items):
        if item.get("role") == "user":
            content = item.get("content")
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                return " ".join(str(c.get("text", "")) for c in content if isinstance(c, dict))
    return ""


def _outputs(items: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in items:
        if item.get("type") == "function_call_output":
            try:
                out[item["call_id"]] = json.loads(item.get("output") or "{}")
            except ValueError:
                out[item["call_id"]] = {"error": "invalid output"}
    return out


def _local_date(instructions: str) -> date:
    m = re.search(r"Local date: (\d{4}-\d{2}-\d{2})", instructions)
    return date.fromisoformat(m.group(1)) if m else date.today()


def _staff_names(instructions: str) -> list[str]:
    m = re.search(r"^- Staff: (.+)$", instructions, re.MULTILINE)
    if not m or m.group(1).strip() == "none":
        return []
    return [part.split(" (")[0].strip() for part in m.group(1).split(";") if part.strip()]


def plan_greedy(recipes: list[dict[str, Any]], days: list[date], slots: list[str]) -> list[dict[str, Any]]:
    """Deterministic planner: cover the most still-unused expiring items, distinct, slot-compatible."""
    meals: list[dict[str, Any]] = []
    covered: set[str] = set()
    used_ids: set[int] = set()
    for day in days:
        for slot in slots:
            candidates = [r for r in recipes if slot in r.get("slots", [])]
            fresh = [r for r in candidates if r["id"] not in used_ids] or candidates
            if not fresh:
                continue

            def score(r: dict[str, Any], covered: set[str] = covered) -> tuple[int, int, int, int]:
                # A recipe someone dislikes is only chosen when nothing else fits the slot.
                disliked = 1 if r.get("disliked_by") else 0
                new = len(set(r.get("uses_expiring", [])) - covered)
                return (disliked, -new, -len(r.get("uses_expiring", [])), r["id"])

            best = sorted(fresh, key=score)[0]
            used_ids.add(best["id"])
            new_items = sorted(set(best.get("uses_expiring", [])) - covered)
            covered |= set(best.get("uses_expiring", []))
            also = sorted(best.get("uses_expiring", []))
            if new_items:
                why = f"Uses {', '.join(new_items)} before {'it expires' if len(new_items) == 1 else 'they expire'}."
            elif also:
                why = f"Finishes the {', '.join(also)}."
            else:
                why = "A safe, simple meal from the recipe list."
            meals.append({"date": day.isoformat(), "slot": slot, "recipe_id": best["id"], "servings": None,
                          "why": why})
    return meals



# ---------- budget ----------
_NUMBER = r"(\d[\d,]*(?:\.\d{1,2})?)"
AMOUNT_RE = re.compile(rf"(?:\$|\busd\s?|\baed\s?)\s*{_NUMBER}|{_NUMBER}\s*(?:dollars?|usd|aed|dirhams?|bucks)\b"
                       rf"|\b(?:spent|paid|cost|costs|to)\s+{_NUMBER}\b")
SPEND_RE = re.compile(r"\b(?:spent|spend|paid|bought|cost|costs)\b")
BUDGET_SET_RE = re.compile(r"\b(?:set|change|make|raise|lower|increase|reduce|put)\b.*\bbudget\b")
BUDGET_VIEW_RE = re.compile(r"\b(?:budgets?|spent|spend|spending|expenses?|bills?|overspen\w*|"
                            r"how much (?:did|have|do) we)\b")


def parse_amount(low: str) -> float | None:
    m = AMOUNT_RE.search(low)
    if not m:
        return None
    return float(next(g for g in m.groups() if g).replace(",", ""))


def budget_category(text: str) -> str | None:
    """The category a budget question or command is about ("the eating out budget", "spend on groceries")."""
    from ..errors import ServiceError
    from ..services.budget import clean_category, guess_category

    low = text.lower()
    for pattern in (r"\b(?:set|change|make|raise|lower|increase|reduce|put)\s+(?:the\s+|our\s+|my\s+)?"
                    r"(?:monthly\s+)?([a-z ]+?)\s+budget\b",
                    r"\bbudget\s+for\s+(?:the\s+|our\s+)?([a-z ]+?)(?:\s+to\b|\s+(?:this|last)\b|[?.!]|$)",
                    r"\b(?:on|for)\s+(?:the\s+|our\s+)?([a-z ]+?)(?:\s+(?:this|last|in|so)\b|[?.!]|$)"):
        m = re.search(pattern, low)
        if not m:
            continue
        try:
            return clean_category(m.group(1))
        except ServiceError:
            guess = guess_category(m.group(1))
            if guess != "other":
                return guess
    return None


def expense_description(text: str) -> str:
    m = re.search(r"\b(?:on|for)\s+(?:the\s+|a\s+|an\s+|some\s+|our\s+)?(.+?)\s*(?:today|yesterday|this "
                  r"(?:morning|afternoon|evening|week))?\s*[.!]*$", text, re.IGNORECASE)
    if not m:
        return ""
    words = m.group(1).strip()
    return words[:1].upper() + words[1:]


def attendance_status(low: str) -> str | None:
    status = next((s for w, s in ATTENDANCE_WORDS if w in low), None)
    if status == "paid_leave" and "unpaid" in low:
        status = "unpaid_leave"
    return status


def intent_of(text: str, staff: list[str]) -> str | None:
    """What the fake model will do with a message; None means it shows the help text."""
    low = text.lower()
    mentioned = [n for n in staff if re.search(rf"\b{re.escape(n.lower())}\b", low)]
    if RECALL_RE.search(low):
        return "memory_recall"
    if REMEMBER_RE.match(text):
        return "memory_suggest"
    if FORGET_RE.match(text):
        return "memory_forget"
    if DONE_RE.search(low):
        return "task_done"
    if ADD_TASK_RE.search(low):
        return "task_add"
    if BUDGET_SET_RE.search(low) and parse_amount(low) is not None:
        return "budget_set"
    if SPEND_RE.search(low) and parse_amount(low) is not None and not mentioned:
        return "expense_add"
    if ADD_EVENT_RE.search(low):
        return "event_add"
    if PLAN_EVENT_RE.search(low):
        return "event_plan"
    if LIST_EVENT_RE.search(low) and "task" not in low:
        return "event_list"
    if LIST_TASK_RE.search(low) and not re.search(r"\b(pay|salary|wage)", low):
        return "task_list"
    if BUDGET_VIEW_RE.search(low):
        return "budget_view"
    if attendance_status(low) and mentioned:
        return "attendance"
    if re.search(r"\b(pay|salary|wage)", low) and staff:
        return "pay"
    if any(w in low for w in ("plan", "meal", "dinner", "lunch", "breakfast")):
        return "plan"
    if "expir" in low or "use soon" in low:
        return "expiring"
    return None


# The team agent that owns each intent (llm/team.py); no intent: the concierge shows the help text.
INTENT_AGENT: dict[str | None, str] = {
    "memory_recall": "home", "memory_suggest": "home", "memory_forget": "home", "task_done": "home",
    "task_add": "home", "task_list": "home", "event_add": "calendar", "event_list": "calendar",
    "event_plan": "event_planner", "attendance": "staff", "pay": "staff", "plan": "meal_planner",
    "expiring": "kitchen", "budget_view": "budget", "expense_add": "budget", "budget_set": "budget",
}
CLAUSE_RE = re.compile(r"\s*(?:[,;]\s*)?\b(?:and then|and also|then|also|and)\s+(?=[a-z])|\s*[;.!?]\s+",
                       re.IGNORECASE)


class FakeLLMClient:
    mode = "fake"

    def __init__(self, counter: CallCounter) -> None:
        self.counter = counter
        self._seq = 0
        self._state: dict[str, dict[str, Any]] = {}
        self.calls: list[dict[str, Any]] = []

    def _new_id(self, state: dict[str, Any] | None = None) -> str:
        self._seq += 1
        rid = f"fake_resp_{self._seq}"
        if state is not None:
            self._state[rid] = state
            if len(self._state) > 500:
                self._state.pop(next(iter(self._state)))
        return rid

    def respond(self, route: str, instructions: str, input_items: list[dict[str, Any]],
                tools: list[dict[str, Any]] | None = None,
                previous_response_id: str | None = None) -> LLMResult:
        self.counter.take()
        self.calls.append({"route": route, "previous_response_id": previous_response_id, "instructions": instructions,
                           "tools": [t["name"] for t in tools or []], "input": input_items})
        if route == "brief":
            return LLMResult(text=self._brief(input_items), response_id=self._new_id())
        if route == "sathi":
            return LLMResult(text=self._sathi(instructions, input_items), response_id=self._new_id())
        if route == "router":
            return self._route(instructions, input_items)
        return self._chat(instructions, input_items, previous_response_id)

    # ---------- router ----------

    def _route(self, instructions: str, items: list[dict[str, Any]]) -> LLMResult:
        """Split the message into clauses, give each clause to the agent of its intent (see INTENT_AGENT)."""
        text = _last_user_text(items)
        m = re.search(r"^Household staff: (.+)\.$", instructions, re.MULTILINE)
        staff = [] if not m or m.group(1) == "none" else [n.strip() for n in m.group(1).split(",")]
        steps: list[dict[str, str]] = []
        for clause in (c.strip(" ,;.") for c in CLAUSE_RE.split(text)):
            if not clause:
                continue
            agent = INTENT_AGENT.get(intent_of(clause, staff))
            if agent is None:
                if steps:
                    steps[-1]["task"] += f", {clause}"
                continue
            if steps and steps[-1]["agent"] == agent:
                steps[-1]["task"] += f", {clause}"
            else:
                steps.append({"agent": agent, "task": clause})
        if not steps:
            prev = re.search(r"The previous reply came from: (\w+)", instructions)
            steps = [{"agent": prev.group(1) if prev else "concierge", "task": text}]
        call = ToolCall(call_id=f"call_route_{self._seq + 1}", name="route", arguments={"steps": steps})
        return LLMResult(text="", tool_calls=[call], response_id=self._new_id())

    # ---------- chat ----------

    def _call(self, state: dict[str, Any], name: str, args: dict[str, Any]) -> ToolCall:
        call_id = f"call_{self._seq + 1}_{len(state.setdefault('calls', {}))}"
        state["calls"][name] = call_id
        return ToolCall(call_id=call_id, name=name, arguments=args)

    def _chat(self, instructions: str, items: list[dict[str, Any]], prev: str | None) -> LLMResult:
        if prev and prev in self._state:
            return self._continue(self._state[prev], items)
        part = re.search(r"^This message has several parts\. You handle only this part: (.+)$", instructions,
                         re.MULTILINE)
        text = part.group(1).strip() if part else _last_user_text(items)
        low = text.lower()
        today = _local_date(instructions)
        staff = _staff_names(instructions)
        mentioned = [n for n in staff if re.search(rf"\b{re.escape(n.lower())}\b", low)]
        state: dict[str, Any] = {"today": today.isoformat(), "text": text}
        intent = intent_of(text, staff)

        me = re.search(r"\(agent id: (\w+)\)", instructions)
        owner = INTENT_AGENT.get(intent)
        if me and owner and owner != me.group(1):
            # A team agent that got someone else's request passes it on, as the real model is told to.
            state["intent"] = "handoff"
            call = self._call(state, "handoff", {"agent": owner, "reason": text})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "memory_recall":
            remembered = memories_in(instructions)
            if not remembered:
                return LLMResult(text="I don't remember anything yet. Tell me, for example: \"Remember that we like "
                                      "quick dinners on weekdays\".", response_id=self._new_id())
            return LLMResult(text="Here is what I remember:\n" + "\n".join(f"- {m}" for m in remembered)
                             + "\nYou can edit or delete these in Settings.", response_id=self._new_id())

        if intent == "memory_suggest":
            state["intent"] = intent
            remember = REMEMBER_RE.match(text)
            fact = remember.group(1).strip() if remember else text
            call = self._call(state, "suggest_memory", {"text": fact, "category": guess_category(fact)})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "memory_forget":
            state["intent"] = intent
            forget = FORGET_RE.match(text)
            call = self._call(state, "forget_memory", {"text": forget.group(1).strip() if forget else text})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "task_done":
            state["intent"] = intent
            done = DONE_RE.search(low)
            title = re.sub(r"^(?:the|my|our)\s+", "", (done.group(1) if done else text).strip(" '\""))
            call = self._call(state, "set_task_done", {"title": title, "local_date": None, "done": True})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "task_add":
            state["intent"] = intent
            who = "staff" if mentioned or re.search(r"\b(?:staff|helper)\b", low) else "family"
            call = self._call(state, "add_task", {
                "title": task_title(text, staff), "time": parse_time(low) or "09:00", "days": parse_days(low),
                "assignee": who, "notes": None})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "event_add":
            state["intent"] = intent
            when = parse_event_date(low, today)
            if when is None:
                return LLMResult(text="Which day is it? For example: \"Add an event: book club at 6 pm on Friday, "
                                      "5 guests\".", response_id=self._new_id())
            guests = parse_guests(low)
            call = self._call(state, "add_event", {
                "title": event_title(text), "date": when.isoformat(), "time": parse_time(low),
                "kind": event_kind(low, guests), "guests": guests, "guest_allergies": parse_allergies(low),
                "notes": None})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "event_plan":
            state["intent"] = intent
            day_off = re.search(r"weekly day off (\w+)", instructions)
            state["day_off"] = DAY_NAMES.index(day_off.group(1).lower()) if day_off else None
            state["has_staff"] = bool(staff)
            call = self._call(state, "get_events", {"from_date": None, "days": 90})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "budget_view":
            state["intent"] = intent
            month = None
            if "last month" in low or "previous month" in low:
                month = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
            category = budget_category(text)
            if category:
                call = self._call(state, "get_expenses", {"month": month, "category": category})
            else:
                call = self._call(state, "get_budget", {"month": month})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "expense_add":
            from ..services.budget import guess_category as spending_category

            state["intent"] = intent
            day = (today - timedelta(days=1)).isoformat() if "yesterday" in low else None
            description = expense_description(text)
            call = self._call(state, "add_expense", {"date": day, "amount": parse_amount(low),
                                                     "category": spending_category(low),
                                                     "description": description})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "budget_set":
            category = budget_category(text)
            if category is None:
                return LLMResult(text="Which budget should I change? For example: \"Set the groceries budget to "
                                      "650\".", response_id=self._new_id())
            state["intent"] = intent
            call = self._call(state, "set_budget", {"category": category, "monthly_limit": parse_amount(low)})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "event_list":
            state["intent"] = intent
            call = self._call(state, "get_events", {"from_date": None, "days": 60})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "task_list":
            state["intent"] = intent
            day = today + timedelta(days=1) if "tomorrow" in low else today
            call = self._call(state, "get_tasks", {"local_date": day.isoformat()})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "attendance":
            status = attendance_status(low)
            day = today - timedelta(days=1) if "yesterday" in low else today
            state["intent"] = intent
            call = self._call(state, "record_attendance", {"staff_name": mentioned[0], "local_date": day.isoformat(),
                                                           "status": status, "note": None})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "pay":
            state["intent"] = intent
            name = mentioned[0] if mentioned else staff[0]
            period = today.strftime("%Y-%m")
            if "last month" in low or "previous month" in low:
                period = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
            call = self._call(state, "propose_salary_settlement", {"staff_name": name, "period": period})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "plan":
            state["intent"] = intent
            m = re.search(r"(\d+|one|two|three|four|five|six|seven)\s+days?", low)
            n = 3
            if m:
                n = int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)]
            state["days"] = max(1, min(7, n))
            state["start"] = (today + timedelta(days=1) if "tomorrow" in low else today).isoformat()
            slots = [s for s in ("breakfast", "lunch", "dinner") if s in low]
            state["slots"] = slots or ["dinner"]
            calls = [self._call(state, "get_expiring_items", {"within_days": 3}),
                     self._call(state, "search_recipes", {"query": None, "max_results": 20,
                                                               "exclude_allergens": []})]
            return LLMResult(text="", tool_calls=calls, response_id=self._new_id(state))

        if intent == "expiring":
            state["intent"] = intent
            call = self._call(state, "get_expiring_items", {"within_days": 3})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        return LLMResult(text=HELP_TEXT, response_id=self._new_id())

    def _continue(self, state: dict[str, Any], items: list[dict[str, Any]]) -> LLMResult:
        outs = _outputs(items)
        calls = state.get("calls", {})
        intent = state.get("intent")

        def out(name: str) -> dict[str, Any]:
            return outs.get(calls.get(name, ""), {}) or {}

        if intent == "handoff":  # the orchestrator refused the handoff
            return LLMResult(text="I can't do that part here. Please ask me again in a separate message.",
                             response_id=self._new_id())
        if intent == "memory_suggest":
            res = out("suggest_memory")
            if "error" in res:
                return LLMResult(text=f"I could not save that: {res['error']}", response_id=self._new_id())
            if res.get("status") == "not_created":  # the offline model treats a similar memory as the same
                saved = (res.get("similar_saved_memories") or [""])[0]
                return LLMResult(text=f"That's already remembered: \"{saved}\"", response_id=self._new_id())
            return LLMResult(text=f"I can remember this: \"{res.get('text')}\". Approve the card to save it; "
                                  "you can edit or delete it later in Settings.", response_id=self._new_id())

        if intent == "memory_forget":
            res = out("forget_memory")
            if "error" in res:
                return LLMResult(text=f"I could not forget that: {res['error']}", response_id=self._new_id())
            return LLMResult(text=f"I can forget this: \"{res.get('text')}\". Approve the card to delete it.",
                             response_id=self._new_id())

        if intent == "task_done":
            res = out("set_task_done")
            if "error" in res:
                return LLMResult(text=f"I could not tick that off: {res['error']}", response_id=self._new_id())
            return LLMResult(text=f"Ticked off: {res.get('title')} ({res.get('date')}).", response_id=self._new_id())

        if intent == "task_add":
            res = out("add_task")
            if "error" in res:
                return LLMResult(text=f"I could not add that task: {res['error']}", response_id=self._new_id())
            days = res.get("days") or []
            when = "every day" if len(days) == 7 else ", ".join(days)
            return LLMResult(text=f"Added a task for {res.get('for')}: {res.get('title')} at {res.get('time')}, "
                                  f"{when}.", response_id=self._new_id())

        if intent == "event_add":
            res = out("add_event")
            if "error" in res:
                return LLMResult(text=f"I could not add that event: {res['error']}", response_id=self._new_id())
            return LLMResult(text=f"Added to the calendar: {self._event_line(res)}.\nSay \"Plan {res.get('title')}\" "
                                  "and I'll prepare a checklist, a menu and the shopping for you to approve.",
                             response_id=self._new_id())

        if intent == "budget_view" and "get_budget" in calls:
            res = out("get_budget")
            if "error" in res:
                return LLMResult(text=f"I could not read the budget: {res['error']}", response_id=self._new_id())
            head = f"{res.get('label')}: {res.get('total_spent')} spent"
            if res.get("total_budget"):
                head += f" of the {res['total_budget']} budget"
            if res.get("current_month") and res.get("projected_total"):
                head += f" ({res.get('days')}; on pace for about {res['projected_total']})"
            lines = [f"- {t}" for t in res.get("insights", [])] or ["- Every category is within its budget."]
            return LLMResult(text=head + ".\n" + "\n".join(lines), response_id=self._new_id())

        if intent == "budget_view":
            res = out("get_expenses")
            if "error" in res:
                return LLMResult(text=f"I could not read the spending: {res['error']}", response_id=self._new_id())
            found = res.get("expenses", [])
            label = found[0]["category"] if found else str(res.get("category", "")).replace("_", " ")
            count = res.get("count", 0)
            entries = "1 entry" if count == 1 else f"{count} entries"
            text = f"{label} in {res.get('month')}: {res.get('total')} across {entries}."
            lines = [f"- {e['date']} {e['description']}: {e['amount']}" for e in found[:5]]
            return LLMResult(text="\n".join([text, *lines]), response_id=self._new_id())

        if intent == "expense_add":
            res = out("add_expense")
            if "error" in res:
                return LLMResult(text=f"I could not record that: {res['error']}", response_id=self._new_id())
            text = (f"Recorded: {res.get('amount')} for {res.get('description')} ({res.get('category')}) on "
                    f"{res.get('date')}.")
            if res.get("category_budget"):
                text += (f" {res.get('category')} this month: {res.get('category_spent_this_month')} of "
                         f"{res['category_budget']}.")
            return LLMResult(text="\n".join([text, *(f"- {w}" for w in res.get("warnings", []))]),
                             response_id=self._new_id())

        if intent == "budget_set":
            res = out("set_budget")
            if "error" in res:
                return LLMResult(text=f"I could not change the budget: {res['error']}", response_id=self._new_id())
            return LLMResult(text=f"The {res.get('category')} budget is now {res.get('monthly_budget')} a month.",
                             response_id=self._new_id())

        if intent == "event_list":
            found = out("get_events").get("events", [])
            if not found:
                return LLMResult(text="Nothing is on the calendar for the next 60 days.", response_id=self._new_id())
            return LLMResult(text="Coming up:\n" + "\n".join(f"- {self._event_line(e)}" for e in found),
                             response_id=self._new_id())

        if intent == "event_plan" and "search_recipes" not in calls:
            res = out("get_events")
            event = pick_event(res.get("events", []), state.get("text", ""))
            if event is None:
                return LLMResult(text="There is nothing on the calendar to plan. Add an event first, for example: "
                                      "\"Add an event: book club at 6 pm on Friday, 5 guests\".",
                                 response_id=self._new_id())
            state["event"] = event
            allergies = [a.replace(" ", "_") for a in event.get("guest_allergies", [])]
            call = self._call(state, "search_recipes", {"query": None, "max_results": 20,
                                                        "exclude_allergens": allergies})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "event_plan" and "plan_event" not in calls:
            event = state["event"]
            args = plan_event_fake({**event, "guest_allergies": event.get("guest_allergies", [])},
                                   out("search_recipes").get("recipes", []), date.fromisoformat(state["today"]),
                                   state.get("day_off"), state.get("has_staff", False))
            call = self._call(state, "plan_event", args)
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "event_plan":
            res = out("plan_event")
            if "error" in res:
                return LLMResult(text=f"I could not make a safe plan: {res['error']}", response_id=self._new_id())
            lines = [f"- {c}" for c in res.get("checklist", [])]
            menu = ", ".join(res.get("menu", [])) or "no food"
            return LLMResult(text=(f"Here is a plan for {res.get('event')}: {res.get('summary')}\nMenu: {menu}.\n"
                                   "Checklist:\n" + "\n".join(lines) + "\nEvery dish passed the allergy check, "
                                   "including the guests' allergies. Please review the card and approve it."),
                             response_id=self._new_id())

        if intent == "task_list":
            res = out("get_tasks")
            found = res.get("tasks", [])
            if "error" in res or not found:
                return LLMResult(text="There are no tasks for that day.", response_id=self._new_id())
            lines = [f"- {t['time']} {t['title']} ({t['for']}){' — done' if t['done'] else ''}" for t in found]
            return LLMResult(text=(f"Tasks for {res.get('weekday')} ({res.get('done')} of {res.get('total')} done):\n"
                                   + "\n".join(lines)), response_id=self._new_id())

        if intent == "attendance":
            res = out("record_attendance")
            if "error" in res:
                return LLMResult(text=f"I could not record that: {res['error']}", response_id=self._new_id())
            label = str(res.get("status", "")).replace("_", " ")
            return LLMResult(text=f"Recorded: {res.get('staff_name')} — {label} on {res.get('date')}. "
                                  "Unrecorded days count as present.", response_id=self._new_id())

        if intent == "pay":
            res = out("propose_salary_settlement")
            if "error" in res:
                return LLMResult(text=f"I could not prepare the pay: {res['error']}", response_id=self._new_id())
            return LLMResult(text=(f"I prepared {res.get('staff_name')}'s pay for {res.get('period')}: net "
                                   f"{res.get('net')}, calculated by the fixed rule. Please review the card and "
                                   "approve it if it is right. No money moves; the app only records your approval."),
                             response_id=self._new_id())

        if intent == "expiring":
            res = out("get_expiring_items")
            found = res.get("items", [])
            if not found:
                return LLMResult(text="Nothing expires in the next 3 days.", response_id=self._new_id())
            lines = [f"- {i['name']}: {self._days(i.get('days_left'))}" for i in found]
            return LLMResult(text="Use these soon:\n" + "\n".join(lines), response_id=self._new_id())

        if intent == "plan" and "plan_meals" not in calls:
            recipes = out("search_recipes").get("recipes", [])
            start = date.fromisoformat(state["start"])
            days = [start + timedelta(days=n) for n in range(state["days"])]
            meals = plan_greedy(recipes, days, state["slots"])
            if not meals:
                return LLMResult(text="I could not find safe recipes for that plan.", response_id=self._new_id())
            call = self._call(state, "plan_meals", {
                "from_date": days[0].isoformat(), "to_date": days[-1].isoformat(), "meals": meals,
                "notes": "Planned around the items that expire soon."})
            return LLMResult(text="", tool_calls=[call], response_id=self._new_id(state))

        if intent == "plan":
            res = out("plan_meals")
            if "error" in res:
                return LLMResult(text=f"I could not make a safe plan: {res['error']}", response_id=self._new_id())
            lines = [f"- {m['date']} {m['slot']}: {m['recipe_name']}" for m in res.get("meals", [])]
            return LLMResult(text=("Here is a plan that uses what expires soon:\n" + "\n".join(lines)
                                   + f"\nGroceries: about {res.get('grocery_total')}. All meals passed the allergy "
                                   "check. Please review the card and approve it."),
                             response_id=self._new_id())
        return LLMResult(text=HELP_TEXT, response_id=self._new_id())

    @staticmethod
    def _event_line(e: dict[str, Any]) -> str:
        d = date.fromisoformat(e["date"])
        text = f"{e.get('weekday', '')[:3]} {d.day} {d.strftime('%b')}"
        if e.get("time"):
            text += f" {e['time']}"
        text += f" {e.get('title')}"
        extras = []
        if e.get("guests"):
            extras.append(f"{e['guests']} guest{'s' if e['guests'] != 1 else ''}")
        if e.get("guest_allergies"):
            extras.append("guest allergies: " + ", ".join(e["guest_allergies"]))
        plan = e.get("plan")
        if plan == "approved":
            extras.append(f"plan approved, prep {e.get('prep_done', 0)} of {e.get('prep_total', 0)} done")
        elif plan == "waiting for approval":
            extras.append("plan waiting for your approval")
        elif e.get("guests"):
            extras.append("not planned yet")
        return text + (f" ({'; '.join(extras)})" if extras else "")

    @staticmethod
    def _days(n: Any) -> str:
        if n is None:
            return "no date"
        if n < 0:
            return "expired"
        if n == 0:
            return "expires today"
        return f"{n} day{'s' if n != 1 else ''} left"

    # ---------- brief ----------

    def _brief(self, items: list[dict[str, Any]]) -> str:
        from ..services.brief import template_text

        try:
            facts = json.loads(_last_user_text(items))
        except ValueError:
            facts = {}
        return template_text(facts)

    # ---------- Sathi ----------

    def _sathi(self, instructions: str, items: list[dict[str, Any]]) -> str:
        from ..services.sathi import fake_answer

        return fake_answer(instructions, _last_user_text(items))

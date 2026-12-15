"""The employer-side agent team (§11): who does what, with which tools, on which model tier.

Cost rule: an agent sees only its own tools and rules, so every call sends a short prompt; everyday agents
run on the fast, low-cost deployment ("chat_fast"); only the two planners use the strong one ("chat").
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import Any, Literal

from .tools import TOOL_NAMES, TOOL_SPECS, tool_spec

HANDOFF = "handoff"


@dataclass(frozen=True)
class AgentSpec:
    key: str
    label: str
    purpose: str
    tier: Literal["fast", "strong"]
    tools: tuple[str, ...]

    @property
    def route(self) -> str:
        return "chat" if self.tier == "strong" else "chat_fast"


TEAM: tuple[AgentSpec, ...] = (
    AgentSpec("concierge", "Concierge", "greetings, help and a quick overview of the day; anything unclear.",
              "fast", ("get_today", "get_tasks", "get_events", "get_meal_plan", "get_grocery_list",
                       "get_expiring_items")),
    AgentSpec("kitchen", "Kitchen", "the inventory, what expires, using up or adding stock, and the grocery list.",
              "fast", ("get_today", "get_expiring_items", "search_inventory", "search_recipes", "get_meal_plan",
                       "get_grocery_list", "adjust_inventory", "add_grocery_items")),
    AgentSpec("meal_planner", "Meal planner",
              "plans meals for one or more days from what is in the kitchen, safe for every allergy.",
              "strong", ("get_today", "get_expiring_items", "search_inventory", "search_recipes", "get_meal_plan",
                         "plan_meals")),
    AgentSpec("staff", "Staff and pay", "the helper's attendance, leave and pay (pay is computed by code).",
              "fast", ("get_today", "get_staff_summary", "record_attendance", "explain_calculation",
                       "propose_salary_settlement")),
    AgentSpec("home", "Home and memory",
              "household tasks and chores, and the family's remembered preferences.",
              "fast", ("get_today", "get_tasks", "add_task", "set_task_done", "suggest_memory", "forget_memory")),
    AgentSpec("calendar", "Calendar", "lists and adds family events: guests, birthdays, school, outings.",
              "fast", ("get_today", "get_events", "add_event")),
    AgentSpec("event_planner", "Event planner",
              "prepares an event: a prep checklist, a menu that is safe for family and guests, and the shopping.",
              "strong", ("get_events", "add_event", "search_recipes", "plan_event")),
    AgentSpec("budget", "Budget",
              "household spending and monthly budgets: totals, warnings, recording spending and saving ideas.",
              "fast", ("get_today", "get_expiring_items", "get_grocery_list", "get_budget", "get_expenses",
                       "add_expense", "set_budget")),
)

AGENTS: dict[str, AgentSpec] = {a.key: a for a in TEAM}
DEFAULT_AGENT = "concierge"

_unknown = {t for a in TEAM for t in a.tools} - TOOL_NAMES
assert not _unknown, f"unknown tools in the team: {_unknown}"
_orphans = TOOL_NAMES - {t for a in TEAM for t in a.tools}
assert not _orphans, f"tools no agent can use: {_orphans}"


def handoff_spec(me: str) -> dict[str, Any]:
    others = [a for a in TEAM if a.key != me]
    return {
        "type": "function", "name": HANDOFF, "strict": True,
        "description": "Pass the request, or the part you cannot do, to another HomeChef agent. "
                       "Agents: " + "; ".join(f"{a.key}: {a.purpose}" for a in others),
        "parameters": {"type": "object", "additionalProperties": False, "required": ["agent", "reason"],
                       "properties": {
                           "agent": {"type": "string", "enum": [a.key for a in others]},
                           "reason": {"type": "string", "description": "What that agent should do, in a few words"},
                       }},
    }


@cache
def tools_for(key: str) -> tuple[dict[str, Any], ...]:
    """The agent's own tool specs (in TOOL_SPECS order) plus the handoff tool."""
    agent = AGENTS[key]
    own = tuple(tool_spec(name) for name in (t["name"] for t in TOOL_SPECS) if name in agent.tools)
    return (*own, handoff_spec(key))

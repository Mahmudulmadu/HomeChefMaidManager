"""The tool loop shared by every employer agent, and the single-agent mode (AGENT_MODE=single).

The multi-agent team (the default) is in `orchestrator.py`; it runs this same loop once per specialist.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session

from ..dates import WEEKDAYS, weekday_name
from ..models import Household
from ..services import memory
from ..services.common import staff_of
from . import client as llm
from .prompts import employer_instructions
from .team import HANDOFF
from .tools import TOOL_SPECS, ToolContext, dispatch, snapshot_members

log = logging.getLogger("homechef.agent")

MAX_MODEL_CALLS = 8
HISTORY_MESSAGES = 16


@dataclass
class AgentReply:
    text: str
    proposal_ids: list[int] = field(default_factory=list)
    model_calls: int = 0
    agents: list[str] = field(default_factory=list)


@dataclass
class LoopResult:
    text: str
    calls: int
    handoff: dict[str, str] | None = None
    finished: bool = True


def household_facts(session: Session, household: Household, ctx: ToolContext) -> dict[str, Any]:
    return {
        "today": ctx.today, "weekday": weekday_name(ctx.today), "timezone": household.timezone,
        "currency": household.currency, "members": snapshot_members(session, household),
        "staff_names": [f"{s.name} ({s.role}, weekly day off {WEEKDAYS[s.weekly_day_off % 7]})"
                        for s in staff_of(session, household)],
        "memories": memory.instruction_lines(session, household),
    }


def build_instructions(session: Session, household: Household, ctx: ToolContext) -> str:
    return employer_instructions(household_name=household.name, **household_facts(session, household, ctx))


def history_items(history: list[dict[str, str]], user_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = [{"role": m["role"], "content": m["text"]} for m in history[-HISTORY_MESSAGES:]]
    items.append({"role": "user", "content": user_text})
    return items


def tool_loop(route: str, instructions: str, input_items: list[dict[str, Any]], tools: list[dict[str, Any]],
              ctx: ToolContext, *, max_calls: int, allowed: set[str] | None = None,
              handoff_targets: set[str] | None = None) -> LoopResult:
    """Model -> tools until the model answers with text, hands off, or max_calls is reached.

    `allowed` limits the tools an agent may run (None: all). A `handoff` call to one of `handoff_targets`
    ends the loop; any other handoff gets an error back so the agent answers itself.
    Raises LLMError (busy, cap, budget, content filter) to the caller.
    """
    previous_id: str | None = None
    calls = 0
    while calls < max_calls:
        result = llm.respond(route, instructions, input_items, tools, previous_id)
        calls += 1
        if not result.tool_calls:
            return LoopResult(text=result.text.strip(), calls=calls)
        outputs: list[dict[str, Any]] = []
        handoff: dict[str, str] | None = None
        for call in result.tool_calls:
            if call.name == HANDOFF and handoff_targets is not None:
                target = str(call.arguments.get("agent") or "")
                if target in handoff_targets and handoff is None:
                    handoff = {"agent": target, "reason": str(call.arguments.get("reason") or "")[:300]}
                    output: dict[str, Any] = {"ok": True, "note": f"Passed to the {target} agent."}
                    ctx.trace.append({"agent": ctx.agent, "tool": HANDOFF, "target": target, "ok": True})
                else:
                    output = {"error": f"You cannot hand off to '{target}' now. Answer with what you can do."}
            elif allowed is not None and call.name not in allowed:
                output = {"error": f"{call.name} is not one of your tools. Use handoff to pass the request on."}
            else:
                output = dispatch(ctx, call.name, call.arguments)
                ctx.trace.append({"agent": ctx.agent, "tool": call.name, "ok": "error" not in output})
            outputs.append({"type": "function_call_output", "call_id": call.call_id,
                            "output": json.dumps(output, default=str)})
        if handoff is not None:
            return LoopResult(text=result.text.strip(), calls=calls, handoff=handoff)
        # Tool results go back with previous_response_id; instructions and tools are sent again.
        input_items = outputs
        previous_id = result.response_id
    return LoopResult(text="", calls=calls, finished=False)


def out_of_calls_text(ctx: ToolContext) -> str:
    return ("I could not finish that in time. Please try a simpler request."
            + (" A card is waiting for your approval." if ctx.proposal_ids else ""))


def run_turn(session: Session, household: Household, ctx: ToolContext, history: list[dict[str, str]],
             user_text: str) -> AgentReply:
    """Single-agent mode: one agent with every tool (replay up to 16 messages, max 8 model calls)."""
    instructions = build_instructions(session, household, ctx)
    try:
        loop = tool_loop("chat", instructions, history_items(history, user_text), TOOL_SPECS, ctx,
                         max_calls=MAX_MODEL_CALLS)
    except llm.LLMError as exc:
        log.warning("agent turn ended with %s", exc.kind)
        return AgentReply(text=exc.user_message, proposal_ids=list(ctx.proposal_ids))
    text = (loop.text or "Done.") if loop.finished else out_of_calls_text(ctx)
    return AgentReply(text=text, proposal_ids=list(ctx.proposal_ids), model_calls=loop.calls)

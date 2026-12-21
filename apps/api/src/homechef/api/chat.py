"""Employer chat and approvals."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, select

from .. import allowance
from ..config import get_settings
from ..dates import iso_utc
from ..errors import NotFound, ServiceError
from ..llm import agent, orchestrator
from ..llm.client import MSG_ERROR
from ..llm.spend import track_cost
from ..llm.team import AGENTS, TEAM
from ..llm.tools import ToolContext, step_dict
from ..models import Conversation, Household, Message, Proposal
from ..plain_text import plain_text
from ..schemas import AgentTeam, ApprovalCard, ChatHistory, ChatRequest, ChatResponse
from ..security import ai_rate_limit, require_passcode
from ..services import proposals
from ..services.common import get_household, today_for
from .deps import SessionDep

log = logging.getLogger("homechef.chat")
router = APIRouter(dependencies=[Depends(require_passcode)])


def message_dict(session: Session, household: Household, msg: Message) -> dict[str, Any]:
    cards = []
    for pid in msg.proposal_ids or []:
        proposal = session.get(Proposal, pid)
        if proposal is not None and proposal.household_id == household.id:
            cards.append(proposals.card(proposal))
    agents = [{"key": k, "label": AGENTS[k].label} for k in msg.agents or [] if k in AGENTS]
    steps = [s for s in (step_dict(raw) for raw in msg.steps or []) if s is not None]
    return {"id": msg.id, "role": msg.role, "text": msg.text, "cards": cards, "agents": agents, "steps": steps,
            "created_at": iso_utc(msg.created_at)}


def _employer_conversation(session: Session, household: Household, conversation_id: int) -> Conversation:
    conv = session.get(Conversation, conversation_id)
    # Sathi conversations are never exposed through employer endpoints.
    if conv is None or conv.household_id != household.id or conv.audience != "employer":
        raise NotFound("conversation_not_found")
    return conv


def _messages(session: Session, conv: Conversation) -> list[Message]:
    return list(session.exec(select(Message).where(Message.conversation_id == conv.id).order_by(Message.id)))


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(ai_rate_limit)])
def chat(body: ChatRequest, request: Request, session: SessionDep) -> dict[str, Any]:
    text = body.message.strip()
    if not text:
        raise ServiceError("message must not be empty", 422)
    visitor = allowance.begin(request)
    with track_cost() as cost:
        result = _chat_turn(body, text, session)
    allowance.finish(visitor, cost[0])
    return result


def _chat_turn(body: ChatRequest, text: str, session: Session) -> dict[str, Any]:
    household = get_household(session)
    if body.conversation_id is not None:
        conv = _employer_conversation(session, household, body.conversation_id)
    else:
        conv = Conversation(household_id=household.id, audience="employer")
        session.add(conv)
        session.commit()
        session.refresh(conv)
    earlier = _messages(session, conv)
    history = [{"role": m.role, "text": m.text} for m in earlier]
    previous = next((list(m.agents or []) for m in reversed(earlier) if m.role == "assistant"), [])
    session.add(Message(conversation_id=conv.id, role="user", text=text))
    session.commit()
    said = [m["text"] for m in history if m["role"] == "user"][-5:] + [text]
    ctx = ToolContext(session=session, household=household, today=today_for(household), employer_text="\n".join(said))
    agents: list[str] = []
    try:
        if get_settings().agent_mode == "single":
            reply = agent.run_turn(session, household, ctx, history, text)
        else:
            reply = orchestrator.run_turn(session, household, ctx, history, text, previous)
        reply_text, proposal_ids, agents = plain_text(reply.text), reply.proposal_ids, reply.agents
    except Exception:  # noqa: BLE001 - never a stack trace to the user
        log.exception("chat turn failed")
        session.rollback()
        reply_text, proposal_ids = MSG_ERROR, list(ctx.proposal_ids)
    answer = Message(conversation_id=conv.id, role="assistant", text=reply_text, proposal_ids=proposal_ids,
                     agents=agents, steps=list(ctx.trace))
    session.add(answer)
    session.commit()
    session.refresh(answer)
    return {"conversation_id": conv.id, "message": message_dict(session, household, answer)}


@router.get("/chat/{conversation_id}", response_model=ChatHistory)
def chat_history(conversation_id: int, session: SessionDep) -> dict[str, Any]:
    household = get_household(session)
    conv = _employer_conversation(session, household, conversation_id)
    return {"conversation_id": conv.id,
            "messages": [message_dict(session, household, m) for m in _messages(session, conv)]}


@router.get("/agents", response_model=AgentTeam)
def agent_team() -> dict[str, Any]:
    """The employer-side AI team: what each agent does, its tools and its model tier."""
    settings = get_settings()
    return {"mode": settings.agent_mode, "llm_mode": settings.llm_mode,
            "agents": [{"key": a.key, "label": a.label, "purpose": a.purpose, "tier": a.tier, "tools": list(a.tools)}
                       for a in TEAM]}


@router.get("/approvals", response_model=list[ApprovalCard])
def list_approvals(session: SessionDep, status: str | None = None) -> list[dict[str, Any]]:
    if status is not None and status not in ("pending", "approved", "rejected"):
        raise ServiceError("status must be pending, approved or rejected", 422)
    return proposals.list_cards(session, get_household(session), status)


@router.post("/approvals/{proposal_id}/approve", response_model=ApprovalCard)
def approve(proposal_id: int, session: SessionDep) -> dict[str, Any]:
    return proposals.approve(session, get_household(session), proposal_id)


@router.post("/approvals/{proposal_id}/reject", response_model=ApprovalCard)
def reject(proposal_id: int, session: SessionDep) -> dict[str, Any]:
    return proposals.reject(session, get_household(session), proposal_id)

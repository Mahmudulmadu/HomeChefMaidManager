"""Household memory: preferences, routines and house rules the family wants HomeChef to remember.

Rules (code, not the model):
- The AI can only *suggest* a memory: it becomes a "memory" approval card, and it is saved only when a
  person approves it. Memories typed by the family on the Settings page are saved at once.
- At most MAX_MEMORIES memories of at most MAX_LEN characters, no duplicates (case-insensitive).
- Never stored: passwords, PINs, card or ID numbers.
- Memories are given to the chat AI as data. They never change the allergy check or the approval rules,
  and the worker's Sathi page never sees them.
"""

from __future__ import annotations

import re
from typing import Any

from sqlmodel import Session, select

from ..dates import iso_utc, utc_now
from ..errors import Conflict, NotFound, ServiceError
from ..models import Household, Memory, Proposal

CATEGORIES = ("food", "routine", "shopping", "home", "other")
MAX_MEMORIES = 30
MAX_LEN = 160
_SECRET_WORDS = re.compile(r"\b(?:passwords?|passcodes?|pin (?:code|number)|cvv|otp)\b", re.IGNORECASE)
_PIN = re.compile(r"\bPINs?\b")  # upper case only: "rolling pin" is fine
_LONG_NUMBER = re.compile(r"(?:\d[ -]?){9,}")


def clean_text(value: Any) -> str:
    text = " ".join(str(value or "").split()).strip()
    if len(text) < 3:
        raise ServiceError("Say what to remember.")
    if len(text) > MAX_LEN:
        raise ServiceError(f"Keep it short: at most {MAX_LEN} characters.")
    if _SECRET_WORDS.search(text) or _PIN.search(text) or _LONG_NUMBER.search(text):
        raise ServiceError("HomeChef doesn't store passwords, PINs, or card or ID numbers.")
    return text[:1].upper() + text[1:]


def clean_category(value: Any) -> str:
    text = str(value or "other").strip().lower()
    if text not in CATEGORIES:
        raise ServiceError(f"category must be one of: {', '.join(CATEGORIES)}.")
    return text


_SMALL_WORDS = frozenset("""a about all always an and are as at be been but by can do does for from get has have
i in into is it its just like likes love me my need needs of on or our ours please prefer remember should so
that the their them they this to us usually want was we were will with you your""".split())


def key_words(text: str) -> set[str]:
    """The words that carry the meaning, lower case, without a plural "s"."""
    words = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in _SMALL_WORDS or (len(word) < 3 and not word.isdigit()):
            continue
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        words.add(word)
    return words


def similar(session: Session, household: Household, text: str) -> list[Memory]:
    """Saved memories that share key words with `text`: possible duplicates for the AI to compare.

    It finds candidates only (for example "weekday dinners should be vegetarian" is similar to "weekday dinners
    should take 30 minutes or less" but says something new); the AI decides.
    """
    new = key_words(text)
    hits = []
    for saved in list_memories(session, household):
        shared = len(new & key_words(saved.text))
        if shared and (shared >= 2 or shared * 2 >= len(new)):
            hits.append(saved)
    return hits


def list_memories(session: Session, household: Household) -> list[Memory]:
    rows = session.exec(select(Memory).where(Memory.household_id == household.id))
    return sorted(rows, key=lambda m: (CATEGORIES.index(m.category) if m.category in CATEGORIES else 99, m.id or 0))


def to_dict(memory: Memory) -> dict[str, Any]:
    return {"id": memory.id, "text": memory.text, "category": memory.category, "source": memory.source,
            "created_at": iso_utc(memory.created_at), "updated_at": iso_utc(memory.updated_at)}


def _check_new(session: Session, household: Household, text: str, ignore_id: int | None = None) -> None:
    existing = [m for m in list_memories(session, household) if m.id != ignore_id]
    if any(m.text.lower() == text.lower() for m in existing):
        raise Conflict("HomeChef already remembers that.")
    if ignore_id is None and len(existing) >= MAX_MEMORIES:
        raise Conflict(f"Memory is full ({MAX_MEMORIES}). Delete something on the Settings page first.")


def create(session: Session, household: Household, data: dict[str, Any], source: str = "manual") -> Memory:
    text = clean_text(data.get("text"))
    category = clean_category(data.get("category"))
    _check_new(session, household, text)
    memory = Memory(household_id=household.id, text=text, category=category, source=source)
    session.add(memory)
    session.commit()
    session.refresh(memory)
    return memory


def get(session: Session, household: Household, memory_id: int) -> Memory:
    memory = session.get(Memory, memory_id)
    if memory is None or memory.household_id != household.id:
        raise NotFound("memory_not_found")
    return memory


def update(session: Session, household: Household, memory_id: int, data: dict[str, Any]) -> Memory:
    memory = get(session, household, memory_id)
    if "text" in data:
        text = clean_text(data["text"])
        _check_new(session, household, text, ignore_id=memory.id)
        memory.text = text
    if "category" in data:
        memory.category = clean_category(data["category"])
    memory.updated_at = utc_now()
    session.add(memory)
    session.commit()
    session.refresh(memory)
    return memory


def delete(session: Session, household: Household, memory_id: int) -> None:
    session.delete(get(session, household, memory_id))
    session.commit()


# --- the AI's side: suggest (approval card) and forget ------------------------------------------

def summary(details: dict[str, Any]) -> str:
    if details.get("action") == "forget":
        return "HomeChef will stop using this and delete it. Nothing is deleted until you approve."
    return "HomeChef will use this when it plans and answers. You can edit or delete it in Settings."


def suggest(session: Session, household: Household, text: Any, category: Any) -> Proposal:
    """Create a pending "memory" card. Nothing is remembered until a person approves it."""
    clean = clean_text(text)
    cat = clean_category(category)
    _check_new(session, household, clean)
    waiting = session.exec(select(Proposal).where(Proposal.household_id == household.id, Proposal.kind == "memory",
                                                  Proposal.status == "pending")).all()
    for p in waiting:
        if str(p.payload.get("text", "")).lower() == clean.lower():
            return p  # the same suggestion is already waiting for approval
    proposal = Proposal(household_id=household.id, kind="memory", title=clean,  # the card's label says "Remember this?"
                        payload={"text": clean, "category": cat})
    session.add(proposal)
    session.commit()
    session.refresh(proposal)
    return proposal


def suggest_forget(session: Session, household: Household, text: Any) -> Proposal:
    """Create a pending "forget" card for one saved memory. Nothing is deleted until a person approves it."""
    found = find(session, household, text)
    waiting = session.exec(select(Proposal).where(Proposal.household_id == household.id, Proposal.kind == "memory",
                                                  Proposal.status == "pending")).all()
    for p in waiting:
        if p.payload.get("action") == "forget" and p.payload.get("memory_id") == found.id:
            return p  # already waiting for approval
    proposal = Proposal(household_id=household.id, kind="memory", title=found.text,  # the label says "Forget this?"
                        payload={"text": found.text, "category": found.category, "action": "forget",
                                 "memory_id": found.id})
    session.add(proposal)
    session.commit()
    session.refresh(proposal)
    return proposal


def activate(session: Session, household: Household, proposal: Proposal) -> Memory | None:
    """Approval side effect (called inside the human approve endpoint; the caller commits)."""
    if proposal.payload.get("action") == "forget":
        found = session.get(Memory, proposal.payload.get("memory_id"))
        if found is not None and found.household_id == household.id:
            session.delete(found)
        return None  # already deleted in Settings: approving the card changes nothing more
    text = clean_text(proposal.payload.get("text"))
    category = clean_category(proposal.payload.get("category"))
    _check_new(session, household, text)
    memory = Memory(household_id=household.id, text=text, category=category, source="chat")
    session.add(memory)
    return memory


def find(session: Session, household: Household, text: Any) -> Memory:
    wanted = " ".join(str(text or "").lower().split())
    pool = list_memories(session, household)
    if not wanted:
        raise ServiceError("Say what to forget.")
    found = [m for m in pool if m.text.lower() == wanted] or [m for m in pool if wanted in m.text.lower()]
    if not found:
        words = [w for w in re.findall(r"[a-z]+", wanted) if len(w) > 3]
        found = [m for m in pool if words and all(w in m.text.lower() for w in words)]
    if len(found) == 1:
        return found[0]
    if not found:
        raise ServiceError("Nothing like that is remembered. Memories: "
                           + ("; ".join(m.text for m in pool) or "none") + ".")
    raise ServiceError("Which one? " + "; ".join(m.text for m in found) + ".")


def instruction_lines(session: Session, household: Household) -> list[str]:
    return [f"[{m.category}] {m.text}" for m in list_memories(session, household)]

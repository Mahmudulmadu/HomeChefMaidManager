"""Ask Sathi: answers from today's Day Sheet only. Nothing here is visible to the employer."""

from __future__ import annotations

import logging
import re
from typing import Any

from sqlmodel import Session, select

from ..errors import NotFound
from ..llm import client as llm
from ..llm.prompts import sathi_instructions
from ..models import Conversation, Household, Message, Staff
from ..plain_text import plain_text
from . import day
from .common import members_of, today_for

log = logging.getLogger("homechef.sathi")

STOPWORDS = {"the", "and", "for", "what", "how", "do", "does", "did", "can", "i", "is", "are", "to", "a", "an",
             "of", "in", "on", "it", "me", "my", "today", "please", "should", "when", "with", "this", "that",
             "you", "make", "cook", "about", "tell", "time", "which", "need", "there", "any", "have", "use"}


def staff_for_token(session: Session, token: str) -> Staff:
    if not token or len(token) > 100:
        raise NotFound("unknown_token")
    staff = session.exec(select(Staff).where(Staff.sathi_token == token)).first()
    if staff is None or not staff.active:
        raise NotFound("unknown_token")
    return staff


def employer_names(session: Session, household: Household) -> str:
    adults = [m.name for m in members_of(session, household) if m.role == "adult"]
    if not adults:
        return "your employer"
    return adults[0] if len(adults) == 1 else ", ".join(adults[:-1]) + " or " + adults[-1]


def ask(session: Session, staff: Staff, conversation_id: int | None, question: str) -> dict[str, Any]:
    household = session.get(Household, staff.household_id)
    if household is None:
        raise NotFound("unknown_token")
    conv = None
    if conversation_id is not None:
        conv = session.get(Conversation, conversation_id)
        if conv is None or conv.audience != "sathi" or conv.staff_id != staff.id:
            raise NotFound("conversation_not_found")
    if conv is None:
        conv = Conversation(household_id=household.id, audience="sathi", staff_id=staff.id)
        session.add(conv)
        session.commit()
        session.refresh(conv)
    history = list(session.exec(select(Message).where(Message.conversation_id == conv.id)
                                .order_by(Message.id.desc()).limit(16)))[::-1]  # type: ignore[union-attr]
    session.add(Message(conversation_id=conv.id, role="user", text=question))
    session.commit()
    today = today_for(household)
    sheet = day.day_sheet(session, household, staff, today)
    instructions = sathi_instructions(worker=staff.name, household=household.name,
                                      employer_names=employer_names(session, household),
                                      day_sheet_text=day.sheet_text(sheet))
    items = [{"role": m.role, "content": m.text} for m in history] + [{"role": "user", "content": question}]
    try:
        reply = plain_text(llm.respond("sathi", instructions, items, None, None).text.strip())
    except llm.LLMError as exc:
        reply = exc.user_message
    if not reply:
        reply = f"I'm not sure. Please ask {employer_names(session, household)}."
    session.add(Message(conversation_id=conv.id, role="assistant", text=reply))
    session.commit()
    return {"conversation_id": conv.id, "reply": reply}


# ---------- fake-mode answers ----------

SECTION_HEADERS = {"Allergy alerts:", "Tasks:", "Meals:", "House notes:", "Rights and help:"}

def _section(text: str, title: str) -> list[str]:
    lines = text.splitlines()
    out: list[str] = []
    inside = False
    for line in lines:
        if line == f"{title}:":
            inside = True
            continue
        if inside and (line in SECTION_HEADERS or line.startswith("Emergency number:")):
            break
        if inside:
            out.append(line)
    return out


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in STOPWORDS}


def fake_answer(instructions: str, question: str) -> str:
    """Deterministic Sathi answer: match the question against tasks, meals and steps."""
    m = re.search(r'say "Please ask (.+?)\."', instructions)
    ask_line = f"Please ask {m.group(1)}." if m else "Please ask your employer."
    sheet = instructions.split("Today's Day Sheet:", 1)[-1]
    q = question.lower()
    qwords = _words(question)

    alerts = [a[2:] for a in _section(sheet, "Allergy alerts") if a.startswith("- ") and a != "- none"]
    if any(w in q for w in ("allerg", "peanut", "nut", "safe to", "allowed")):
        return " ".join(alerts) if alerts else f"There are no allergy alerts today. {ask_line}"
    rights = [r[2:] for r in _section(sheet, "Rights and help") if r.startswith("- ")]
    if any(w in q for w in ("emergency", "unsafe", "danger", "hurt", "help me")):
        return rights[-1] if rights else ask_line
    if any(w in q for w in ("day off", "pay", "salary", "rest", "holiday")):
        return " ".join(rights[:2]) + f" {ask_line}"

    meals: list[dict[str, Any]] = []
    for block in re.split(r"^## ", _section_raw(sheet, "Meals"), flags=re.MULTILINE)[1:]:
        head, _, body = block.partition("\n")
        slot, _, name = head.partition(": ")
        steps = [s for s in body.splitlines() if re.match(r"^\d+\. ", s)]
        ingredients = next((s for s in body.splitlines() if s.startswith("Ingredients: ")), "")
        meals.append({"slot": slot, "name": name.split(" (")[0], "steps": steps, "ingredients": ingredients})
    best = None
    for meal in meals:
        score = len(qwords & _words(meal["name"])) * 3 + (2 if meal["slot"] in q else 0)
        if score and (best is None or score > best[0]):
            best = (score, meal)
    if best:
        meal = best[1]
        if "ingredient" in q or "need" in q or "buy" in q:
            return f"For {meal['name']}: {meal['ingredients'][len('Ingredients: '):]}."
        return f"{meal['name']} ({meal['slot']}):\n" + "\n".join(meal["steps"])

    tasks = [t[2:] for t in _section(sheet, "Tasks") if t.startswith("- ") and t != "- none"]
    hits = [t for t in tasks if qwords & _words(t)]
    if hits:
        return "\n".join(hits)
    if any(w in q for w in ("task", "do today", "work today", "schedule", "plan")):
        return "Today's tasks:\n" + "\n".join(tasks) if tasks else f"No tasks are listed today. {ask_line}"
    if any(w in q for w in ("meal", "food", "cook", "dinner", "lunch", "breakfast")):
        if meals:
            return "Today's meals: " + "; ".join(f"{x['slot']}: {x['name']}" for x in meals) + "."
        return f"No meals are planned today. {ask_line}"
    notes = [n[2:] for n in _section(sheet, "House notes") if n.startswith("- ")]
    note_hits = [n for n in notes if qwords & _words(n)]
    if note_hits:
        return " ".join(note_hits)
    return f"I can help with today's tasks, meals, cooking steps and house notes. I'm not sure about that. {ask_line}"


def _section_raw(text: str, title: str) -> str:
    return "\n".join(_section(text, title))

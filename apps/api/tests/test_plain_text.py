"""Replies are plain text: Markdown symbols from the model never reach the chat, Sathi or the brief."""

from types import SimpleNamespace

from homechef.llm import client as llm
from homechef.llm import orchestrator
from homechef.plain_text import plain_text


def test_bold_and_headings_are_removed():
    text = "### Plan\n**Pending approval:** 1 grocery item, estimated at **$1.98**."
    assert plain_text(text) == "Plan\nPending approval: 1 grocery item, estimated at $1.98."


def test_table_with_header_becomes_lines():
    text = ("Here is the plan:\n"
            "| Day | Dinner | Uses |\n"
            "|---|:---|---:|\n"
            "| Sun 20 | Chicken curry | spinach |\n"
            "| Mon 21 | Omelette | |\n"
            "Approve the card to save it.")
    assert plain_text(text) == ("Here is the plan:\n"
                                "- Day: Sun 20; Dinner: Chicken curry; Uses: spinach\n"
                                "- Day: Mon 21; Dinner: Omelette\n"
                                "Approve the card to save it.")


def test_table_without_header_and_star_bullets():
    assert plain_text("| Chicken wraps | 25 min |\n| Pasta | 20 min |") == "- Chicken wraps · 25 min\n- Pasta · 20 min"
    assert plain_text("* one\n* two\n• three") == "- one\n- two\n- three"
    assert plain_text("Use the *expiring* spinach.") == "Use the expiring spinach."


def test_plain_text_is_unchanged():
    text = "- Today is Sunday.\n- 5 * 3 = 15 and a_b stays.\nSuggestion: cook the spinach first."
    assert plain_text(text) == text
    assert plain_text("") == ""


def test_chat_reply_is_plain(client, monkeypatch):
    def fake_turn(*args, **kwargs):
        return SimpleNamespace(text="**Pending approval:** 1 item.\n| Day | Dinner |\n|---|---|\n| Sun | Curry |",
                               proposal_ids=[], agents=["concierge"])
    monkeypatch.setattr(orchestrator, "run_turn", fake_turn)
    r = client.post("/api/chat", json={"conversation_id": None, "message": "What is planned?"})
    assert r.status_code == 200, r.text
    assert r.json()["message"]["text"] == "Pending approval: 1 item.\n- Day: Sun; Dinner: Curry"
    history = client.get(f"/api/chat/{r.json()['conversation_id']}").json()
    assert history["messages"][1]["text"] == "Pending approval: 1 item.\n- Day: Sun; Dinner: Curry"


def test_sathi_and_brief_are_plain(client, token, monkeypatch):
    replies = {"sathi": "**Dinner** is chicken curry.\n### Steps\n* Cook the rice.",
               "brief": "- **Today** is Sunday.\n**Suggestion:** cook the spinach first."}
    monkeypatch.setattr(llm, "respond", lambda route, *a, **k: llm.LLMResult(text=replies[route]))
    r = client.post(f"/api/sathi/{token}/ask", json={"conversation_id": None, "message": "What is for dinner?"})
    assert r.status_code == 200, r.text
    assert r.json()["reply"] == "Dinner is chicken curry.\nSteps\n- Cook the rice."
    b = client.post("/api/brief/today/generate")
    assert b.status_code == 200, b.text
    assert b.json()["text"] == "- Today is Sunday.\nSuggestion: cook the spinach first."

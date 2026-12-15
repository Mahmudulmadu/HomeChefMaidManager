"""The Azure client with a stubbed SDK client: no network."""

from __future__ import annotations

import json

import httpx2
import openai
import pytest
from openai.types.responses import (
    Response,
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)
from sqlmodel import Session

from homechef import db
from homechef.config import Settings
from homechef.llm import agent
from homechef.llm import client as llm
from homechef.llm.azure import AzureLLMClient
from homechef.llm.tools import TOOL_SPECS, ToolContext
from homechef.services.common import get_household, today_for

REQ = httpx2.Request("POST", "https://demo.openai.azure.com/openai/v1/responses")


def _settings(**kw) -> Settings:
    base = dict(llm_mode="azure", azure_endpoint="https://demo.openai.azure.com", azure_api_key="k",
                deployment_chat="chat-dep", deployment_fast="fast-dep", reasoning_effort="low")
    base.update(kw)
    return Settings(**base)


def _text_response(text: str, rid: str = "resp_text", status: str = "completed") -> Response:
    msg = ResponseOutputMessage(id="msg_1", type="message", role="assistant", status="completed",
                                content=[ResponseOutputText(type="output_text", text=text, annotations=[])])
    return Response.model_construct(id=rid, status=status, output=[msg], incomplete_details=None)


def _call_response(name: str, args: dict, call_id: str = "call_1", rid: str = "resp_call") -> Response:
    call = ResponseFunctionToolCall(type="function_call", name=name, arguments=json.dumps(args), call_id=call_id)
    return Response.model_construct(id=rid, status="completed", output=[call], incomplete_details=None)


def _error(cls, status: int, body: dict):
    return cls("error", response=httpx2.Response(status, request=REQ), body=body)


class StubResponses:
    def __init__(self, results):
        self.results = list(results)
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class StubSDK:
    def __init__(self, results):
        self.responses = StubResponses(results)


def _client(results, cap=100, **kw):
    sdk = StubSDK(results)
    return AzureLLMClient(_settings(**kw), llm.CallCounter(cap), sdk_client=sdk), sdk


def test_sdk_client_uses_v1_base_url():
    c = AzureLLMClient(_settings(azure_endpoint="https://demo.openai.azure.com/"), llm.CallCounter(5))
    assert str(c._sdk.base_url) == "https://demo.openai.azure.com/openai/v1/"
    assert c._sdk.api_key == "k"


def test_request_kwargs_and_function_call_parsing():
    c, sdk = _client([_call_response("get_expiring_items", {"within_days": 3}), _text_response("Hi")])
    items = [{"role": "user", "content": "What expires?"}]
    result = c.respond("chat", "INSTR", items, TOOL_SPECS, None)
    sent = sdk.responses.calls[0]
    assert sent == {"model": "chat-dep", "instructions": "INSTR", "input": items, "tools": TOOL_SPECS,
                    "reasoning": {"effort": "low"}}
    assert result.response_id == "resp_call"
    assert len(result.tool_calls) == 1
    tc = result.tool_calls[0]
    assert (tc.call_id, tc.name, tc.arguments) == ("call_1", "get_expiring_items", {"within_days": 3})

    outputs = [{"type": "function_call_output", "call_id": "call_1", "output": "{}"}]
    result = c.respond("brief", "B", outputs, None, "resp_call")
    sent = sdk.responses.calls[1]
    assert sent["model"] == "fast-dep" and sent["previous_response_id"] == "resp_call"
    assert "tools" not in sent
    assert result.text == "Hi" and result.tool_calls == []


def test_no_reasoning_when_effort_empty():
    c, sdk = _client([_text_response("ok")], reasoning_effort="")
    c.respond("sathi", "S", [{"role": "user", "content": "q"}])
    assert "reasoning" not in sdk.responses.calls[0]


def test_reasoning_fallback_retries_once_and_remembers():
    bad = _error(openai.BadRequestError, 400, {"code": "unsupported_parameter", "param": "reasoning",
                                               "message": "Unsupported parameter: 'reasoning.effort'"})
    c, sdk = _client([bad, _text_response("first"), _text_response("second")])
    assert c.respond("chat", "I", [{"role": "user", "content": "x"}]).text == "first"
    assert "reasoning" in sdk.responses.calls[0] and "reasoning" not in sdk.responses.calls[1]
    assert c.respond("chat", "I", [{"role": "user", "content": "y"}]).text == "second"
    assert "reasoning" not in sdk.responses.calls[2]
    assert c.counter.count == 3  # every model call is counted, the retry too


def test_content_filter_error_and_incomplete():
    cf = _error(openai.BadRequestError, 400, {"code": "content_filter", "message": "filtered"})
    c, _ = _client([cf])
    with pytest.raises(llm.LLMError) as err:
        c.respond("chat", "I", [{"role": "user", "content": "x"}])
    assert err.value.kind == "content_filter" and err.value.user_message == "I can't help with that request."

    inner = _error(openai.BadRequestError, 400, {"code": "invalid_prompt",
                                                 "innererror": {"code": "ResponsibleAIPolicyViolation",
                                                                "content_filter_result": {}}})
    c, _ = _client([inner])
    with pytest.raises(llm.LLMError) as err:
        c.respond("chat", "I", [{"role": "user", "content": "x"}])
    assert err.value.kind == "content_filter"

    incomplete = Response.model_construct(id="r", status="incomplete", output=[],
                                          incomplete_details={"reason": "content_filter"})
    incomplete.incomplete_details = type("D", (), {"reason": "content_filter"})()
    c, _ = _client([incomplete])
    with pytest.raises(llm.LLMError) as err:
        c.respond("chat", "I", [{"role": "user", "content": "x"}])
    assert err.value.kind == "content_filter"


@pytest.mark.parametrize("exc", [
    _error(openai.RateLimitError, 429, {"code": "429", "message": "slow down"}),
    openai.APITimeoutError(request=REQ),
    openai.APIConnectionError(request=REQ),
    _error(openai.InternalServerError, 500, {"message": "oops"}),
])
def test_busy_errors(exc):
    c, _ = _client([exc])
    with pytest.raises(llm.LLMError) as err:
        c.respond("chat", "I", [{"role": "user", "content": "x"}])
    assert err.value.kind == "busy"
    assert err.value.user_message == "The assistant is busy — please try again in a minute."


def test_daily_cap_blocks_calls():
    c, sdk = _client([_text_response("a"), _text_response("b")], cap=1)
    c.respond("chat", "I", [{"role": "user", "content": "x"}])
    with pytest.raises(llm.LLMError) as err:
        c.respond("chat", "I", [{"role": "user", "content": "x"}])
    assert err.value.kind == "cap"
    assert len(sdk.responses.calls) == 1


def test_agent_loop_runs_the_azure_client(client):
    """The same agent loop drives the Azure client: tool results go back with previous_response_id."""
    azure_client, sdk = _client([
        _call_response("get_expiring_items", {"within_days": 3}, call_id="call_A", rid="resp_1"),
        _text_response("Spinach and mushroom expire tomorrow.", rid="resp_2"),
    ])
    llm.set_client(azure_client)
    try:
        with Session(db.get_engine()) as session:
            hh = get_household(session)
            ctx = ToolContext(session=session, household=hh, today=today_for(hh))
            reply = agent.run_turn(session, hh, ctx, [{"role": "user", "text": "hi"},
                                                      {"role": "assistant", "text": "hello"}], "What expires?")
    finally:
        llm.set_client(None)
    assert reply.text == "Spinach and mushroom expire tomorrow." and reply.model_calls == 2
    first, second = sdk.responses.calls
    assert first["input"] == [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"},
                              {"role": "user", "content": "What expires?"}]
    assert "previous_response_id" not in first
    assert second["previous_response_id"] == "resp_1"
    assert second["instructions"] == first["instructions"] and second["tools"] == TOOL_SPECS
    out = second["input"][0]
    assert out["type"] == "function_call_output" and out["call_id"] == "call_A"
    assert any(i["name"] == "spinach" for i in json.loads(out["output"])["items"])
    assert "Local date: 2026-12-10 (Thursday)" in first["instructions"]


def test_chat_endpoint_shows_friendly_error(client):
    azure_client, _ = _client([openai.APITimeoutError(request=REQ)])
    llm.set_client(azure_client)
    try:
        r = client.post("/api/chat", json={"conversation_id": None, "message": "hello"})
    finally:
        llm.set_client(None)
    assert r.status_code == 200
    assert r.json()["message"]["text"] == "The assistant is busy — please try again in a minute."


def test_incomplete_without_output_is_busy_not_content_filter():
    from types import SimpleNamespace

    capped = SimpleNamespace(id="r1", status="incomplete", output=[], output_text="",
                             incomplete_details=SimpleNamespace(reason="max_output_tokens"))
    with pytest.raises(llm.LLMError) as err:
        AzureLLMClient.parse(capped)
    assert err.value.kind == "busy"
    filtered = SimpleNamespace(id="r2", status="incomplete", output=[], output_text="",
                               incomplete_details=SimpleNamespace(reason="content_filter"))
    with pytest.raises(llm.LLMError) as err:
        AzureLLMClient.parse(filtered)
    assert err.value.kind == "content_filter"

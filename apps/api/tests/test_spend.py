"""The AI spend limit (LLM_BUDGET_USD): pricing, refusal at the limit, and a total that survives restarts."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from openai.types.responses import Response, ResponseOutputMessage, ResponseOutputText
from openai.types.responses.response_usage import (
    InputTokensDetails,
    InputTokensDetailsCacheWriteTokensDetails,
    OutputTokensDetails,
    ResponseUsage,
)

from homechef.config import Settings
from homechef.llm import client as llm
from homechef.llm.azure import AzureLLMClient
from homechef.llm.spend import FileSpendStore, MemorySpendStore, SpendMeter, call_cost, store_for
from tests.conftest import ADMIN_KEY


def _usage(tokens_in: int, tokens_out: int) -> SimpleNamespace:
    return SimpleNamespace(input_tokens=tokens_in, output_tokens=tokens_out)


def _response(text: str = "ok", usage: SimpleNamespace | None = None) -> Response:
    msg = ResponseOutputMessage(id="msg_1", type="message", role="assistant", status="completed",
                                content=[ResponseOutputText(type="output_text", text=text, annotations=[])])
    return Response.model_construct(id="resp_1", status="completed", output=[msg], incomplete_details=None,
                                    usage=usage)


class StubSDK:
    def __init__(self, results):
        self.calls: list[dict] = []
        self.results = list(results)
        self.responses = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.results.pop(0)


def _azure(meter: SpendMeter, results, **kw):
    base = dict(llm_mode="azure", azure_endpoint="https://demo.openai.azure.com", azure_api_key="k",
                deployment_chat="chat-dep", deployment_fast="fast-dep")
    base.update(kw)
    sdk = StubSDK(results)
    return AzureLLMClient(Settings(**base), llm.CallCounter(100), sdk_client=sdk, meter=meter), sdk


def test_meter_prices_usage_and_stops_at_the_budget():
    meter = SpendMeter(0.01)
    assert meter.record(_usage(1000, 500), 2.0, 10.0) == pytest.approx(0.007)  # 0.002 in + 0.005 out
    meter.check()  # still under
    meter.record(_usage(1000, 500), 2.0, 10.0)
    with pytest.raises(llm.LLMError) as err:
        meter.check()
    assert err.value.kind == "budget" and "budget" in err.value.user_message
    assert meter.snapshot()["calls"] == 2


def test_cache_writes_add_azure_surcharge_so_the_meter_is_never_below_the_bill():
    # The SDK's own usage object: cached and cache-write tokens are parts of input_tokens.
    usage = ResponseUsage(
        input_tokens=1000, output_tokens=100, total_tokens=1100,
        input_tokens_details=InputTokensDetails(
            cached_tokens=200, cache_write_tokens=400,
            cache_write_tokens_details=InputTokensDetailsCacheWriteTokensDetails(ttl_30m_tokens=300,
                                                                                ttl_12h_tokens=100)),
        output_tokens_details=OutputTokensDetails(reasoning_tokens=40))
    # 1000 in + 300 x 0.25 + 100 x 1.5 surcharge = 1225 input-priced tokens, plus 100 out.
    assert call_cost(usage, 2.0, 10.0) == pytest.approx((1225 * 2.0 + 100 * 10.0) / 1e6)
    # Worst case for the meter, every input token written to the cache (30 min): it equals Azure's bill.
    all_written = SimpleNamespace(input_tokens=1000, output_tokens=0,
                                  input_tokens_details=SimpleNamespace(cached_tokens=0, cache_write_tokens=1000))
    assert call_cost(all_written, 2.0, 10.0) == pytest.approx(1000 * 2.50 / 1e6)  # list price of a cache write
    meter = SpendMeter(5.0)
    assert meter.record(usage, 2.0, 10.0) == pytest.approx(0.00345)
    assert meter.snapshot()["spent_usd"] == pytest.approx(0.00345)
    # No details (older SDKs, tests): plain input and output only.
    assert call_cost(_usage(1000, 500), 2.0, 10.0) == pytest.approx(0.007)


def test_a_response_without_usage_counts_as_a_large_call():
    meter = SpendMeter(5.0)
    assert meter.record(None, 2.0, 10.0) == pytest.approx(0.08)  # 20k in + 4k out at chat prices


def test_azure_client_stops_calling_the_model_at_the_budget():
    meter = SpendMeter(0.005)
    client, sdk = _azure(meter, [_response("first", _usage(1000, 500)), _response("never sent")])
    assert client.respond("chat", "sys", [{"role": "user", "content": "hi"}]).text == "first"
    with pytest.raises(llm.LLMError) as err:
        client.respond("chat", "sys", [{"role": "user", "content": "again"}])
    assert err.value.kind == "budget"
    assert len(sdk.calls) == 1  # the refused call never reached Azure


def test_fast_and_chat_deployments_use_their_own_prices():
    meter = SpendMeter(100.0)
    client, _ = _azure(meter, [_response(usage=_usage(1_000_000, 0)), _response(usage=_usage(1_000_000, 0))])
    client.respond("brief", "sys", [{"role": "user", "content": "x"}])  # fast-dep: 0.10 per 1M input
    assert meter.spent_usd == pytest.approx(0.10)
    client.respond("chat", "sys", [{"role": "user", "content": "x"}])  # chat-dep: 2.00 per 1M input
    assert meter.spent_usd == pytest.approx(2.10)
    # Without a separate fast deployment every route is priced as chat (the safe side).
    shared, _ = _azure(SpendMeter(100.0), [], deployment_fast="chat-dep")
    assert shared.prices_for("chat-dep") == (2.00, 10.00)


def test_store_choice():
    assert isinstance(store_for("sqlite:///./data/homechef.db", use_cosmos=False), FileSpendStore)
    assert isinstance(store_for("sqlite:///:memory:", use_cosmos=False), MemorySpendStore)
    assert type(store_for("sqlite:///x.db", use_cosmos=True)).__name__ == "CosmosSpendStore"


def test_total_survives_restart_and_demo_reset(make_client, tmp_path):
    first = make_client()
    assert first.get("/api/health").json()["ai_spent_usd"] == 0.0
    llm.get_meter().record(_usage(100_000, 10_000), 2.0, 10.0)  # 0.30 USD
    assert (tmp_path / "llm-spend.json").exists()
    assert first.post("/api/demo/reset", headers={"X-Admin-Key": ADMIN_KEY}).json() == {"ok": True}
    assert first.get("/api/health").json()["ai_spent_usd"] == 0.3
    second = make_client()  # a new app (restart) loads the saved total
    assert second.get("/api/health").json()["ai_spent_usd"] == 0.3


def test_chat_shows_a_clear_message_when_the_budget_is_used_up(client):
    exhausted = SpendMeter(0.0)
    azure_client, sdk = _azure(exhausted, [])
    llm.set_client(azure_client)
    try:
        r = client.post("/api/chat", json={"conversation_id": None, "message": "hello"})
    finally:
        llm.set_client(None)
    assert r.status_code == 200
    assert r.json()["message"]["text"] == llm.MSG_BUDGET
    assert sdk.calls == []


def test_budget_settings_from_env(monkeypatch):
    monkeypatch.setenv("LLM_BUDGET_USD", "1.5")
    monkeypatch.setenv("LLM_PRICE_CHAT_IN", "abc")  # invalid: keep the default
    monkeypatch.setenv("LLM_PRICE_FAST_OUT", "-1")  # negative: keep the default
    s = Settings.from_env()
    assert s.budget_usd == 1.5 and s.price_chat_in == 2.00 and s.price_fast_out == 0.50

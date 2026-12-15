"""Azure OpenAI through the official openai SDK, Responses API on the v1 endpoint (contract 6.1).

Request shape (checked against the installed SDK, openai/resources/responses/responses.py):
    client.responses.create(model=deployment, instructions=..., input=[...], tools=[...],
                            previous_response_id=..., reasoning={"effort": ...})
Output items of type "function_call" carry name, arguments (a JSON string) and call_id;
Response.output_text joins the output_text parts of message items.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import openai

from ..config import Settings
from .client import CallCounter, LLMError, LLMResult, ToolCall, get_meter
from .spend import SpendMeter

log = logging.getLogger("homechef.llm.azure")


def _is_content_filter(exc: openai.APIStatusError) -> bool:
    if getattr(exc, "code", None) == "content_filter":
        return True
    text = f"{exc.body!r} {getattr(exc, 'message', '')}".lower()
    return "content_filter" in text or "content management policy" in text


def _is_reasoning_rejected(exc: openai.APIStatusError) -> bool:
    if getattr(exc, "param", None) == "reasoning" or str(getattr(exc, "param", "") or "").startswith("reasoning"):
        return True
    text = f"{exc.body!r} {getattr(exc, 'message', '')}".lower()
    return "reasoning" in text


class AzureLLMClient:
    mode = "azure"

    def __init__(self, settings: Settings, counter: CallCounter, sdk_client: Any | None = None,
                 meter: SpendMeter | None = None) -> None:
        self.settings = settings
        self.counter = counter
        self.meter = meter if meter is not None else get_meter()
        self._reasoning_unsupported: set[str] = set()
        if sdk_client is not None:
            self._sdk = sdk_client
        else:
            if not settings.azure_endpoint or not settings.azure_api_key:
                raise LLMError("config", "AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY are required")
            self._sdk = openai.OpenAI(
                base_url=f"{settings.azure_endpoint.rstrip('/')}/openai/v1/",
                api_key=settings.azure_api_key,
                timeout=60.0,
                max_retries=1,
            )

    def deployment_for(self, route: str) -> str:
        name = self.settings.deployment_chat if route == "chat" else (
            self.settings.deployment_fast or self.settings.deployment_chat)
        if not name:
            raise LLMError("config", "AZURE_OPENAI_DEPLOYMENT_CHAT is not set")
        return name

    def build_request(self, route: str, instructions: str, input_items: list[dict[str, Any]],
                      tools: list[dict[str, Any]] | None, previous_response_id: str | None) -> dict[str, Any]:
        deployment = self.deployment_for(route)
        kwargs: dict[str, Any] = {"model": deployment, "instructions": instructions, "input": input_items}
        if tools:
            kwargs["tools"] = tools
        if previous_response_id:
            kwargs["previous_response_id"] = previous_response_id
        effort = self.settings.reasoning_effort
        if effort and deployment not in self._reasoning_unsupported:
            kwargs["reasoning"] = {"effort": effort}
        return kwargs

    def prices_for(self, deployment: str) -> tuple[float, float]:
        """USD per 1M input / output tokens. A deployment shared by both routes is priced as chat."""
        s = self.settings
        if deployment == s.deployment_chat:
            return s.price_chat_in, s.price_chat_out
        return s.price_fast_in, s.price_fast_out

    def _create(self, kwargs: dict[str, Any]) -> Any:
        self.meter.check()
        self.counter.take()
        response = self._sdk.responses.create(**kwargs)
        self.meter.record(getattr(response, "usage", None), *self.prices_for(kwargs["model"]))
        return response

    def respond(self, route: str, instructions: str, input_items: list[dict[str, Any]],
                tools: list[dict[str, Any]] | None = None,
                previous_response_id: str | None = None) -> LLMResult:
        kwargs = self.build_request(route, instructions, input_items, tools, previous_response_id)
        try:
            try:
                response = self._create(kwargs)
            except openai.BadRequestError as exc:
                if _is_content_filter(exc):
                    raise
                if "reasoning" in kwargs and _is_reasoning_rejected(exc):
                    # The deployment does not accept the reasoning parameter: retry once without it.
                    log.warning("deployment %s rejected reasoning; retrying without it", kwargs["model"])
                    self._reasoning_unsupported.add(kwargs["model"])
                    kwargs.pop("reasoning", None)
                    response = self._create(kwargs)
                else:
                    raise
        except openai.BadRequestError as exc:
            if _is_content_filter(exc):
                raise LLMError("content_filter") from exc
            log.error("bad request to the model: %s", exc)
            raise LLMError("error", "bad_request") from exc
        except (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError,
                openai.InternalServerError) as exc:
            raise LLMError("busy", type(exc).__name__) from exc
        except openai.APIStatusError as exc:
            log.error("model call failed with status %s", exc.status_code)
            raise LLMError("busy" if exc.status_code >= 500 else "error", str(exc.status_code)) from exc
        return self.parse(response)

    @staticmethod
    def parse(response: Any) -> LLMResult:
        status = getattr(response, "status", None)
        calls: list[ToolCall] = []
        for item in getattr(response, "output", None) or []:
            if getattr(item, "type", None) == "function_call":
                try:
                    args = json.loads(item.arguments or "{}")
                except (TypeError, ValueError):
                    args = {"__invalid_json__": str(item.arguments)[:200]}
                if not isinstance(args, dict):
                    args = {"__invalid_json__": str(item.arguments)[:200]}
                calls.append(ToolCall(call_id=item.call_id, name=item.name, arguments=args))
        try:
            text = response.output_text or ""
        except Exception:  # noqa: BLE001 - defensive: odd output shapes
            text = ""
        if status == "incomplete":
            details = getattr(response, "incomplete_details", None)
            reason = getattr(details, "reason", None)
            if reason == "content_filter":
                raise LLMError("content_filter", f"incomplete: {reason}")
            if not (text or calls):
                # e.g. max_output_tokens spent on reasoning: not a safety refusal, so do not say so.
                raise LLMError("busy", f"incomplete: {reason}")
        if status == "failed":
            raise LLMError("busy", "failed")
        return LLMResult(text=text.strip(), tool_calls=calls, response_id=getattr(response, "id", None))

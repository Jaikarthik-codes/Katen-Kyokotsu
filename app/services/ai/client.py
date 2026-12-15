import os
from typing import Any, Protocol

import anthropic
from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.errors import ServiceUnavailable

TOOL_NAME = "submit_result"


class LLMClient(Protocol):
    def generate_json(self, *, system: str, user: str, schema: dict, max_tokens: int) -> dict: ...

    def generate_text(self, *, system: str, user: str, max_tokens: int) -> str: ...


def _unavailable(
    message: str = "AI is temporarily unavailable. Try again later.",
) -> ServiceUnavailable:
    return ServiceUnavailable(code="ai_unavailable", message=message)


class GatewayLLMClient:
    """Anthropic SDK pointed at the Vercel AI Gateway. Any failure becomes 503 ai_unavailable."""

    def __init__(self, api_key: str, base_url: str, model: str, timeout_s: float = 20.0) -> None:
        self._model = model
        # The SDK retries connection errors, 429 and 5xx; keep that to one retry so the
        # worst case stays near 2 x timeout.
        self._client = anthropic.Anthropic(
            api_key=api_key, base_url=base_url, timeout=timeout_s, max_retries=1
        )

    def _create(self, **kwargs: Any) -> anthropic.types.Message:
        try:
            message = self._client.messages.create(model=self._model, **kwargs)
        except anthropic.APIError as exc:  # status, connection and timeout errors
            raise _unavailable() from exc
        if message.stop_reason in ("max_tokens", "refusal"):
            raise _unavailable()
        return message

    def generate_json(self, *, system: str, user: str, schema: dict, max_tokens: int) -> dict:
        # tool_choice "auto" (not forced) because forced tool use is rejected by newer
        # models and when thinking is on; the system prompt tells the model to call the tool.
        message = self._create(
            max_tokens=max_tokens,
            system=f"{system}\n\nReturn your answer by calling the {TOOL_NAME} tool.",
            messages=[{"role": "user", "content": user}],
            tools=[
                {
                    "name": TOOL_NAME,
                    "description": "Submit the structured result.",
                    "input_schema": schema,
                }
            ],
            tool_choice={"type": "auto"},
        )
        for block in message.content:
            if (
                block.type == "tool_use"
                and block.name == TOOL_NAME
                and isinstance(block.input, dict)
            ):
                return block.input
        raise _unavailable()

    def generate_text(self, *, system: str, user: str, max_tokens: int) -> str:
        message = self._create(
            max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": user}]
        )
        text = "".join(b.text for b in message.content if b.type == "text").strip()
        if not text:
            raise _unavailable()
        return text


def get_llm_client(request: Request, settings: Settings = Depends(get_settings)) -> LLMClient:
    api_key = (
        request.headers.get("x-vercel-oidc-token")
        or os.environ.get("VERCEL_OIDC_TOKEN")
        or settings.ai_gateway_api_key
    )
    if not api_key:
        raise _unavailable("AI is not configured")
    return GatewayLLMClient(api_key, settings.ai_gateway_base_url, settings.ai_model)

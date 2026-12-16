import logging
import os
from typing import Any, Protocol

import anthropic
from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.errors import ServiceUnavailable

logger = logging.getLogger(__name__)

TOOL_NAME = "submit_result"
# Thinking stays adaptive: newer models reject `thinking: {"type": "disabled"}`. Low effort keeps
# it short, so a reply fits the timeout and its thinking leaves room in max_tokens.
EFFORT = "low"


class AIUnavailable(ServiceUnavailable):
    """503 ai_unavailable. `billable` says whether the gateway billed the failed call (it answered,
    but unusably). It decides whether the daily cap refunds the call (R20) and is never part of
    the error response."""

    def __init__(
        self, *, billable: bool, message: str = "AI is temporarily unavailable. Try again later."
    ) -> None:
        super().__init__(code="ai_unavailable", message=message)
        self.billable = billable


class LLMClient(Protocol):
    def generate_json(self, *, system: str, user: str, schema: dict, max_tokens: int) -> dict: ...

    def generate_text(self, *, system: str, user: str, max_tokens: int) -> str: ...


class GatewayLLMClient:
    """Anthropic SDK pointed at the Vercel AI Gateway. Any failure becomes AIUnavailable (503).

    Logs carry the exception class, HTTP status and stop_reason only: never keys, prompts or
    replies."""

    def __init__(self, api_key: str, base_url: str, model: str, timeout_s: float = 20.0) -> None:
        self._model = model
        # The SDK retries connection errors, 429 and 5xx; keep that to one retry so the
        # worst case stays near 2 x timeout.
        self._client = anthropic.Anthropic(
            api_key=api_key, base_url=base_url, timeout=timeout_s, max_retries=1
        )

    def _create(self, **kwargs: Any) -> anthropic.types.Message:
        try:
            message = self._client.messages.create(
                model=self._model, output_config={"effort": EFFORT}, **kwargs
            )
        except anthropic.APIStatusError as exc:  # refused or failed upstream: nothing billed
            logger.warning("AI call failed: %s (HTTP %s)", type(exc).__name__, exc.status_code)
            raise AIUnavailable(billable=False) from exc
        except anthropic.APIConnectionError as exc:  # no answer at all, timeouts included
            logger.warning("AI call failed: %s", type(exc).__name__)
            raise AIUnavailable(billable=False) from exc
        except anthropic.APIError as exc:  # an answer the SDK could not read
            logger.warning("AI call failed: %s", type(exc).__name__)
            raise AIUnavailable(billable=True) from exc
        if message.stop_reason in ("max_tokens", "refusal"):
            logger.warning("AI reply unusable: stop_reason=%s", message.stop_reason)
            raise AIUnavailable(billable=True)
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
        logger.warning("AI reply had no %s call (stop_reason=%s)", TOOL_NAME, message.stop_reason)
        raise AIUnavailable(billable=True)

    def generate_text(self, *, system: str, user: str, max_tokens: int) -> str:
        message = self._create(
            max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": user}]
        )
        text = "".join(b.text for b in message.content if b.type == "text").strip()
        if not text:
            logger.warning("AI reply had no text (stop_reason=%s)", message.stop_reason)
            raise AIUnavailable(billable=True)
        return text


def get_llm_client(request: Request, settings: Settings = Depends(get_settings)) -> LLMClient:
    api_key = (
        request.headers.get("x-vercel-oidc-token")
        or os.environ.get("VERCEL_OIDC_TOKEN")
        or settings.ai_gateway_api_key
    )
    if not api_key:
        raise AIUnavailable(billable=False, message="AI is not configured")
    return GatewayLLMClient(api_key, settings.ai_gateway_base_url, settings.ai_model)

import logging
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.core.errors import ServiceUnavailable
from app.services.ai.client import GatewayLLMClient

REQUEST = httpx2.Request("POST", "https://gw.example/v1/messages")
TOOL_BLOCK = SimpleNamespace(type="tool_use", name="submit_result", input={"a": 1})


def _client(create):
    c = GatewayLLMClient("secret-key", "https://gw.example", "anthropic/m")
    c._client = SimpleNamespace(messages=SimpleNamespace(create=create))
    return c


def _msg(content, stop_reason="end_turn"):
    return SimpleNamespace(content=content, stop_reason=stop_reason)


def _raising(exc):
    def create(**kw):
        raise exc

    return create


def _status_error(cls, status):
    return cls("upstream said no", response=httpx2.Response(status, request=REQUEST), body=None)


def test_json_from_tool_use():
    seen = {}

    def create(**kw):
        seen.update(kw)
        return _msg([TOOL_BLOCK], "tool_use")

    assert _client(create).generate_json(system="s", user="u", schema={}, max_tokens=5) == {"a": 1}
    assert seen["model"] == "anthropic/m" and seen["tool_choice"] == {"type": "auto"}


def test_every_call_asks_for_low_effort_and_leaves_thinking_alone():
    seen = []

    def create(**kw):
        seen.append(kw)
        return _msg([TOOL_BLOCK, SimpleNamespace(type="text", text="hi")])

    c = _client(create)
    c.generate_json(system="s", user="u", schema={}, max_tokens=5)
    c.generate_text(system="s", user="u", max_tokens=5)
    assert [kw["output_config"] for kw in seen] == [{"effort": "low"}] * 2
    # `thinking: {"type": "disabled"}` is a 400 on newer models; effort is the control.
    assert all("thinking" not in kw for kw in seen)


@pytest.mark.parametrize(
    "exc",
    [
        anthropic.APIConnectionError(request=REQUEST),
        anthropic.APITimeoutError(request=REQUEST),
        _status_error(anthropic.RateLimitError, 429),
        _status_error(anthropic.InternalServerError, 502),
        _status_error(anthropic.OverloadedError, 529),
    ],
    ids=["connection", "timeout", "429", "502", "529"],
)
def test_gateway_failures_are_not_billable(exc):
    with pytest.raises(ServiceUnavailable) as e:
        _client(_raising(exc)).generate_text(system="s", user="u", max_tokens=5)
    assert e.value.code == "ai_unavailable" and e.value.billable is False
    assert e.value.details is None


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_cut_off_or_refused_replies_are_billable(stop_reason):
    c = _client(lambda **kw: _msg([SimpleNamespace(type="text", text="partial")], stop_reason))
    with pytest.raises(ServiceUnavailable) as e:
        c.generate_text(system="s", user="u", max_tokens=5)
    assert e.value.code == "ai_unavailable" and e.value.billable is True


def test_unreadable_response_is_billable():
    exc = anthropic.APIResponseValidationError(httpx2.Response(200, request=REQUEST), None)
    with pytest.raises(ServiceUnavailable) as e:
        _client(_raising(exc)).generate_text(system="s", user="u", max_tokens=5)
    assert e.value.billable is True


def test_missing_tool_output_is_billable():
    c = _client(lambda **kw: _msg([SimpleNamespace(type="text", text="hi")]))
    with pytest.raises(ServiceUnavailable) as e:
        c.generate_json(system="s", user="u", schema={}, max_tokens=5)
    assert e.value.code == "ai_unavailable" and e.value.billable is True


def test_empty_text_is_billable():
    c = _client(lambda **kw: _msg([SimpleNamespace(type="text", text="  ")]))
    with pytest.raises(ServiceUnavailable) as e:
        c.generate_text(system="s", user="u", max_tokens=5)
    assert e.value.billable is True


def test_failures_are_logged_without_keys_prompts_or_payloads(caplog):
    prompts = {"system": "SYSTEM-PROMPT", "user": "USER-PROMPT", "max_tokens": 5}
    with caplog.at_level(logging.WARNING, logger="app.services.ai.client"):
        with pytest.raises(ServiceUnavailable):
            _client(_raising(_status_error(anthropic.RateLimitError, 429))).generate_text(**prompts)
        with pytest.raises(ServiceUnavailable):
            _client(lambda **kw: _msg([], "refusal")).generate_text(**prompts)
    first, second = (r.getMessage() for r in caplog.records)
    assert all(r.levelno == logging.WARNING for r in caplog.records)
    assert "RateLimitError" in first and "429" in first
    assert "refusal" in second
    for text in (first, second):
        assert "secret-key" not in text and "PROMPT" not in text and "said no" not in text


def test_text_joined():
    c = _client(lambda **kw: _msg([SimpleNamespace(type="text", text=" hello ")]))
    assert c.generate_text(system="s", user="u", max_tokens=5) == "hello"

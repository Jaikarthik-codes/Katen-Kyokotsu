from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.core.errors import ServiceUnavailable
from app.services.ai.client import GatewayLLMClient


def _client(create):
    c = GatewayLLMClient("k", "https://gw.example", "anthropic/m")
    c._client = SimpleNamespace(messages=SimpleNamespace(create=create))
    return c


def _msg(content, stop_reason="end_turn"):
    return SimpleNamespace(content=content, stop_reason=stop_reason)


def test_json_from_tool_use():
    block = SimpleNamespace(type="tool_use", name="submit_result", input={"a": 1})
    seen = {}

    def create(**kw):
        seen.update(kw)
        return _msg([block], "tool_use")

    assert _client(create).generate_json(system="s", user="u", schema={}, max_tokens=5) == {"a": 1}
    assert seen["model"] == "anthropic/m" and seen["tool_choice"] == {"type": "auto"}


def test_missing_tool_output_is_unavailable():
    c = _client(lambda **kw: _msg([SimpleNamespace(type="text", text="hi")]))
    with pytest.raises(ServiceUnavailable) as e:
        c.generate_json(system="s", user="u", schema={}, max_tokens=5)
    assert e.value.code == "ai_unavailable"


def test_sdk_error_is_unavailable():
    def create(**kw):
        raise anthropic.APIConnectionError(request=httpx2.Request("POST", "https://gw.example"))

    with pytest.raises(ServiceUnavailable):
        _client(create).generate_text(system="s", user="u", max_tokens=5)


def test_text_joined():
    c = _client(lambda **kw: _msg([SimpleNamespace(type="text", text=" hello ")]))
    assert c.generate_text(system="s", user="u", max_tokens=5) == "hello"

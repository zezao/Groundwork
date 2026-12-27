"""Egress and telemetry-off guarantees (spec §10.1, §13, §15).

CI never calls a real provider. These tests prove two things deterministically:
the gateway hands the transport exactly one configured target, and the LiteLLM
transport makes exactly one call, to the configured model/base URL, with the key
passed per call and every logging/telemetry/callback hook switched off.
"""

from __future__ import annotations

import socket
import sys
import types
from types import SimpleNamespace

import pytest
from llm_gateway_support import (
    CANARY_KEY,
    CANARY_PROMPT,
    PROBE,
    FakeTransport,
    make_registry,
    make_target,
    messages,
    no_sleep,
    payload_json,
)

from groundwork.llm_gateway import (
    CapabilityTier,
    GatewayErrorCategory,
    LiteLLMTransport,
    LLMGateway,
    ModelMessage,
    TransportError,
    TransportRequest,
)

_MODEL = "deepseek/deepseek-chat"
_BASE_URL = "https://api.deepseek.com"


def _fake_litellm(
    content: str = '{"ok": true}',
    reasoning_content: str | None = None,
) -> tuple[types.ModuleType, list[dict]]:
    calls: list[dict] = []

    async def acompletion(**kwargs: object) -> object:
        calls.append(kwargs)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=content,
                        reasoning_content=reasoning_content,
                    )
                )
            ],
            model=kwargs.get("model"),
        )

    module = types.ModuleType("litellm")
    module.acompletion = acompletion
    module.telemetry = True
    module.set_verbose = True
    module.suppress_debug_info = False
    module.turn_off_message_logging = False
    module.callbacks = [object()]
    module.success_callback = [object()]
    module.failure_callback = [object()]
    module.async_success_callback = [object()]
    module._async_success_callback = [object()]
    module.audit_log_callbacks = [object()]
    return module, calls


def _request() -> TransportRequest:
    return TransportRequest(
        provider_id="deepseek",
        model=_MODEL,
        api_key=CANARY_KEY,
        messages=(ModelMessage(role="user", content=CANARY_PROMPT),),
        base_url=_BASE_URL,
        response_format={"type": "json_object"},
        timeout_seconds=5.0,
    )


async def test_litellm_transport_forwards_reasoning_effort(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, calls = _fake_litellm()
    monkeypatch.setitem(sys.modules, "litellm", module)
    request = TransportRequest(
        provider_id="deepseek",
        model="deepseek/deepseek-flash",
        api_key=CANARY_KEY,
        messages=(ModelMessage(role="user", content=CANARY_PROMPT),),
        base_url=_BASE_URL,
        reasoning_effort="high",
        timeout_seconds=5.0,
    )

    await LiteLLMTransport().complete(request)

    assert calls[0]["reasoning_effort"] == "high"


async def test_litellm_transport_preserves_repair_continuation_between_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reasoning = "private provider reasoning"
    module, calls = _fake_litellm(reasoning_content=reasoning)
    monkeypatch.setitem(sys.modules, "litellm", module)
    transport = LiteLLMTransport()
    first_request = TransportRequest(
        provider_id="deepseek",
        model="deepseek/deepseek-flash",
        api_key=CANARY_KEY,
        messages=(ModelMessage(role="user", content=CANARY_PROMPT),),
        base_url=_BASE_URL,
        reasoning_effort="high",
        timeout_seconds=5.0,
    )

    first_response = await transport.complete(first_request)
    assert first_response.repair_continuation is not None
    assert reasoning not in repr(first_response)
    assert reasoning not in repr(first_response.repair_continuation)

    repair_request = TransportRequest(
        provider_id="deepseek",
        model="deepseek/deepseek-flash",
        api_key=CANARY_KEY,
        messages=(
            ModelMessage(role="user", content=CANARY_PROMPT),
            ModelMessage(role="assistant", content='{"partial": true}'),
            ModelMessage(role="user", content="repair the output"),
        ),
        base_url=_BASE_URL,
        reasoning_effort="high",
        timeout_seconds=5.0,
        repair_continuation=first_response.repair_continuation,
    )

    await transport.complete(repair_request)

    assistant_payload = calls[1]["messages"][1]
    assert assistant_payload["content"] == '{"partial": true}'
    assert assistant_payload["reasoning_content"] == reasoning
    assert "reasoning_content" not in calls[1]["messages"][0]
    assert "reasoning_content" not in calls[1]["messages"][2]
    assert reasoning not in repr(repair_request)


async def test_litellm_transport_omits_empty_reasoning_continuation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, calls = _fake_litellm(reasoning_content="")
    monkeypatch.setitem(sys.modules, "litellm", module)

    response = await LiteLLMTransport().complete(_request())

    assert response.repair_continuation is None
    assert "reasoning_content" not in calls[0]["messages"][0]


async def test_litellm_transport_omits_reasoning_effort_when_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, calls = _fake_litellm()
    monkeypatch.setitem(sys.modules, "litellm", module)

    await LiteLLMTransport().complete(_request())

    assert "reasoning_effort" not in calls[0]


async def test_litellm_transport_makes_one_call_to_the_configured_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, calls = _fake_litellm()
    monkeypatch.setitem(sys.modules, "litellm", module)

    response = await LiteLLMTransport().complete(_request())

    assert response.content == '{"ok": true}'
    assert len(calls) == 1
    call = calls[0]
    assert call["model"] == _MODEL
    assert call["base_url"] == _BASE_URL
    assert call["api_key"] == CANARY_KEY
    assert call["timeout"] == 5.0
    assert call["max_retries"] == 0
    assert call["response_format"] == {"type": "json_object"}
    # The key is passed per call, never smuggled through the messages.
    assert CANARY_KEY not in repr(call["messages"])


async def test_litellm_telemetry_and_callbacks_are_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, _ = _fake_litellm()
    monkeypatch.setitem(sys.modules, "litellm", module)

    await LiteLLMTransport().complete(_request())

    assert module.telemetry is False
    assert module.set_verbose is False
    assert module.suppress_debug_info is True
    assert module.turn_off_message_logging is True
    assert module.callbacks == []
    assert module.success_callback == []
    assert module.failure_callback == []
    assert module.async_success_callback == []
    assert module._async_success_callback == []
    assert module.audit_log_callbacks == []


async def test_transport_layer_opens_no_network_connection_itself(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, _ = _fake_litellm()
    monkeypatch.setitem(sys.modules, "litellm", module)
    attempts: list[object] = []

    def guard(sock: object, address: object) -> None:
        attempts.append(address)
        raise AssertionError("the transport layer must not connect on its own")

    monkeypatch.setattr(socket.socket, "connect", guard, raising=True)
    await LiteLLMTransport().complete(_request())
    assert attempts == []


async def test_missing_litellm_is_a_normalized_unavailable_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "litellm", None)

    with pytest.raises(TransportError) as raised:
        await LiteLLMTransport().complete(_request())

    assert raised.value.category is GatewayErrorCategory.PROVIDER_UNAVAILABLE
    assert raised.value.retryable is False
    assert CANARY_KEY not in str(raised.value)


async def test_provider_exception_text_is_not_forwarded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict] = []

    async def acompletion(**kwargs: object) -> object:
        calls.append(kwargs)
        raise AuthenticationError(f"key {CANARY_KEY} prompt {CANARY_PROMPT}")

    module = types.ModuleType("litellm")
    module.acompletion = acompletion
    monkeypatch.setitem(sys.modules, "litellm", module)

    with pytest.raises(TransportError) as raised:
        await LiteLLMTransport().complete(_request())

    assert raised.value.category is GatewayErrorCategory.AUTHENTICATION
    assert CANARY_KEY not in str(raised.value)
    assert CANARY_PROMPT not in str(raised.value)
    assert CANARY_KEY not in repr(raised.value)


class AuthenticationError(Exception):
    pass


async def test_gateway_targets_only_the_configured_endpoint() -> None:
    transport = FakeTransport([payload_json(PROBE), payload_json(PROBE)])
    gateway = LLMGateway(
        transport,
        make_registry(CapabilityTier.B),
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )
    target = make_target()

    await gateway.generate_deep_dive_probe(target, messages())
    await gateway.generate_deep_dive_probe(target, messages())

    assert {request.base_url for request in transport.requests} == {
        "https://api.example.test/v1"
    }
    assert {request.model for request in transport.requests} == {"test/m"}

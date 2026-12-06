"""Named operations return the expected validated contract models (spec §10.1)."""

from __future__ import annotations

import pytest
from llm_gateway_support import (
    CLARIFICATION,
    FOLLOWUP,
    JUDGE,
    PROBE,
    FakeTransport,
    make_registry,
    make_target,
    messages,
    no_sleep,
    payload_json,
)

from groundwork.contracts import FollowUpResult, JudgeOutput, ProbeGenerationResult
from groundwork.llm_gateway import (
    CapabilityTier,
    ClarificationAnswerResult,
    GatewayError,
    GatewayErrorCategory,
    LLMGateway,
    ModelTarget,
    OperationName,
)


def _gateway(responses: list[str | Exception]) -> tuple[LLMGateway, FakeTransport]:
    transport = FakeTransport(responses)
    gateway = LLMGateway(
        transport,
        make_registry(CapabilityTier.B),
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )
    return gateway, transport


async def test_all_four_named_operations() -> None:
    gateway, transport = _gateway(
        [
            payload_json(CLARIFICATION),
            payload_json(PROBE),
            payload_json(FOLLOWUP),
            payload_json(JUDGE),
        ]
    )
    target = make_target()

    clarification = await gateway.answer_clarification(target, messages())
    probe = await gateway.generate_deep_dive_probe(target, messages())
    followup = await gateway.continue_deep_dive(target, messages())
    judge = await gateway.evaluate_revision(target, messages())

    assert isinstance(clarification.value, ClarificationAnswerResult)
    assert isinstance(probe.value, ProbeGenerationResult)
    assert isinstance(followup.value, FollowUpResult)
    assert isinstance(judge.value, JudgeOutput)

    assert clarification.metadata.operation is OperationName.ANSWER_CLARIFICATION
    assert probe.metadata.operation is OperationName.GENERATE_DEEP_DIVE_PROBE
    assert followup.metadata.operation is OperationName.CONTINUE_DEEP_DIVE
    assert judge.metadata.operation is OperationName.EVALUATE_REVISION
    assert len(transport.requests) == 4


async def test_unknown_provider_is_unavailable() -> None:
    gateway, _ = _gateway([payload_json(PROBE)])
    target = ModelTarget(provider_id="missing", model="m", api_key="k")

    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(target, messages())

    assert raised.value.category is GatewayErrorCategory.PROVIDER_UNAVAILABLE


def _disabled_registry():
    registry = make_registry(CapabilityTier.B)
    payload = registry.model_dump()
    payload["providers"][0]["enabled"] = False
    from groundwork.llm_gateway import ProviderRegistry

    return ProviderRegistry.model_validate(payload)


async def test_disabled_provider_is_unavailable() -> None:
    transport = FakeTransport([payload_json(PROBE)])
    gateway = LLMGateway(
        transport,
        _disabled_registry(),
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )

    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(make_target(), messages())

    assert raised.value.category is GatewayErrorCategory.PROVIDER_UNAVAILABLE


@pytest.mark.parametrize(
    "base_url", ["ftp://api.example.test", "https://", "not a url"]
)
async def test_invalid_base_url_is_rejected(base_url: str) -> None:
    gateway, transport = _gateway([payload_json(PROBE)])
    target = ModelTarget(
        provider_id="test", model="m", api_key="k", base_url=base_url
    )

    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(target, messages())

    assert raised.value.category is GatewayErrorCategory.PROVIDER_UNAVAILABLE
    assert transport.requests == []


async def test_blank_model_is_unsupported() -> None:
    gateway, transport = _gateway([payload_json(PROBE)])
    target = ModelTarget(provider_id="test", model="   ", api_key="k")

    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(target, messages())

    assert raised.value.category is GatewayErrorCategory.UNSUPPORTED_CAPABILITY
    assert transport.requests == []

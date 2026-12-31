"""Standardized model-level generation settings (spec §10.1, §10.10, §10.11).

Every named operation resolves the same model-level completion budget and
reasoning effort, because thinking tokens count against the completion budget
and a per-operation constant can truncate structured JSON. These tests pin the
shared resolver and prove all four gateway operations apply it.
"""

from __future__ import annotations

import pytest
from llm_gateway_support import (
    CLARIFICATION,
    FOLLOWUP,
    JUDGE,
    PROBE,
    FakeTransport,
    no_sleep,
    payload_json,
)

from groundwork.llm_gateway import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    CapabilityTier,
    LLMGateway,
    ModelMessage,
    ModelTarget,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
    resolve_generation_settings,
)

CANARY_KEY = "sk-canary-generation-budget-0123456789-do-not-log"


def _target(model: str, *, reasoning_effort: str | None = None) -> ModelTarget:
    return ModelTarget(
        provider_id="test",
        model=model,
        api_key=CANARY_KEY,
        reasoning_effort=reasoning_effort,
    )


def _registry(*models: ProviderModel) -> ProviderRegistry:
    return ProviderRegistry(
        schema_version=1,
        providers=[
            ProviderEntry(
                provider_id="test",
                display_name="Test Provider",
                litellm_model_prefix="test/",
                credential_fields=["api_key"],
                default_capability_tier=CapabilityTier.B,
                models=list(models),
            )
        ],
    )


def _reasoning_model() -> ProviderModel:
    return ProviderModel(
        model_id="reasoner",
        display_name="Reasoning Model",
        capability_tier=CapabilityTier.B,
        reasoning_effort="high",
        max_output_tokens=32_768,
    )


def _chat_model() -> ProviderModel:
    return ProviderModel(
        model_id="chat",
        display_name="Chat Model",
        capability_tier=CapabilityTier.B,
    )


def test_reasoning_model_selects_headroom_and_effort() -> None:
    settings = resolve_generation_settings(
        _target("reasoner"), _registry(_reasoning_model(), _chat_model())
    )

    assert settings.max_output_tokens == 32_768
    assert settings.reasoning_effort == "high"


def test_non_reasoning_model_keeps_the_default_budget() -> None:
    settings = resolve_generation_settings(
        _target("chat"), _registry(_reasoning_model(), _chat_model())
    )

    assert settings.max_output_tokens == DEFAULT_MAX_OUTPUT_TOKENS
    assert settings.reasoning_effort is None


def test_unlisted_model_keeps_the_default_budget() -> None:
    settings = resolve_generation_settings(
        _target("unknown"), _registry(_reasoning_model())
    )

    assert settings.max_output_tokens == DEFAULT_MAX_OUTPUT_TOKENS
    assert settings.reasoning_effort is None


def test_explicit_overrides_win_over_registry_capability() -> None:
    settings = resolve_generation_settings(
        _target("reasoner"),
        _registry(_reasoning_model()),
        max_output_tokens=8_192,
        reasoning_effort="low",
    )

    assert settings.max_output_tokens == 8_192
    assert settings.reasoning_effort == "low"


def test_resolved_target_effort_wins_over_registry_capability() -> None:
    settings = resolve_generation_settings(
        _target("reasoner", reasoning_effort="max"),
        _registry(_reasoning_model()),
    )

    assert settings.reasoning_effort == "max"
    assert settings.max_output_tokens == 32_768


def test_non_positive_override_is_rejected() -> None:
    with pytest.raises(ValueError):
        resolve_generation_settings(
            _target("reasoner"),
            _registry(_reasoning_model()),
            max_output_tokens=0,
        )


async def test_all_named_operations_use_the_same_resolved_settings() -> None:
    transport = FakeTransport(
        [
            payload_json(CLARIFICATION),
            payload_json(PROBE),
            payload_json(FOLLOWUP),
            payload_json(JUDGE),
        ]
    )
    registry = _registry(_reasoning_model())
    gateway = LLMGateway(
        transport,
        registry,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )
    target = _target("reasoner")

    await gateway.answer_clarification(target, _messages())
    await gateway.generate_deep_dive_probe(target, _messages())
    await gateway.continue_deep_dive(target, _messages())
    await gateway.evaluate_revision(target, _messages())

    assert len(transport.requests) == 4
    for request in transport.requests:
        assert request.max_tokens == 32_768
        assert request.reasoning_effort == "high"


async def test_repair_reuses_the_resolved_model_settings() -> None:
    transport = FakeTransport(["", payload_json(CLARIFICATION)])
    registry = _registry(_reasoning_model())
    gateway = LLMGateway(
        transport,
        registry,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )

    await gateway.answer_clarification(_target("reasoner"), _messages())

    assert len(transport.requests) == 2
    for request in transport.requests:
        assert request.max_tokens == 32_768
        assert request.reasoning_effort == "high"


async def test_explicit_call_and_target_overrides_still_work() -> None:
    transport = FakeTransport([payload_json(CLARIFICATION)])
    registry = _registry(_reasoning_model())
    gateway = LLMGateway(
        transport,
        registry,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )

    await gateway.answer_clarification(
        _target("reasoner", reasoning_effort="low"),
        _messages(),
        max_tokens=4_096,
    )

    request = transport.requests[0]
    assert request.max_tokens == 4_096
    assert request.reasoning_effort == "low"


async def test_unconfigured_model_gets_the_model_neutral_fallback() -> None:
    transport = FakeTransport([payload_json(CLARIFICATION)])
    registry = _registry(_chat_model())
    gateway = LLMGateway(
        transport,
        registry,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )

    await gateway.answer_clarification(_target("chat"), _messages())

    request = transport.requests[0]
    assert request.max_tokens == DEFAULT_MAX_OUTPUT_TOKENS
    assert request.reasoning_effort is None


def _messages() -> tuple[ModelMessage, ...]:
    return (
        ModelMessage(role="system", content="You are the interviewer."),
        ModelMessage(role="user", content="A candidate question."),
    )

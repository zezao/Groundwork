"""Model-aware judge budget and reasoning effort (spec §10.1, §10.10, §10.11).

The judge must not run a reasoning model under the 4,096-token budget that is
enough for a non-reasoning model, because thinking tokens count against the
completion budget. These tests pin the derivation from the provider registry so
the product path and the calibration runner share one source of truth.
"""

from __future__ import annotations

from groundwork.evaluation.judge import judge_generation_settings
from groundwork.evaluation.prompt import MAX_JUDGE_TOKENS
from groundwork.llm_gateway import (
    CapabilityTier,
    ModelTarget,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
)

CANARY_KEY = "sk-canary-judge-budget-0123456789-do-not-log"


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
    settings = judge_generation_settings(
        _target("reasoner"), _registry(_reasoning_model(), _chat_model())
    )

    assert settings.max_output_tokens == 32_768
    assert settings.reasoning_effort == "high"


def test_non_reasoning_model_keeps_the_default_budget() -> None:
    settings = judge_generation_settings(
        _target("chat"), _registry(_reasoning_model(), _chat_model())
    )

    assert settings.max_output_tokens == MAX_JUDGE_TOKENS
    assert settings.reasoning_effort is None


def test_unlisted_model_keeps_the_default_budget() -> None:
    settings = judge_generation_settings(
        _target("unknown"), _registry(_reasoning_model())
    )

    assert settings.max_output_tokens == MAX_JUDGE_TOKENS
    assert settings.reasoning_effort is None


def test_explicit_overrides_win_over_registry_capability() -> None:
    settings = judge_generation_settings(
        _target("reasoner"),
        _registry(_reasoning_model()),
        max_output_tokens=8_192,
        reasoning_effort="low",
    )

    assert settings.max_output_tokens == 8_192
    assert settings.reasoning_effort == "low"


def test_resolved_target_effort_wins_over_registry_capability() -> None:
    settings = judge_generation_settings(
        _target("reasoner", reasoning_effort="max"),
        _registry(_reasoning_model()),
    )

    assert settings.reasoning_effort == "max"
    assert settings.max_output_tokens == 32_768

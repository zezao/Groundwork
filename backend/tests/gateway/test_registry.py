"""Provider registry: DeepSeek + Custom, tiers, and validation (spec §10.1)."""

from __future__ import annotations

import json

import pytest
from llm_gateway_support import make_registry
from pydantic import ValidationError

from groundwork.llm_gateway import (
    CapabilityTier,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
    get_registry,
    load_registry,
)


def test_default_registry_ships_deepseek_and_custom() -> None:
    registry = get_registry()
    deepseek = registry.get("deepseek")
    assert deepseek.enabled is True
    assert deepseek.is_custom is False
    assert deepseek.litellm_model_prefix == "deepseek/"
    assert deepseek.model_string("deepseek-chat") == "deepseek/deepseek-chat"

    custom = registry.get("custom")
    assert custom.is_custom is True
    assert custom.enabled is True
    assert custom.model_string("openai/gpt-4o-mini") == "openai/gpt-4o-mini"


def test_deepseek_is_tier_b_per_documented_structured_output() -> None:
    registry = get_registry()
    deepseek = registry.get("deepseek")
    assert deepseek.capability_tier("deepseek-chat") is CapabilityTier.B
    # An unlisted model falls back to the provider default instead of guessing.
    assert deepseek.capability_tier("future-model") is CapabilityTier.B


def test_deepseek_flash_is_registered_at_tier_b() -> None:
    registry = get_registry()
    deepseek = registry.get("deepseek")
    assert deepseek.model_string("deepseek-flash") == "deepseek/deepseek-flash"
    assert deepseek.capability_tier("deepseek-flash") is CapabilityTier.B


def test_deepseek_flash_is_the_suggested_model() -> None:
    deepseek = get_registry().get("deepseek")
    suggested = [model.model_id for model in deepseek.models if model.suggested]
    assert suggested == ["deepseek-flash"]
    # deepseek-chat remains a selectable legacy entry until it is removed.
    assert "deepseek-chat" in {model.model_id for model in deepseek.models}


def test_reasoning_capability_data_is_read_per_model() -> None:
    deepseek = get_registry().get("deepseek")

    assert deepseek.reasoning_effort("deepseek-flash") == "high"
    assert deepseek.max_output_tokens("deepseek-flash") == 65_536
    # A reasoning model that thinks by default still gets output headroom but
    # does not need the product to request an effort.
    assert deepseek.reasoning_effort("deepseek-reasoner") is None
    assert deepseek.max_output_tokens("deepseek-reasoner") == 65_536
    # A non-reasoning model sends no effort and records its own output budget.
    assert deepseek.reasoning_effort("deepseek-chat") is None
    assert deepseek.max_output_tokens("deepseek-chat") == 4_096
    # Unlisted models carry no capability data.
    assert deepseek.reasoning_effort("future-model") is None
    assert deepseek.max_output_tokens("future-model") is None


def test_model_capability_rejects_a_non_positive_output_budget() -> None:
    with pytest.raises(ValidationError):
        ProviderModel(
            model_id="m",
            display_name="M",
            capability_tier=CapabilityTier.B,
            max_output_tokens=0,
        )


def test_custom_defaults_to_tier_c() -> None:
    custom = get_registry().get("custom")
    assert custom.capability_tier("some-local-model") is CapabilityTier.C


def test_model_string_is_not_double_prefixed() -> None:
    deepseek = get_registry().get("deepseek")
    assert (
        deepseek.model_string("deepseek/deepseek-chat") == "deepseek/deepseek-chat"
    )


def test_unknown_provider_raises() -> None:
    with pytest.raises(KeyError):
        get_registry().get("nope")


def test_registry_rejects_duplicate_provider_ids() -> None:
    entry = ProviderEntry(
        provider_id="dup",
        display_name="Duplicate",
        litellm_model_prefix="dup/",
        credential_fields=["api_key"],
    )
    with pytest.raises(ValidationError):
        ProviderRegistry(schema_version=1, providers=[entry, entry])


def test_provider_id_cannot_escape_a_path() -> None:
    with pytest.raises(ValidationError):
        ProviderEntry(
            provider_id="../evil",
            display_name="Evil",
            litellm_model_prefix="evil/",
            credential_fields=["api_key"],
        )


def test_custom_entry_cannot_define_models() -> None:
    with pytest.raises(ValidationError):
        ProviderEntry(
            provider_id="custom2",
            display_name="Custom",
            litellm_model_prefix="",
            credential_fields=["api_key"],
            is_custom=True,
            models=[ProviderModel(model_id="x", display_name="X", capability_tier="C")],
        )


def test_non_custom_prefix_must_end_with_slash() -> None:
    with pytest.raises(ValidationError):
        ProviderEntry(
            provider_id="bad",
            display_name="Bad",
            litellm_model_prefix="bad",
            credential_fields=["api_key"],
        )


def test_load_registry_reads_data_file(tmp_path) -> None:
    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "providers": [
                    {
                        "provider_id": "tier_a",
                        "display_name": "Tier A",
                        "litellm_model_prefix": "a/",
                        "credential_fields": ["api_key"],
                        "default_capability_tier": "A",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    registry = load_registry(path)
    assert registry.get("tier_a").capability_tier("x") is CapabilityTier.A


def test_registry_tier_override_is_readable() -> None:
    registry = make_registry(CapabilityTier.A)
    assert registry.get("test").capability_tier("m") is CapabilityTier.A

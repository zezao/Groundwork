"""Checked-in provider registry (spec §10.1).

The registry is data, not code: adding a provider is an entry here plus
documentation. V1 ships DeepSeek, enabled, plus the validated Custom entry for
an OpenAI-compatible or local endpoint. Capability tiers A/B/C are recorded per
model so the gateway can pick the highest reliable structured-output mechanism.
"""

from __future__ import annotations

import json
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

#: Same rule as the secrets module so a provider ID can never become a path.
PROVIDER_ID_PATTERN = r"^[a-z0-9][a-z0-9_-]{0,39}$"

REGISTRY_PATH = Path(__file__).with_name("providers.json")


class CapabilityTier(StrEnum):
    """Structured-output mechanism available to a provider/model (§10.1)."""

    #: Native JSON-schema response format.
    A = "A"
    #: JSON-object mode, with the schema and an example in the prompt.
    B = "B"
    #: Prompt-only JSON instructions.
    C = "C"


class RegistryModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ProviderModel(RegistryModel):
    model_id: str = Field(min_length=1, max_length=200)
    display_name: str = Field(min_length=1, max_length=200)
    capability_tier: CapabilityTier
    suggested: bool = False
    #: Reasoning/thinking effort the product should request for this model.
    #: ``None`` means no effort is sent and the provider default applies.
    reasoning_effort: str | None = Field(default=None, min_length=1, max_length=40)
    #: Completion budget (including any thinking tokens) for every operation
    #: using this model. ``None`` falls back to the gateway's model-neutral
    #: ``DEFAULT_MAX_OUTPUT_TOKENS``.
    max_output_tokens: int | None = Field(default=None, ge=1)


class ProviderEntry(RegistryModel):
    provider_id: str = Field(pattern=PROVIDER_ID_PATTERN)
    display_name: str = Field(min_length=1, max_length=200)
    #: LiteLLM model prefix (for example ``deepseek/``). Empty for Custom.
    litellm_model_prefix: str = Field(max_length=100)
    credential_fields: list[str] = Field(min_length=1, max_length=8)
    allow_custom_base_url: bool = False
    default_base_url: str | None = Field(default=None, max_length=2_000)
    default_capability_tier: CapabilityTier = CapabilityTier.C
    is_custom: bool = False
    enabled: bool = True
    models: list[ProviderModel] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def _validate_entry(self) -> ProviderEntry:
        if self.is_custom:
            if self.litellm_model_prefix:
                raise ValueError("a custom entry must not define a model prefix")
            if self.models:
                raise ValueError("a custom entry's models are supplied by the user")
        else:
            if not self.litellm_model_prefix.endswith("/"):
                raise ValueError("litellm_model_prefix must end with '/'")
        model_ids = [model.model_id for model in self.models]
        if len(model_ids) != len(set(model_ids)):
            raise ValueError("model ids must be unique within a provider")
        return self

    def model_string(self, model_id: str) -> str:
        """Return the LiteLLM model string for this provider and model."""

        model_id = model_id.strip()
        if not model_id:
            raise ValueError("model id must not be blank")
        if self.is_custom:
            return model_id
        prefix = self.litellm_model_prefix
        if model_id.startswith(prefix):
            return model_id
        return f"{prefix}{model_id}"

    def capability_tier(self, model_id: str) -> CapabilityTier:
        """Return the recorded tier, falling back to the provider default."""

        model = self._model_entry(model_id)
        if model is None:
            return self.default_capability_tier
        return model.capability_tier

    def reasoning_effort(self, model_id: str) -> str | None:
        """Return the recorded reasoning effort for a model, if any.

        Only models listed in the registry carry capability data; an unlisted
        model (including every Custom model) sends no effort.
        """

        model = self._model_entry(model_id)
        return None if model is None else model.reasoning_effort

    def max_output_tokens(self, model_id: str) -> int | None:
        """Return the recorded output budget for a model, if any.

        An unlisted model returns ``None`` so the gateway applies its
        model-neutral fallback budget.
        """

        model = self._model_entry(model_id)
        return None if model is None else model.max_output_tokens

    def _model_entry(self, model_id: str) -> ProviderModel | None:
        bare = model_id.strip()
        for model in self.models:
            if model.model_id == bare:
                return model
        return None


class ProviderRegistry(RegistryModel):
    schema_version: int = Field(default=1, ge=1)
    providers: list[ProviderEntry] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _validate_registry(self) -> ProviderRegistry:
        ids = [provider.provider_id for provider in self.providers]
        if len(ids) != len(set(ids)):
            raise ValueError("provider ids must be unique")
        return self

    def find(self, provider_id: str) -> ProviderEntry | None:
        for provider in self.providers:
            if provider.provider_id == provider_id:
                return provider
        return None

    def get(self, provider_id: str) -> ProviderEntry:
        entry = self.find(provider_id)
        if entry is None:
            raise KeyError(provider_id)
        return entry

    @property
    def enabled(self) -> list[ProviderEntry]:
        return [provider for provider in self.providers if provider.enabled]

    @property
    def custom(self) -> ProviderEntry | None:
        for provider in self.providers:
            if provider.is_custom:
                return provider
        return None


def load_registry(path: Path | str | None = None) -> ProviderRegistry:
    """Load and validate the checked-in registry."""

    registry_path = Path(path) if path is not None else REGISTRY_PATH
    payload = json.loads(registry_path.read_text(encoding="utf-8"))
    return ProviderRegistry.model_validate(payload)


@lru_cache(maxsize=1)
def get_registry() -> ProviderRegistry:
    """Return the process-wide registry, loaded once."""

    return load_registry()

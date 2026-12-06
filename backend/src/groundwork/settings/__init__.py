"""Settings module (spec §8, §10.1, §11).

Owns non-secret application settings: active provider and model, optional
evaluation-model override, per-provider base URL, and configured/not-configured
status. Provider keys are never stored here; they live in the secrets module.
"""

from .service import (
    InvalidSettingsValue,
    LLMSettings,
    NotConfiguredError,
    ProviderStatus,
    SettingsError,
    SettingsService,
)

__all__ = [
    "InvalidSettingsValue",
    "LLMSettings",
    "NotConfiguredError",
    "ProviderStatus",
    "SettingsError",
    "SettingsService",
]

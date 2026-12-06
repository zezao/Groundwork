"""Per-provider secret files module (spec §11).

Owns atomic read/write/delete of one credential file per provider, file
permissions, and provider-ID validation. Keys never enter SQLite, logs,
errors, exports, prompts, fixtures, or the repository.
"""

from .store import (
    PROVIDER_ID_PATTERN,
    SECRET_FILE_SCHEMA_VERSION,
    InvalidApiKey,
    InvalidProviderId,
    ProviderCredential,
    SecretFileError,
    SecretNotFound,
    SecretStore,
    SecretStoreError,
    SecretWriteError,
    validate_provider_id,
)

__all__ = [
    "PROVIDER_ID_PATTERN",
    "SECRET_FILE_SCHEMA_VERSION",
    "InvalidApiKey",
    "InvalidProviderId",
    "ProviderCredential",
    "SecretFileError",
    "SecretNotFound",
    "SecretStore",
    "SecretStoreError",
    "SecretWriteError",
    "validate_provider_id",
]

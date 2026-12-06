"""Per-provider credential files (spec §11).

Layout: ``<secrets_dir>/providers/<provider_id>.json``. Each file holds a
schema version and the provider's credential fields; V1 supports a single
``api_key`` field. The store owns provider-ID validation, restrictive
permissions where the platform supports them, and atomic replacement so a
failed write cannot damage a previously valid credential.

The key is read only when a caller is about to make a request to that provider.
Nothing here caches a key in a module global, an environment variable, or a log
record. Error messages name the provider at most; they never include the key or
the file contents, which is why parse and validation failures are re-raised
without their original exception.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

#: Version of the on-disk credential schema. Bumping it is a secret-management
#: change and needs the review gate in spec §17.5.
SECRET_FILE_SCHEMA_VERSION: Final[int] = 1

#: Same rule as the provider registry (spec §10.1, §11), so a provider ID can
#: never become a path traversal.
PROVIDER_ID_PATTERN: Final[str] = r"^[a-z0-9][a-z0-9_-]{0,39}$"

_PROVIDER_ID = re.compile(PROVIDER_ID_PATTERN)
_PROVIDERS_DIRNAME: Final[str] = "providers"
_MAX_API_KEY_LENGTH: Final[int] = 20_000


class SecretStoreError(Exception):
    """Base class for safe credential-store failures.

    Subclass messages never contain the API key or credential-file contents.
    """


class InvalidProviderId(SecretStoreError):
    """A provider ID that could escape the providers directory or is malformed."""

    def __init__(self) -> None:
        super().__init__(
            "invalid provider id: it must match "
            f"{PROVIDER_ID_PATTERN} (lowercase letters, digits, '-' or '_', "
            "starting with a letter or digit, at most 40 characters)"
        )


class InvalidApiKey(SecretStoreError):
    """A blank, non-text, or multiline API key."""

    def __init__(self) -> None:
        super().__init__("api key must be non-empty text on a single line")


class SecretNotFound(SecretStoreError):
    """No credential file exists for the requested provider."""

    def __init__(self, provider_id: str) -> None:
        self.provider_id = provider_id
        super().__init__(f"no stored api key for provider {provider_id!r}")


class SecretFileError(SecretStoreError):
    """A credential file exists but cannot be used safely."""

    def __init__(self, provider_id: str, detail: str) -> None:
        self.provider_id = provider_id
        super().__init__(f"credential file for provider {provider_id!r} is {detail}")


class SecretWriteError(SecretStoreError):
    """A credential file could not be written or deleted."""

    def __init__(self, provider_id: str) -> None:
        self.provider_id = provider_id
        super().__init__(
            f"could not update the credential file for provider {provider_id!r}"
        )


class ProviderCredential(BaseModel):
    """The validated on-disk shape of one provider credential file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int = Field(default=SECRET_FILE_SCHEMA_VERSION, ge=1)
    #: ``SecretStr`` masks the value from ``repr`` and model dumps by default.
    api_key: SecretStr


def validate_provider_id(provider_id: object) -> str:
    """Return ``provider_id`` when it is safe to use as a file stem.

    Raises :class:`InvalidProviderId` for anything else, including path
    traversal, separators, uppercase characters, leading punctuation, and
    over-long values.
    """

    if not isinstance(provider_id, str) or _PROVIDER_ID.fullmatch(provider_id) is None:
        raise InvalidProviderId()
    return provider_id


class SecretStore:
    """Read, write, and delete one credential file per provider."""

    def __init__(self, secrets_dir: Path | str) -> None:
        self._secrets_dir = Path(secrets_dir)

    @property
    def secrets_dir(self) -> Path:
        return self._secrets_dir

    @property
    def providers_dir(self) -> Path:
        return self._secrets_dir / _PROVIDERS_DIRNAME

    def credential_path(self, provider_id: str) -> Path:
        """Return the validated credential path for ``provider_id``."""

        validated = validate_provider_id(provider_id)
        path = self.providers_dir / f"{validated}.json"
        # Defense in depth: the validated stem cannot escape the directory, but
        # assert the containment explicitly rather than relying on the regex.
        if path.parent != self.providers_dir:
            raise InvalidProviderId()
        return path

    def is_configured(self, provider_id: str) -> bool:
        """True only when a valid credential file exists for that provider."""

        try:
            self.load_api_key(provider_id)
        except (SecretNotFound, SecretFileError):
            return False
        return True

    def configured_provider_ids(self, provider_ids: Iterable[str]) -> set[str]:
        """Return the subset of ``provider_ids`` that has a valid key file."""

        return {
            provider_id
            for provider_id in provider_ids
            if self.is_configured(provider_id)
        }

    def save_api_key(self, provider_id: str, api_key: str) -> None:
        """Atomically write or replace one provider's API key.

        The key is written to a temporary file in the same directory, flushed,
        permission-restricted, then moved over the target with ``os.replace``.
        A failure before the replace leaves any previous file untouched.
        """

        validated = validate_provider_id(provider_id)
        if (
            not isinstance(api_key, str)
            or not api_key.strip()
            or "\n" in api_key
            or "\r" in api_key
            or len(api_key) > _MAX_API_KEY_LENGTH
        ):
            raise InvalidApiKey()
        normalized = api_key.strip()

        target = self.credential_path(validated)
        try:
            self._ensure_providers_dir()
            fd, temporary_name = tempfile.mkstemp(
                prefix=f".{validated}.", suffix=".tmp", dir=self.providers_dir
            )
        except OSError:
            raise SecretWriteError(validated) from None

        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "schema_version": SECRET_FILE_SCHEMA_VERSION,
                        "api_key": normalized,
                    },
                    handle,
                    ensure_ascii=False,
                )
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            _restrict_file(temporary)
            os.replace(temporary, target)
        except OSError:
            _safe_unlink(temporary)
            raise SecretWriteError(validated) from None
        except BaseException:
            _safe_unlink(temporary)
            raise
        _fsync_directory(self.providers_dir)

    def load_api_key(self, provider_id: str) -> str:
        """Return the stored key, or raise a safe store error.

        The raw file contents and any Pydantic validation detail are dropped:
        both can echo the key in an exception traceback.
        """

        validated = validate_provider_id(provider_id)
        path = self.credential_path(validated)
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            raise SecretNotFound(validated) from None
        except OSError:
            raise SecretFileError(validated, "unreadable") from None

        try:
            payload = json.loads(raw)
            credential = ProviderCredential.model_validate(payload)
        except (ValueError, ValidationError, UnicodeDecodeError):
            raise SecretFileError(validated, "not valid JSON for this schema") from None

        if credential.schema_version != SECRET_FILE_SCHEMA_VERSION:
            raise SecretFileError(
                validated,
                f"written with unsupported schema version {credential.schema_version}",
            )

        key = credential.api_key.get_secret_value()
        if not key.strip() or "\n" in key or "\r" in key:
            raise SecretFileError(validated, "missing a usable api key")
        return key

    def delete_api_key(self, provider_id: str) -> bool:
        """Delete one provider's key. Other providers are untouched."""

        validated = validate_provider_id(provider_id)
        path = self.credential_path(validated)
        try:
            path.unlink()
        except FileNotFoundError:
            return False
        except OSError:
            raise SecretWriteError(validated) from None
        return True

    def _ensure_providers_dir(self) -> None:
        self.providers_dir.mkdir(parents=True, exist_ok=True)
        _restrict_directory(self._secrets_dir)
        _restrict_directory(self.providers_dir)


def _restrict_directory(path: Path) -> None:
    with contextlib.suppress(OSError, NotImplementedError):
        path.chmod(0o700)


def _restrict_file(path: Path) -> None:
    with contextlib.suppress(OSError, NotImplementedError):
        path.chmod(0o600)


def _safe_unlink(path: Path) -> None:
    with contextlib.suppress(OSError):
        path.unlink()


def _fsync_directory(path: Path) -> None:
    """Best-effort directory fsync so the rename is durable on POSIX."""

    if os.name != "posix":
        return
    descriptor: int | None = None
    try:
        descriptor = os.open(path, os.O_RDONLY)
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        if descriptor is not None:
            with contextlib.suppress(OSError):
                os.close(descriptor)

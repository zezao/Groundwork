"""Per-provider secret-file behavior (spec §11, §15).

These tests cover the file layout and schema, atomic replacement, failed-write
safety, restrictive permissions where the platform supports them, provider-ID
validation including path traversal, and deletion isolation. They also prove
that malformed files fail safely without echoing the key.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

import groundwork.secrets.store as store_module
from groundwork.llm_gateway.registry import PROVIDER_ID_PATTERN as REGISTRY_PROVIDER_PATTERN
from groundwork.secrets import (
    PROVIDER_ID_PATTERN,
    SECRET_FILE_SCHEMA_VERSION,
    InvalidApiKey,
    InvalidProviderId,
    SecretFileError,
    SecretNotFound,
    SecretStore,
    SecretWriteError,
    validate_provider_id,
)

CANARY_KEY = "sk-canary-secret-store-0099"


def test_save_load_and_file_schema(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")

    store.save_api_key("deepseek", CANARY_KEY)

    assert store.load_api_key("deepseek") == CANARY_KEY
    assert store.is_configured("deepseek")
    path = store.credential_path("deepseek")
    assert path == tmp_path / "secrets" / "providers" / "deepseek.json"
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "schema_version": SECRET_FILE_SCHEMA_VERSION,
        "api_key": CANARY_KEY,
    }


def test_replacing_a_key_updates_the_same_file(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.save_api_key("deepseek", "first-key")
    first_inode = store.credential_path("deepseek").stat().st_ino

    store.save_api_key("deepseek", "second-key")

    assert store.load_api_key("deepseek") == "second-key"
    assert store.credential_path("deepseek").stat().st_ino != first_inode
    assert [path.name for path in store.providers_dir.iterdir()] == ["deepseek.json"]


def test_delete_one_provider_leaves_the_others_intact(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.save_api_key("deepseek", "deepseek-key")
    store.save_api_key("custom", "custom-key")

    assert store.delete_api_key("deepseek") is True

    assert store.is_configured("deepseek") is False
    assert store.load_api_key("custom") == "custom-key"
    assert store.delete_api_key("deepseek") is False


def test_failed_replace_preserves_the_previous_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.save_api_key("deepseek", "previous-key")

    def fail_replace(_source: object, _target: object) -> None:
        raise OSError("simulated disk failure")

    monkeypatch.setattr(store_module.os, "replace", fail_replace)

    with pytest.raises(SecretWriteError):
        store.save_api_key("deepseek", "replacement-key")

    assert store.load_api_key("deepseek") == "previous-key"
    assert list(store.providers_dir.glob("*.tmp")) == []


@pytest.mark.skipif(os.name != "posix", reason="POSIX mode bits only")
def test_posix_permissions_are_restrictive(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.save_api_key("deepseek", CANARY_KEY)

    assert stat.S_IMODE(store.secrets_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(store.providers_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(store.credential_path("deepseek").stat().st_mode) == 0o600


@pytest.mark.parametrize(
    "provider_id",
    [
        "",
        "../deepseek",
        "..",
        "deep/seek",
        "deep\\seek",
        "/deepseek",
        "DeepSeek",
        "-deepseek",
        "deep seek",
        "deepseek\n",
        "a" * 41,
    ],
)
def test_provider_ids_that_could_escape_are_rejected(
    tmp_path: Path, provider_id: str
) -> None:
    store = SecretStore(tmp_path / "secrets")

    with pytest.raises(InvalidProviderId):
        store.credential_path(provider_id)
    with pytest.raises(InvalidProviderId):
        store.save_api_key(provider_id, CANARY_KEY)
    with pytest.raises(InvalidProviderId):
        store.load_api_key(provider_id)
    with pytest.raises(InvalidProviderId):
        store.delete_api_key(provider_id)


def test_provider_id_pattern_matches_the_registry() -> None:
    assert PROVIDER_ID_PATTERN == REGISTRY_PROVIDER_PATTERN
    assert validate_provider_id("deepseek") == "deepseek"
    assert validate_provider_id("custom_1") == "custom_1"


@pytest.mark.parametrize("api_key", ["", "   ", "line-one\nline-two", 123])  # type: ignore[list-item]
def test_invalid_api_keys_are_rejected(tmp_path: Path, api_key: object) -> None:
    store = SecretStore(tmp_path / "secrets")

    with pytest.raises(InvalidApiKey):
        store.save_api_key("deepseek", api_key)  # type: ignore[arg-type]


def test_missing_key_reports_not_found(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")

    assert store.is_configured("deepseek") is False
    with pytest.raises(SecretNotFound):
        store.load_api_key("deepseek")


def test_blank_stored_key_is_not_configured(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.providers_dir.mkdir(parents=True)
    store.credential_path("deepseek").write_text(
        json.dumps({"schema_version": 1, "api_key": "   "}), encoding="utf-8"
    )

    assert store.is_configured("deepseek") is False
    with pytest.raises(SecretFileError):
        store.load_api_key("deepseek")


def test_unsupported_schema_version_is_rejected_without_leaking_the_key(
    tmp_path: Path,
) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.providers_dir.mkdir(parents=True)
    store.credential_path("deepseek").write_text(
        json.dumps({"schema_version": 99, "api_key": CANARY_KEY}), encoding="utf-8"
    )

    with pytest.raises(SecretFileError) as raised:
        store.load_api_key("deepseek")

    assert CANARY_KEY not in str(raised.value)
    assert CANARY_KEY not in repr(raised.value)


def test_malformed_json_cannot_echo_the_key(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.providers_dir.mkdir(parents=True)
    store.credential_path("deepseek").write_text(
        '{"schema_version": 1, "api_key": "' + CANARY_KEY + '",', encoding="utf-8"
    )

    with pytest.raises(SecretFileError) as raised:
        store.load_api_key("deepseek")

    assert CANARY_KEY not in str(raised.value)
    assert CANARY_KEY not in repr(raised.value)


def test_extra_fields_are_rejected_without_leaking_the_key(tmp_path: Path) -> None:
    store = SecretStore(tmp_path / "secrets")
    store.providers_dir.mkdir(parents=True)
    store.credential_path("deepseek").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "api_key": CANARY_KEY,
                "unexpected": "value",
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(SecretFileError) as raised:
        store.load_api_key("deepseek")

    assert CANARY_KEY not in str(raised.value)

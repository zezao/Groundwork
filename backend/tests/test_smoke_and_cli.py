"""Smoke-call wiring and the key-store / settings CLIs (spec §11, §15).

CI never contacts a provider: these tests inject a canned transport. They assert
that the smoke call exercises the real gateway, passes the credential per call,
and never prints it, and that the CLIs mask credentials.
"""

from __future__ import annotations

import asyncio
import io
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

import groundwork.cli.keys as keys_cli
import groundwork.cli.settings as settings_cli
from groundwork.cli.smoke_llm import run_smoke
from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.llm_gateway import (
    GatewayErrorCategory,
    TransportError,
    TransportResponse,
    get_registry,
)
from groundwork.secrets import SecretStore
from groundwork.settings import LLMSettings, SettingsService

CANARY_KEY = "sk-canary-smoke-0123456789"


@dataclass
class RecordingTransport:
    responses: list[object]
    requests: list[object] = field(default_factory=list)

    async def complete(self, request: object) -> TransportResponse:
        self.requests.append(request)
        if not self.responses:
            raise AssertionError("transport ran out of canned responses")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, str)
        return TransportResponse(content=item)


@pytest.fixture
async def services(
    migrated_settings: AppSettings,
) -> AsyncIterator[tuple[SettingsService, SecretStore]]:
    engine = create_engine(migrated_settings)
    session_factory = create_sessionmaker(engine)
    secrets = SecretStore(migrated_settings.secrets_dir)
    service = SettingsService(session_factory, get_registry(), secrets)
    try:
        yield service, secrets
    finally:
        await engine.dispose()


async def _configure(
    service: SettingsService,
    secrets: SecretStore,
    *,
    store_key: bool = True,
    provider: str = "deepseek",
    model: str = "deepseek-chat",
) -> None:
    await service.set_active(provider, model)
    if store_key:
        secrets.save_api_key(provider, CANARY_KEY)


async def _with_service(
    settings: AppSettings,
) -> tuple[AsyncEngine, SettingsService, SecretStore]:
    engine = create_engine(settings)
    session_factory = create_sessionmaker(engine)
    secrets = SecretStore(settings.secrets_dir)
    service = SettingsService(session_factory, get_registry(), secrets)
    return engine, service, secrets


def _configure_sync(settings: AppSettings) -> None:
    async def run() -> None:
        engine, service, secrets = await _with_service(settings)
        try:
            await _configure(service, secrets)
        finally:
            await engine.dispose()

    asyncio.run(run())


def _read_settings_sync(settings: AppSettings) -> LLMSettings:
    async def run() -> LLMSettings:
        engine, service, _ = await _with_service(settings)
        try:
            return await service.get()
        finally:
            await engine.dispose()

    return asyncio.run(run())


async def test_smoke_call_uses_the_stored_key_and_never_prints_it(
    migrated_settings: AppSettings,
    services: tuple[SettingsService, SecretStore],
) -> None:
    service, secrets = services
    await _configure(service, secrets)
    transport = RecordingTransport(['{"answer": "4"}'])
    output: list[str] = []
    errors: list[str] = []

    status = await run_smoke(
        migrated_settings, transport, out=output.append, err=errors.append
    )

    assert status == 0
    assert transport.requests
    request = transport.requests[0]
    assert request.api_key == CANARY_KEY  # type: ignore[attr-defined]
    assert request.model == "deepseek/deepseek-chat"  # type: ignore[attr-defined]
    assert request.base_url == "https://api.deepseek.com"  # type: ignore[attr-defined]
    combined = "\n".join(output + errors)
    assert CANARY_KEY not in combined
    assert "provider=deepseek" in combined
    assert "answer=4" in combined


async def test_smoke_call_without_a_key_is_a_safe_error(
    migrated_settings: AppSettings,
    services: tuple[SettingsService, SecretStore],
) -> None:
    service, secrets = services
    await _configure(service, secrets, store_key=False)
    transport = RecordingTransport(['{"answer": "4"}'])
    output: list[str] = []
    errors: list[str] = []

    status = await run_smoke(
        migrated_settings, transport, out=output.append, err=errors.append
    )

    assert status == 2
    assert transport.requests == []
    assert "no stored api key" in "\n".join(errors)
    assert CANARY_KEY not in "\n".join(output + errors)


async def test_smoke_call_without_an_active_selection_is_a_safe_error(
    migrated_settings: AppSettings,
    services: tuple[SettingsService, SecretStore],
) -> None:
    transport = RecordingTransport(['{"answer": "4"}'])
    errors: list[str] = []

    status = await run_smoke(
        migrated_settings, transport, out=lambda _line: None, err=errors.append
    )

    assert status == 2
    assert "no active provider" in "\n".join(errors)


async def test_smoke_call_sanitizes_gateway_errors(
    migrated_settings: AppSettings,
    services: tuple[SettingsService, SecretStore],
) -> None:
    service, secrets = services
    await _configure(service, secrets)
    transport = RecordingTransport([TransportError(GatewayErrorCategory.AUTHENTICATION)])
    errors: list[str] = []

    status = await run_smoke(
        migrated_settings, transport, out=lambda _line: None, err=errors.append
    )

    assert status == 1
    rendered = "\n".join(errors)
    assert "rejected the credential" in rendered
    assert CANARY_KEY not in rendered


async def test_smoke_call_repairs_malformed_output_once(
    migrated_settings: AppSettings,
    services: tuple[SettingsService, SecretStore],
) -> None:
    service, secrets = services
    await _configure(service, secrets)
    transport = RecordingTransport(["not json", "still not json"])
    errors: list[str] = []

    status = await run_smoke(
        migrated_settings, transport, out=lambda _line: None, err=errors.append
    )

    assert status == 1
    assert len(transport.requests) == 2
    assert "did not return valid structured output" in "\n".join(errors)


def test_keys_status_masks_the_key(
    migrated_settings: AppSettings, capsys: pytest.CaptureFixture[str]
) -> None:
    SecretStore(migrated_settings.secrets_dir).save_api_key("deepseek", CANARY_KEY)

    status = keys_cli.main(["status"], app_settings=migrated_settings)

    captured = capsys.readouterr()
    assert status == 0
    assert "deepseek" in captured.out
    assert "configured" in captured.out
    assert CANARY_KEY not in captured.out + captured.err


def test_keys_set_reads_from_stdin_and_masks_the_key(
    migrated_settings: AppSettings,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{CANARY_KEY}\n"))

    status = keys_cli.main(
        ["set", "deepseek", "--stdin"], app_settings=migrated_settings
    )

    captured = capsys.readouterr()
    assert status == 0
    assert CANARY_KEY not in captured.out + captured.err
    stored = SecretStore(migrated_settings.secrets_dir).load_api_key("deepseek")
    assert stored == CANARY_KEY


def test_keys_set_rejects_an_unknown_provider(
    migrated_settings: AppSettings,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{CANARY_KEY}\n"))

    status = keys_cli.main(
        ["set", "not-in-the-registry", "--stdin"], app_settings=migrated_settings
    )

    captured = capsys.readouterr()
    assert status == 1
    assert "unknown or disabled provider" in captured.err
    assert not SecretStore(migrated_settings.secrets_dir).providers_dir.exists()


def test_keys_delete_removes_only_the_named_provider(
    migrated_settings: AppSettings,
) -> None:
    store = SecretStore(migrated_settings.secrets_dir)
    store.save_api_key("deepseek", CANARY_KEY)
    store.save_api_key("custom", "custom-key")

    status = keys_cli.main(["delete", "deepseek"], app_settings=migrated_settings)

    assert status == 0
    assert store.is_configured("deepseek") is False
    assert store.load_api_key("custom") == "custom-key"


def test_settings_show_masks_the_key(
    migrated_settings: AppSettings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _configure_sync(migrated_settings)

    status = settings_cli.main(["show"], app_settings=migrated_settings)

    captured = capsys.readouterr()
    assert status == 0
    assert "active: deepseek/deepseek-chat" in captured.out
    assert "configured" in captured.out
    assert CANARY_KEY not in captured.out + captured.err


def test_settings_cli_sets_active_and_evaluation_override(
    migrated_settings: AppSettings,
) -> None:
    assert (
        settings_cli.main(
            ["set-active", "deepseek", "deepseek-chat"], app_settings=migrated_settings
        )
        == 0
    )
    assert (
        settings_cli.main(
            ["set-evaluation-override", "--model", "deepseek-reasoner"],
            app_settings=migrated_settings,
        )
        == 0
    )

    settings = _read_settings_sync(migrated_settings)
    assert settings.active_model == "deepseek-chat"
    assert settings.evaluation_model == "deepseek-reasoner"


def test_settings_cli_rejects_an_unknown_model(
    migrated_settings: AppSettings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    status = settings_cli.main(
        ["set-active", "deepseek", "not-registered"], app_settings=migrated_settings
    )

    captured = capsys.readouterr()
    assert status == 1
    assert "not in the registry" in captured.err


def test_settings_cli_sets_and_clears_a_base_url(
    migrated_settings: AppSettings,
) -> None:
    assert (
        settings_cli.main(
            ["set-base-url", "deepseek", "https://proxy.example.test/v1"],
            app_settings=migrated_settings,
        )
        == 0
    )
    assert _read_settings_sync(migrated_settings).base_urls == {
        "deepseek": "https://proxy.example.test/v1"
    }

    assert (
        settings_cli.main(
            ["set-base-url", "deepseek", "--clear"],
            app_settings=migrated_settings,
        )
        == 0
    )
    assert _read_settings_sync(migrated_settings).base_urls == {}


def test_help_lists_the_key_store_commands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        keys_cli.main(["--help"], app_settings=None)

    captured = capsys.readouterr()
    for command in ("set", "delete", "status"):
        assert command in captured.out


def test_help_lists_the_settings_commands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        settings_cli.main(["--help"], app_settings=None)

    captured = capsys.readouterr()
    for command in ("show", "set-active", "set-evaluation-override", "set-base-url"):
        assert command in captured.out

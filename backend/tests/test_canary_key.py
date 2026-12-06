"""Canary-key acceptance test (spec §11, §15).

A unique key is stored, selected, resolved, and used for one injected gateway
call. The key must not appear in SQLite (rows or raw database bytes), logs,
exception text or tracebacks, an API response, any prompt message, generated
files under the data directory, or the process environment.

Exports, immutable revisions, and evaluation payloads are not implemented in
Milestone 0. Their absence is covered by the data-directory scan; when those
modules land, their stores are additional surfaces for the same canary.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import traceback
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from groundwork.cli.smoke_llm import run_smoke
from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.llm_gateway import TransportResponse, get_registry
from groundwork.main import create_app
from groundwork.secrets import SecretFileError, SecretNotFound, SecretStore
from groundwork.settings import SettingsService

CANARY_KEY = "sk-canary-gro6-0123456789-do-not-leak"
FAKE_ANSWER = '{"answer": "4"}'


class _RecordingTransport:
    def __init__(self) -> None:
        self.requests: list[object] = []

    async def complete(self, request: object) -> TransportResponse:
        self.requests.append(request)
        return TransportResponse(content=FAKE_ANSWER)


@pytest.fixture
async def engine_and_service(
    migrated_settings: AppSettings,
) -> AsyncIterator[tuple[object, SettingsService, SecretStore]]:
    engine = create_engine(migrated_settings)
    session_factory = create_sessionmaker(engine)
    secrets = SecretStore(migrated_settings.secrets_dir)
    service = SettingsService(session_factory, get_registry(), secrets)
    try:
        yield engine, service, secrets
    finally:
        await engine.dispose()


async def test_canary_key_stays_out_of_every_current_surface(
    migrated_settings: AppSettings,
    engine_and_service: tuple[object, SettingsService, SecretStore],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, service, secrets = engine_and_service
    environment_before = dict(os.environ)

    with caplog.at_level(logging.DEBUG, logger="groundwork"):
        secrets.save_api_key("deepseek", CANARY_KEY)
        await service.set_active("deepseek", "deepseek-chat")
        await service.set_base_url("deepseek", "https://api.deepseek.com")
        target = await service.resolve_target()
        assert target.api_key == CANARY_KEY

        transport = _RecordingTransport()
        output: list[str] = []
        errors: list[str] = []
        status = await run_smoke(
            migrated_settings,
            transport,
            out=output.append,
            err=errors.append,
        )
        assert status == 0

        # A missing key is a normal, sanitized error path.
        with pytest.raises(SecretNotFound):
            await service.resolve_target(provider_id="custom", model="m")

    # Logs.
    assert CANARY_KEY not in caplog.text

    # Process environment: unchanged, and never contains the key.
    assert CANARY_KEY not in os.environ
    assert all(CANARY_KEY not in value for value in os.environ.values())
    assert environment_before.keys() == os.environ.keys()

    # Prompts and CLI output.
    for request in transport.requests:
        for message in request.messages:  # type: ignore[attr-defined]
            assert CANARY_KEY not in message.content
    assert CANARY_KEY not in "\n".join(output + errors)

    # API responses.
    app = create_app(migrated_settings)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/health")
    assert CANARY_KEY not in response.text

    # SQLite: every table, every cell, plus the raw database and WAL bytes.
    _assert_absent_from_database(migrated_settings, CANARY_KEY)

    # Generated data and exports: the data directory never holds a key.
    for path in _files_under(migrated_settings.data_dir):
        assert CANARY_KEY.encode() not in path.read_bytes(), path

    # The only file allowed to contain the key is the provider credential file.
    for path in _files_under(migrated_settings.secrets_dir):
        if CANARY_KEY.encode() in path.read_bytes():
            assert path == secrets.credential_path("deepseek")


def test_canary_key_is_absent_from_exception_text_and_traceback(
    tmp_path: Path,
) -> None:
    secrets = SecretStore(tmp_path / "secrets")
    secrets.providers_dir.mkdir(parents=True)
    secrets.credential_path("deepseek").write_text(
        '{"schema_version": 1, "api_key": "' + CANARY_KEY + '",',
        encoding="utf-8",
    )

    error: SecretFileError | None = None
    try:
        secrets.load_api_key("deepseek")
    except SecretFileError as exc:
        error = exc
        rendered = "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        )
    else:  # pragma: no cover - defensive
        raise AssertionError("expected SecretFileError")

    assert error is not None
    assert CANARY_KEY not in rendered
    assert CANARY_KEY not in str(error)
    assert CANARY_KEY not in repr(error)


def test_canary_key_is_absent_from_validation_error_text(tmp_path: Path) -> None:
    secrets = SecretStore(tmp_path / "secrets")
    secrets.providers_dir.mkdir(parents=True)
    secrets.credential_path("deepseek").write_text(
        '{"schema_version": 1, "api_key": {"nested": "' + CANARY_KEY + '"}}',
        encoding="utf-8",
    )

    try:
        secrets.load_api_key("deepseek")
    except SecretFileError as exc:
        rendered = "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        )
    else:  # pragma: no cover - defensive
        raise AssertionError("expected SecretFileError")

    assert CANARY_KEY not in rendered


def _assert_absent_from_database(settings: AppSettings, canary: str) -> None:
    for path in _database_files(settings):
        assert canary.encode() not in path.read_bytes(), path
        if not path.name.endswith(".sqlite3"):
            continue
        connection = sqlite3.connect(path)
        try:
            tables = [
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            ]
            for table in tables:
                rows = connection.execute(f'SELECT * FROM "{table}"').fetchall()
                assert canary not in str(rows), table
        finally:
            connection.close()


def _database_files(settings: AppSettings) -> list[Path]:
    base = settings.database_path
    return [
        path
        for path in (base, Path(f"{base}-wal"), Path(f"{base}-shm"))
        if path.exists()
    ]


def _files_under(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return [path for path in root.rglob("*") if path.is_file()]

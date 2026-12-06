"""Manual real-provider clarification smoke path, exercised with a fake transport."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from clarification_support import CANARY_KEY
from sqlalchemy import select

from groundwork.cli.smoke_clarification import run_smoke
from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.llm_gateway import TransportResponse, get_registry
from groundwork.models import ClarificationRecord
from groundwork.secrets import SecretStore
from groundwork.settings import SettingsService

ANSWER = (
    "Short codes are exactly 7 characters drawn from [a-zA-Z0-9]."
)


class _Transport:
    def __init__(self, content: str) -> None:
        self.content = content
        self.requests: list[object] = []

    async def complete(self, request: object) -> TransportResponse:
        self.requests.append(request)
        return TransportResponse(content=self.content)


@pytest.fixture
async def configured(migrated_settings: AppSettings) -> AsyncIterator[AppSettings]:
    engine = create_engine(migrated_settings)
    service = SettingsService(
        create_sessionmaker(engine), get_registry(), SecretStore(migrated_settings.secrets_dir)
    )
    await service.set_active("deepseek", "deepseek-chat")
    SecretStore(migrated_settings.secrets_dir).save_api_key("deepseek", CANARY_KEY)
    try:
        yield migrated_settings
    finally:
        await engine.dispose()


async def test_smoke_clarification_uses_the_grounded_operation(
    configured: AppSettings,
) -> None:
    transport = _Transport(
        '{"answer": "' + ANSWER + '", "supporting_fact_ids": ["F_CODE_FORMAT"]}'
    )
    out: list[str] = []
    errors: list[str] = []

    status = await run_smoke(
        configured, transport, out=out.append, err=errors.append
    )

    assert status == 0, errors
    assert transport.requests
    request = transport.requests[0]
    assert request.model == "deepseek/deepseek-chat"  # type: ignore[attr-defined]
    rendered = "\n".join(out + errors)
    assert "grounded=True" in rendered
    assert "F_CODE_FORMAT" in rendered
    assert CANARY_KEY not in rendered
    assert CANARY_KEY not in "\n".join(
        message.content
        for message in request.messages  # type: ignore[attr-defined]
    )

    engine = create_engine(configured)
    async with create_sessionmaker(engine)() as db:
        records = (await db.scalars(select(ClarificationRecord))).all()
    await engine.dispose()
    assert len(records) == 1
    assert records[0].grounded is True


async def test_smoke_clarification_without_a_key_is_a_safe_error(
    migrated_settings: AppSettings,
) -> None:
    engine = create_engine(migrated_settings)
    service = SettingsService(
        create_sessionmaker(engine),
        get_registry(),
        SecretStore(migrated_settings.secrets_dir),
    )
    await service.set_active("deepseek", "deepseek-chat")
    await engine.dispose()

    errors: list[str] = []

    status = await run_smoke(
        migrated_settings,
        _Transport("{}"),
        out=lambda _line: None,
        err=errors.append,
    )

    assert status == 2
    assert "no stored api key" in "\n".join(errors)
    assert CANARY_KEY not in "\n".join(errors)

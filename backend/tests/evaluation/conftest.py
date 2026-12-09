"""Fixtures for submission/revision/evaluation tests (spec §15).

The app and persistence are real; only the judge provider transport is canned.
The evaluation target resolver and the review preview are injected so no test
contacts a provider or reads a credential.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from judge_support import (
    FakeTransport,
    judge_payload,
    make_preview,
    make_registry,
    make_target,
    no_sleep,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.llm_gateway import LLMGateway
from groundwork.main import create_app


def _gateway(transport: FakeTransport) -> LLMGateway:
    return LLMGateway(
        transport,
        make_registry(),
        max_transport_attempts=1,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )


def _resolver():
    async def resolve():
        return make_target()

    return resolve


def make_evaluation_app(settings: AppSettings, transport: FakeTransport):
    return create_app(
        settings,
        llm_gateway=_gateway(transport),
        evaluation_target_resolver=_resolver(),
        evaluator_preview=make_preview(),
    )


@pytest.fixture
async def db_factory(
    migrated_settings: AppSettings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(migrated_settings)
    try:
        yield create_sessionmaker(engine)
    finally:
        await engine.dispose()


@pytest.fixture
async def api_client(
    migrated_settings: AppSettings,
) -> AsyncIterator[AsyncClient]:
    transport = FakeTransport(default_response=judge_payload())
    app = make_evaluation_app(migrated_settings, transport)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        try:
            yield client
        finally:
            engine = getattr(app.state, "engine", None)
            if engine is not None:
                await engine.dispose()

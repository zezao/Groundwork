"""Fixtures for Deep Dive tests (spec §15).

The real app and persistence are exercised; only the provider transport is
canned. Each test gets a fresh migrated database and a gateway over a fake
transport.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from deep_dive_support import FakeTransport, make_registry, make_target, no_sleep
from httpx import ASGITransport, AsyncClient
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


@pytest.fixture
async def client_and_transport(
    migrated_settings: AppSettings,
) -> AsyncIterator[tuple[AsyncClient, FakeTransport]]:
    transport = FakeTransport()
    app = create_app(
        migrated_settings,
        llm_gateway=_gateway(transport),
        deep_dive_target_resolver=_resolver(),
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        try:
            yield client, transport
        finally:
            engine = getattr(app.state, "engine", None)
            if engine is not None:
                await engine.dispose()


@pytest.fixture
async def db_factory(
    migrated_settings: AppSettings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(migrated_settings)
    try:
        yield create_sessionmaker(engine)
    finally:
        await engine.dispose()

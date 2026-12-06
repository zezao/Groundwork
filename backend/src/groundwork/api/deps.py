"""Shared HTTP dependencies: one lazily created SQLite engine per app."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import cast

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from groundwork.db import create_engine, create_sessionmaker


def _engine_for(request: Request) -> AsyncEngine:
    app = request.app
    engine = getattr(app.state, "engine", None)
    if engine is None:
        engine = create_engine(app.state.settings)
        app.state.engine = engine
        app.state.sessionmaker = create_sessionmaker(engine)
    return cast(AsyncEngine, engine)


def sessionmaker_for(request: Request) -> async_sessionmaker[AsyncSession]:
    _engine_for(request)
    return cast(async_sessionmaker[AsyncSession], request.app.state.sessionmaker)


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    factory = sessionmaker_for(request)
    async with factory() as session:
        yield session

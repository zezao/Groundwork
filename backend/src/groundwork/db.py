"""SQLite engine setup and SQLAlchemy base.

SQLite behaviour follows spec §8.4: WAL journalling, enforced foreign keys,
short transactions, and migrations for schema evolution. The engine is async
because request handling is async, but writes stay short and never span an
LLM call.
"""

from collections.abc import Callable

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from .config import AppSettings


class Base(DeclarativeBase):
    """Declarative base for all persisted records."""


def _configure_sqlite(dbapi_connection: object, _record: object) -> None:
    cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()


def create_engine(settings: AppSettings) -> AsyncEngine:
    """Build an async SQLite engine with Groundwork's PRAGMAs applied."""

    settings.ensure_directories()
    engine = create_async_engine(settings.database_url)
    event.listen(engine.sync_engine, "connect", _configure_sqlite)
    return engine


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


SessionFactory = Callable[[], async_sessionmaker[AsyncSession]]

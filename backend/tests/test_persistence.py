"""SQLite baseline: PRAGMAs, migrations, and restart persistence (spec §8.4)."""

from sqlalchemy import func, inspect, select, text
from sqlalchemy.ext.asyncio import AsyncConnection

from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.models import SmokeRecord
from groundwork.seed import SEED_SMOKE_NAME, seed_smoke_record


async def test_baseline_tables_exist(migrated_settings: AppSettings) -> None:
    engine = create_engine(migrated_settings)

    async def table_names(connection: AsyncConnection) -> set[str]:
        return set(await connection.run_sync(lambda sync: inspect(sync).get_table_names()))

    async with engine.connect() as connection:
        tables = await table_names(connection)
    await engine.dispose()

    assert {"app_settings", "smoke_records", "alembic_version"} <= tables


async def test_sqlite_pragmas_are_applied(migrated_settings: AppSettings) -> None:
    engine = create_engine(migrated_settings)
    async with engine.connect() as connection:
        journal_mode = await connection.scalar(text("PRAGMA journal_mode"))
        foreign_keys = await connection.scalar(text("PRAGMA foreign_keys"))
    await engine.dispose()

    assert str(journal_mode).lower() == "wal"
    assert int(foreign_keys) == 1


async def test_smoke_record_survives_restart(migrated_settings: AppSettings) -> None:
    assert await seed_smoke_record(migrated_settings) is True

    first_engine = create_engine(migrated_settings)
    first_sessions = create_sessionmaker(first_engine)
    async with first_sessions() as session:
        record = await session.scalar(
            select(SmokeRecord).where(SmokeRecord.name == SEED_SMOKE_NAME)
        )
        assert record is not None
        assert record.note
    await first_engine.dispose()

    restart_engine = create_engine(migrated_settings)
    restart_sessions = create_sessionmaker(restart_engine)
    async with restart_sessions() as session:
        count = await session.scalar(select(func.count()).select_from(SmokeRecord))
    await restart_engine.dispose()

    assert count == 1
    assert await seed_smoke_record(migrated_settings) is False

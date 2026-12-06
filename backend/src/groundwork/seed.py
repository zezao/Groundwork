"""Seed the foundation smoke record.

The seed is idempotent: running it twice leaves exactly one smoke record. It
runs after migrations (``make seed`` depends on ``make migrate``) so the
foundation proof exercises the real schema.
"""

import asyncio
import sys

from sqlalchemy import select

from .config import AppSettings, get_settings
from .db import create_engine, create_sessionmaker
from .models import SmokeRecord

SEED_SMOKE_NAME = "foundation-smoke-record"
SEED_SMOKE_NOTE = "Created by `make seed`; proves data survives an application restart."


async def seed_smoke_record(settings: AppSettings | None = None) -> bool:
    """Insert the smoke record if absent. Return True when a row was created."""

    settings = settings or get_settings()
    engine = create_engine(settings)
    session_factory = create_sessionmaker(engine)
    try:
        async with session_factory() as session:
            existing = await session.scalar(
                select(SmokeRecord).where(SmokeRecord.name == SEED_SMOKE_NAME)
            )
            if existing is not None:
                return False
            session.add(SmokeRecord(name=SEED_SMOKE_NAME, note=SEED_SMOKE_NOTE))
            await session.commit()
            return True
    finally:
        await engine.dispose()


def main() -> int:
    created = asyncio.run(seed_smoke_record())
    if created:
        print(f"seeded smoke record: {SEED_SMOKE_NAME}")
    else:
        print(f"smoke record already present: {SEED_SMOKE_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

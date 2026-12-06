"""Alembic migration environment.

The database URL is derived from the application settings (``GROUNDWORK_*``
environment variables) so local runs, tests, and the container all migrate the
same file. Migrations use a short synchronous SQLite connection; the
application itself uses async SQLAlchemy (spec §8.4).
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from groundwork import models  # noqa: F401  (populate metadata)
from groundwork.config import get_settings
from groundwork.db import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
config.set_main_option("sqlalchemy.url", settings.sync_database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

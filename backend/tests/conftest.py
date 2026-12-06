"""Shared test fixtures.

Tests use an isolated data directory so migrations and the smoke record never
touch a developer's real database (spec §15).
"""

from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import AsyncClient

from groundwork.config import AppSettings, get_settings

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def app_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[AppSettings]:
    monkeypatch.setenv("GROUNDWORK_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("GROUNDWORK_SECRETS_DIR", str(tmp_path / "secrets"))
    monkeypatch.delenv("GROUNDWORK_FRONTEND_DIST", raising=False)
    get_settings.cache_clear()
    try:
        yield get_settings()
    finally:
        get_settings.cache_clear()


def _alembic_config() -> Config:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "backend" / "migrations"))
    return config


@pytest.fixture
def migrated_settings(app_settings: AppSettings) -> AppSettings:
    command.upgrade(_alembic_config(), "head")
    return app_settings


@pytest.fixture
async def api_client(
    migrated_settings: AppSettings,
) -> AsyncIterator[AsyncClient]:
    """An HTTP client over the real app with a migrated isolated database."""

    from httpx import ASGITransport

    from groundwork.main import create_app

    app = create_app(migrated_settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        try:
            yield client
        finally:
            engine = getattr(app.state, "engine", None)
            if engine is not None:
                await engine.dispose()

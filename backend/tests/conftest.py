"""Shared test fixtures.

Tests use an isolated data directory so migrations and the smoke record never
touch a developer's real database (spec §15).
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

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

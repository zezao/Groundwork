"""Shared wiring for the command-line helpers.

The CLIs are development-time control surfaces; they are not part of the
product runtime. Each builds the same settings service the application uses so
the active provider/model and key-store state cannot drift between the CLI and
the running app.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine

from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.llm_gateway import get_registry
from groundwork.secrets import SecretStore
from groundwork.settings import SettingsService


def build_settings_service(app_settings: AppSettings) -> tuple[AsyncEngine, SettingsService]:
    engine = create_engine(app_settings)
    session_factory = create_sessionmaker(engine)
    service = SettingsService(
        session_factory, get_registry(), SecretStore(app_settings.secrets_dir)
    )
    return engine, service

"""Deployment configuration for the local, single-user application.

This module holds process-level paths and switches only. Non-secret product
settings that later live in the database belong to the ``settings`` module
(spec §8), and provider keys belong to the ``secrets`` module (spec §11).
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Environment-driven settings for the running application."""

    model_config = SettingsConfigDict(
        env_prefix="GROUNDWORK_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = Field(default=Path("data"))
    secrets_dir: Path = Field(default=Path("secrets"))
    frontend_dist: Path | None = Field(default=None)
    log_level: Literal["critical", "error", "warning", "info", "debug"] = "info"

    @property
    def database_path(self) -> Path:
        return self.data_dir / "groundwork.sqlite3"

    @property
    def database_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.database_path}"

    @property
    def sync_database_url(self) -> str:
        return f"sqlite:///{self.database_path}"

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.secrets_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return the process-wide settings, resolving environment variables once."""

    return AppSettings()

"""Frozen OpenAPI snapshot check (spec §8.2, §16).

The snapshot is checked in so an unintended API contract change fails CI. Run
``UPDATE_OPENAPI=1 uv run pytest backend/tests/test_openapi_snapshot.py`` to
regenerate it deliberately; the diff is then reviewed like any contract change.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from groundwork.config import AppSettings
from groundwork.main import create_app

SNAPSHOT_PATH = Path(__file__).resolve().parent / "golden" / "openapi.v1.json"


def _render(settings: AppSettings) -> str:
    return json.dumps(create_app(settings).openapi(), indent=2, sort_keys=True) + "\n"


def test_openapi_snapshot_is_current(app_settings: AppSettings) -> None:
    rendered = _render(app_settings)
    if os.environ.get("UPDATE_OPENAPI") == "1":
        SNAPSHOT_PATH.write_text(rendered, encoding="utf-8")
    assert SNAPSHOT_PATH.read_text(encoding="utf-8") == rendered

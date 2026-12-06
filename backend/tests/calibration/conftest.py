"""The calibration fixture authoring kit does not depend on a network or a model."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from helpers import REAL_SET, make_authored_set


@pytest.fixture
def authored_set(tmp_path: Path) -> Path:
    return make_authored_set(tmp_path)


@pytest.fixture
def copied_set(tmp_path: Path) -> Path:
    destination = tmp_path / "url_shortener"
    shutil.copytree(REAL_SET, destination)
    return destination

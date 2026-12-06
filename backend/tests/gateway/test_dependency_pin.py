"""The approved LiteLLM pin stays exact and hash-verified (spec §10.1, ADR 0005).

An unpinned or floating specifier, or a lockfile entry without distribution
hashes, would defeat the supply-chain gate. Updating the pin requires a new ADR
revision and board approval, at which point this test is updated with it.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
APPROVED_LITELLM_VERSION = "1.108.9"


def test_pyproject_pins_litellm_exactly() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependencies = pyproject["project"]["dependencies"]
    litellm_specs = [
        dependency
        for dependency in dependencies
        if dependency.lower().startswith("litellm")
    ]
    assert litellm_specs == [f"litellm=={APPROVED_LITELLM_VERSION}"]


def test_lockfile_records_the_pinned_version_with_hashes() -> None:
    lock = (REPO_ROOT / "uv.lock").read_text(encoding="utf-8")
    header = re.search(
        r'^name = "litellm"\nversion = "([^"]+)"', lock, re.MULTILINE
    )
    assert header is not None
    assert header.group(1) == APPROVED_LITELLM_VERSION

    block = lock[header.start() :]
    assert re.search(r'^sdist = .*hash = "sha256:[0-9a-f]{64}"', block, re.MULTILINE)
    assert re.search(r'^wheels = \[', block, re.MULTILINE)

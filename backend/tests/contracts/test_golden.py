"""Golden-file lock for the walkthrough projection (spec §8.5 rule 7, §15)."""

from __future__ import annotations

import json
from pathlib import Path

from groundwork.contracts import (
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    golden_json,
)

GOLDEN = (
    Path(__file__).resolve().parents[1]
    / "golden"
    / "example.design_context.v1.json"
)


def test_projection_matches_checked_in_golden(projection):
    assert golden_json(projection) == GOLDEN.read_text(encoding="utf-8")


def test_golden_records_the_current_projection_version():
    payload = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert payload["schema_version"] == DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION


def test_golden_has_no_presentation_only_keys():
    payload = json.loads(GOLDEN.read_text(encoding="utf-8"))
    text = json.dumps(payload, sort_keys=True)
    for forbidden in (
        '"icon_key"',
        '"positions"',
        '"viewport"',
        '"selection"',
        '"rubric"',
        '"rationale"',
    ):
        assert forbidden not in text

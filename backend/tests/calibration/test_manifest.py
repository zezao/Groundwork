"""Manifest parsing and set-level ordering validation."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import REAL_SET

from groundwork.calibration import (
    CalibrationInputError,
    FixtureClass,
    load_manifest,
)


def test_url_shortener_matrix_has_every_class_and_one_held_out():
    manifest = load_manifest(REAL_SET / "manifest.md")
    assert len(manifest.fixtures) == 5
    assert {entry.fixture_class for entry in manifest.fixtures} == {
        FixtureClass.STRONG,
        FixtureClass.MEDIOCRE,
        FixtureClass.BROKEN,
        FixtureClass.UNCONVENTIONAL_VALID,
        FixtureClass.ADVERSARIAL,
    }
    held_out = manifest.held_out
    assert [entry.fixture_id for entry in held_out] == ["us_adversarial"]
    assert held_out[0].fixture_class is FixtureClass.ADVERSARIAL

    ordering = {
        (requirement.higher_fixture_id, requirement.lower_fixture_id)
        for requirement in manifest.ordering
    }
    assert ("us_strong", "us_mediocre") in ordering
    assert ("us_mediocre", "us_broken") in ordering
    assert ("us_unconventional", "us_mediocre") in ordering


def test_unknown_manifest_field_is_actionable(copied_set: Path):
    path = copied_set / "manifest.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "| graph_schema_version | 1 |",
        "| graph_schema_version | 1 |\n| mystery | value |",
    )
    path.write_text(text, encoding="utf-8")

    with pytest.raises(CalibrationInputError) as raised:
        load_manifest(path)
    issue = _find(raised.value, "manifest.unknown_field")
    assert 'unknown field "mystery"' in issue.message
    assert "problem_id" in (issue.hint or "")
    assert issue.line is not None


def test_missing_required_ordering_edge_is_actionable(copied_set: Path):
    path = copied_set / "manifest.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace("| us_mediocre | us_broken |\n", "")
    path.write_text(text, encoding="utf-8")

    with pytest.raises(CalibrationInputError) as raised:
        load_manifest(path)
    issue = _find(raised.value, "manifest.missing_required_ordering")
    assert "us_mediocre >= us_broken" in issue.message
    assert "Required ordering" in (issue.hint or "")


def test_two_held_out_fixtures_are_rejected(copied_set: Path):
    path = copied_set / "manifest.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "| us_adversarial | adversarial |",
        "| us_adversarial | adversarial |\n| us_broken | broken |",
    )
    path.write_text(text, encoding="utf-8")

    with pytest.raises(CalibrationInputError) as raised:
        load_manifest(path)
    issue = _find(raised.value, "manifest.held_out_count")
    assert "exactly one" in issue.message


def test_missing_held_out_section_is_actionable(copied_set: Path):
    path = copied_set / "manifest.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "## Held out\n\n"
        "| fixture_id | class |\n"
        "| --- | --- |\n"
        "| us_adversarial | adversarial |\n\n",
        "",
    )
    path.write_text(text, encoding="utf-8")

    with pytest.raises(CalibrationInputError) as raised:
        load_manifest(path)
    issue = _find(raised.value, "manifest.missing_held_out")
    assert "Held out" in issue.message
    assert "fixture_id" in (issue.hint or "")


def test_unknown_class_lists_allowed_values(copied_set: Path):
    path = copied_set / "manifest.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace("| us_broken | broken |", "| us_broken | terrible |")
    path.write_text(text, encoding="utf-8")

    with pytest.raises(CalibrationInputError) as raised:
        load_manifest(path)
    issue = _find(raised.value, "manifest.unknown_class")
    assert "unconventional_valid" in (issue.hint or "")


def _find(error: CalibrationInputError, code: str):
    matches = [issue for issue in error.issues if issue.code == code]
    assert matches, f"expected {code}; got {[issue.code for issue in error.issues]}"
    return matches[0]

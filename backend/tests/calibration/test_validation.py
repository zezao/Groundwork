"""Validator positive and negative cases with actionable messages."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import EXAMPLE, STRONG_EXPECTATIONS, make_authored_set

from groundwork.calibration import (
    CalibrationInputError,
    convert_set,
    has_errors,
    load_expectations,
    load_fixture_document,
    validate_set,
)


def test_missing_required_section_is_actionable(tmp_path: Path):
    text = EXAMPLE.read_text(encoding="utf-8").replace(
        "### Functional requirements", "### Not the requirements section"
    )
    set_dir = make_authored_set(tmp_path, fixture_text=text)

    issues = validate_set(set_dir)
    assert has_errors(issues)
    issue = _find(issues, "markdown.missing_section")
    assert "Functional requirements" in issue.message
    assert issue.path is not None


def test_unknown_table_column_is_actionable(tmp_path: Path):
    text = EXAMPLE.read_text(encoding="utf-8").replace(
        "| ID | Priority | Requirement |\n|---|---|---|",
        "| ID | Priority | Requirement | Colour |\n|---|---|---|---|",
    )
    set_dir = make_authored_set(tmp_path, fixture_text=text)

    issues = validate_set(set_dir)
    issue = _find(issues, "markdown.unknown_column")
    assert 'unknown column "colour"' in issue.message
    assert "priority" in (issue.hint or "")


def test_unknown_priority_lists_allowed_values(tmp_path: Path):
    text = EXAMPLE.read_text(encoding="utf-8").replace(
        "| FR1 | P0 |", "| FR1 | P9 |"
    )
    set_dir = make_authored_set(tmp_path, fixture_text=text)

    issues = validate_set(set_dir)
    issue = _find(issues, "fixture.invalid_enum")
    assert "P9" in issue.message
    assert "P0" in (issue.hint or "")


def test_unknown_expectation_field_is_actionable(tmp_path: Path):
    set_dir = make_authored_set(
        tmp_path,
        expectations_text=STRONG_EXPECTATIONS.replace(
            "- acceptable_statuses:", "- acceptable_status:"
        ),
    )
    issues = validate_set(set_dir)
    issue = _find(issues, "expectations.unknown_field")
    assert "acceptable_status" in issue.message
    assert "acceptable_statuses" in (issue.hint or "")


def test_expectation_evidence_must_resolve(tmp_path: Path):
    set_dir = make_authored_set(
        tmp_path,
        expectations_text=STRONG_EXPECTATIONS.replace(
            "requirement:FR1", "requirement:FR9"
        ),
    )
    issues = validate_set(set_dir)
    issue = _find(issues, "expectations.evidence_unresolved")
    assert "requirement:FR9" in issue.message
    assert "reference_not_found" in issue.message


def test_held_out_fixture_content_is_rejected_and_never_read(
    copied_set: Path, monkeypatch: pytest.MonkeyPatch
):
    leaked = copied_set / "us_adversarial"
    leaked.mkdir()
    (leaked / "fixture.md").write_text("do not read me", encoding="utf-8")

    original = Path.read_text

    def guarded(self: Path, *args: object, **kwargs: object) -> str:
        if "us_adversarial" in str(self):
            raise AssertionError("the kit read a held-out fixture")
        return original(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_text", guarded)

    issues = validate_set(copied_set)
    issue = _find(issues, "held_out.present")
    assert "us_adversarial" in issue.message


def test_convert_refuses_to_emit_a_held_out_fixture(
    tmp_path: Path, copied_set: Path
):
    leaked = copied_set / "us_adversarial"
    leaked.mkdir()
    (leaked / "fixture.md").write_text("do not read me", encoding="utf-8")
    (leaked / "expectations.md").write_text("do not read me", encoding="utf-8")

    result = convert_set(copied_set, tmp_path / "generated")
    assert result.converted == []
    assert any(issue.code == "held_out.present" for issue in result.issues)


def test_convert_refuses_a_held_out_fixture_id(tmp_path: Path, copied_set: Path):
    result = convert_set(
        copied_set,
        tmp_path / "generated",
        only={"us_adversarial"},
    )
    assert result.converted == []
    assert any(
        issue.code == "convert.held_out_requested" for issue in result.issues
    )


def test_parse_error_carries_line_number(tmp_path: Path):
    set_dir = make_authored_set(
        tmp_path,
        fixture_text=EXAMPLE.read_text(encoding="utf-8").replace(
            "- code (string, 7 chars, primary key, unique)",
            "- code without parentheses",
        ),
    )
    path = set_dir / "us_strong" / "fixture.md"
    with pytest.raises(CalibrationInputError) as raised:
        load_fixture_document(path)
    issue = _find(raised.value.issues, "fixture.unexpected_entity_bullet")
    assert issue.line is not None
    assert "key:" in (issue.hint or "")


def test_expectation_file_can_be_loaded(tmp_path: Path):
    set_dir = make_authored_set(tmp_path)
    expectations = load_expectations(set_dir / "us_strong" / "expectations.md")
    assert expectations.fixture_id == "us_strong"
    criterion = expectations.criteria[0]
    assert criterion.criterion_id == "scope.requirement_focus"
    assert {status.value for status in criterion.acceptable_statuses} == {
        "pass",
        "partial",
    }
    assert [ref.artifact_id for ref in criterion.evidence_should_cite] == [
        "FR1",
        "NFR1",
    ]


def _find(issues, code: str):  # type: ignore[no-untyped-def]
    matches = [issue for issue in issues if issue.code == code]
    assert matches, f"expected {code}; got {[issue.code for issue in issues]}"
    return matches[0]

"""Parse per-fixture expectation files.

An expectation file records, per criterion, the acceptable status set, the
artifacts the rationale should be able to cite, claims the rationale must not
make, and a short human rationale. Set-level ordering lives in the manifest.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from groundwork.contracts import ArtifactRef, CriterionStatus

from .errors import CalibrationInputError, ValidationIssue
from .fixtures import EXPECTATIONS_FILENAME
from .manifest import FixtureClass, parse_fixture_class
from .markdown import MarkdownDocument, Section, parse_table
from .refs import parse_artifact_ref

_CRITERION_ID = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*$")
_CRITERION_HEADING = re.compile(r"^Criterion:\s*(.+)$", re.IGNORECASE)
_FIXTURE_KEYS = {"fixture_id", "class"}
_LIST_FIELDS = {"acceptable_statuses", "evidence_should_cite", "must_not_claim"}
_SCALAR_FIELDS = {"rationale"}
_FIELDS = _LIST_FIELDS | _SCALAR_FIELDS


@dataclass(frozen=True)
class CriterionExpectation:
    criterion_id: str
    acceptable_statuses: tuple[CriterionStatus, ...]
    evidence_should_cite: tuple[ArtifactRef, ...]
    must_not_claim: tuple[str, ...]
    rationale: str
    line: int


@dataclass(frozen=True)
class FixtureExpectations:
    source: Path
    fixture_id: str
    fixture_class: FixtureClass
    criteria: tuple[CriterionExpectation, ...]


def load_expectations(path: Path) -> FixtureExpectations:
    issues: list[ValidationIssue] = []
    if not path.is_file():
        issues.append(
            ValidationIssue(
                code="expectations.missing_file",
                message=f"expectations file not found: {path}",
                path=path,
                hint=f"expected {EXPECTATIONS_FILENAME} inside the fixture directory",
            )
        )
        raise CalibrationInputError(issues)
    document = MarkdownDocument(path, path.read_text(encoding="utf-8"), issues)
    fixture_id, fixture_class = _fixture_identity(document)
    criteria = _criteria(document)
    if not criteria:
        issues.append(
            ValidationIssue(
                code="expectations.empty",
                message="the expectation file declares no criteria",
                path=path,
                hint='add at least one "## Criterion: <id>" block',
            )
        )
    if issues:
        raise CalibrationInputError(issues)
    return FixtureExpectations(
        source=path,
        fixture_id=fixture_id,
        fixture_class=fixture_class,
        criteria=tuple(criteria),
    )


def _fixture_identity(document: MarkdownDocument) -> tuple[str, FixtureClass]:
    path = document.path
    section = document.require_section(
        "Fixture",
        hint='add a "## Fixture" table with fixture_id and class',
    )
    if section is None:
        return "", FixtureClass.STRONG
    table = parse_table(
        document,
        section.body,
        table_name="Fixture",
        required={"field", "value"},
        optional=set(),
    )
    values: dict[str, str] = {}
    if table is None:
        return "", FixtureClass.STRONG
    for row in table.rows:
        key = table.cell(row, "field")
        value = table.cell(row, "value")
        if key not in _FIXTURE_KEYS:
            document.issues.append(
                ValidationIssue(
                    code="expectations.unknown_fixture_field",
                    message=f'Fixture table has unknown field "{key}"',
                    path=path,
                    line=row.line,
                    hint=f"allowed fields: {', '.join(sorted(_FIXTURE_KEYS))}",
                )
            )
            continue
        values[key] = value
    for key in sorted(_FIXTURE_KEYS):
        if not values.get(key):
            document.issues.append(
                ValidationIssue(
                    code="expectations.missing_fixture_field",
                    message=f'Fixture table is missing required field "{key}"',
                    path=path,
                    line=section.line,
                    hint=f"allowed fields: {', '.join(sorted(_FIXTURE_KEYS))}",
                )
            )
    fixture_class = parse_fixture_class(values.get("class", ""))
    if values.get("class") and fixture_class is None:
        document.issues.append(
            ValidationIssue(
                code="expectations.unknown_class",
                message=f'unknown fixture class "{values["class"]}"',
                path=path,
                hint=(
                    "use one of: strong, mediocre, broken, "
                    "unconventional_valid, adversarial"
                ),
            )
        )
    return values.get("fixture_id", ""), fixture_class or FixtureClass.STRONG


def _criteria(document: MarkdownDocument) -> list[CriterionExpectation]:
    criteria: list[CriterionExpectation] = []
    seen: set[str] = set()
    for section in document.all_sections:
        match = _CRITERION_HEADING.match(section.title)
        if match is None:
            continue
        criterion_id = match.group(1).strip()
        if not _CRITERION_ID.fullmatch(criterion_id):
            document.issues.append(
                ValidationIssue(
                    code="expectations.invalid_criterion_id",
                    message=f'invalid criterion id "{criterion_id}"',
                    path=document.path,
                    line=section.line,
                    hint="use a dotted lower-case id such as scope.requirement_focus",
                )
            )
            continue
        if criterion_id in seen:
            document.issues.append(
                ValidationIssue(
                    code="expectations.duplicate_criterion",
                    message=f'criterion "{criterion_id}" is declared more than once',
                    path=document.path,
                    line=section.line,
                )
            )
            continue
        seen.add(criterion_id)
        parsed = _parse_criterion(document, section, criterion_id)
        if parsed is not None:
            criteria.append(parsed)
    return criteria


def _parse_criterion(
    document: MarkdownDocument, section: Section, criterion_id: str
) -> CriterionExpectation | None:
    values: dict[str, list[tuple[str, int]]] = {}
    current: str | None = None
    for line in section.body:
        if not line.text.strip():
            continue
        indented = line.text[: len(line.text) - len(line.text.lstrip())]
        stripped = line.text.strip()
        if stripped.startswith("- "):
            body = stripped[2:].strip()
            if indented:
                if current is None or current not in _LIST_FIELDS:
                    document.issues.append(
                        ValidationIssue(
                            code="expectations.unexpected_list_item",
                            message=f'list item "{body}" does not belong to a list field',
                            path=document.path,
                            line=line.number,
                            hint=f"list fields: {', '.join(sorted(_LIST_FIELDS))}",
                        )
                    )
                    continue
                values[current].append((body, line.number))
                continue
            key, separator, value = body.partition(":")
            key = key.strip()
            if not separator:
                document.issues.append(
                    ValidationIssue(
                        code="expectations.expected_field",
                        message=f'expected "- <field>: <value>", found "{body}"',
                        path=document.path,
                        line=line.number,
                        hint=f"allowed fields: {', '.join(sorted(_FIELDS))}",
                    )
                )
                continue
            if key not in _FIELDS:
                document.issues.append(
                    ValidationIssue(
                        code="expectations.unknown_field",
                        message=f'unknown expectation field "{key}"',
                        path=document.path,
                        line=line.number,
                        hint=f"allowed fields: {', '.join(sorted(_FIELDS))}",
                    )
                )
                continue
            current = key
            values.setdefault(key, [])
            value = value.strip()
            if value:
                values[key].append((value, line.number))
            continue
        if current == "rationale":
            previous = values.get("rationale", [])
            if previous:
                text, number = previous[-1]
                values["rationale"][-1] = (f"{text} {stripped}", number)
            else:
                values.setdefault("rationale", []).append((stripped, line.number))
            continue
        document.issues.append(
            ValidationIssue(
                code="expectations.unexpected_text",
                message=f'unexpected text in criterion "{criterion_id}": "{stripped}"',
                path=document.path,
                line=line.number,
                hint="use '- field: value' bullets",
            )
        )

    for field in sorted(_FIELDS):
        if field not in values or not values[field]:
            document.issues.append(
                ValidationIssue(
                    code="expectations.missing_field",
                    message=f'criterion "{criterion_id}" is missing field "{field}"',
                    path=document.path,
                    line=section.line,
                    hint=f"required fields: {', '.join(sorted(_FIELDS))}",
                )
            )

    statuses = _parse_statuses(document, values.get("acceptable_statuses", []))
    evidence = _parse_evidence(document, values.get("evidence_should_cite", []))
    claims = tuple(value for value, _ in values.get("must_not_claim", []))
    rationale = " ".join(value for value, _ in values.get("rationale", [])).strip()
    if not rationale:
        return None
    return CriterionExpectation(
        criterion_id=criterion_id,
        acceptable_statuses=statuses,
        evidence_should_cite=evidence,
        must_not_claim=claims,
        rationale=rationale,
        line=section.line,
    )


def _parse_statuses(
    document: MarkdownDocument, raw: list[tuple[str, int]]
) -> tuple[CriterionStatus, ...]:
    statuses: list[CriterionStatus] = []
    for value, line in raw:
        for token in re.split(r"[,;\s]+", value):
            if not token:
                continue
            try:
                status = CriterionStatus(token)
            except ValueError:
                allowed = ", ".join(item.value for item in CriterionStatus)
                document.issues.append(
                    ValidationIssue(
                        code="expectations.invalid_status",
                        message=f'unknown acceptable status "{token}"',
                        path=document.path,
                        line=line,
                        hint=f"allowed statuses: {allowed}",
                    )
                )
                continue
            if status not in statuses:
                statuses.append(status)
    if not statuses:
        document.issues.append(
            ValidationIssue(
                code="expectations.empty_statuses",
                message="acceptable_statuses must list at least one status",
                path=document.path,
                hint="for example: - acceptable_statuses: pass, partial",
            )
        )
    return tuple(statuses)


def _parse_evidence(
    document: MarkdownDocument, raw: list[tuple[str, int]]
) -> tuple[ArtifactRef, ...]:
    evidence: list[ArtifactRef] = []
    for value, line in raw:
        for token in re.split(r"[,;\s]+", value):
            if not token:
                continue
            reference = parse_artifact_ref(
                token,
                path=document.path,
                line=line,
                issues=document.issues,
                context="evidence_should_cite",
            )
            if reference is not None:
                evidence.append(reference)
    return tuple(evidence)

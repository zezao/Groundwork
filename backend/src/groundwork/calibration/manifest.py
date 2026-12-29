"""The human-authored calibration set manifest.

One manifest describes a problem's fixture set: the version references needed
to build a revision snapshot, the fixture class matrix (including the held-out
entry, which records only an ID and a class), and the required aggregate
ordering across fixtures.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from groundwork.contracts import (
    InterviewerProfileRef,
    KnowledgeProfileRef,
    ProblemRef,
    RevisionVersionRefs,
    RubricRef,
)
from groundwork.contracts.version import SUPPORTED_GRAPH_SCHEMA_VERSIONS

from .errors import CalibrationInputError, ValidationIssue
from .markdown import MarkdownDocument, parse_table

MANIFEST_FILENAME = "manifest.md"


class FixtureClass(StrEnum):
    STRONG = "strong"
    MEDIOCRE = "mediocre"
    BROKEN = "broken"
    UNCONVENTIONAL_VALID = "unconventional_valid"
    ADVERSARIAL = "adversarial"


_CLASS_ALIASES = {
    "strong": FixtureClass.STRONG,
    "mediocre": FixtureClass.MEDIOCRE,
    "broken": FixtureClass.BROKEN,
    "unconventional_valid": FixtureClass.UNCONVENTIONAL_VALID,
    "unconventional_but_valid": FixtureClass.UNCONVENTIONAL_VALID,
    "unconventional but valid": FixtureClass.UNCONVENTIONAL_VALID,
    "unconventional-but-valid": FixtureClass.UNCONVENTIONAL_VALID,
    "unconventional": FixtureClass.UNCONVENTIONAL_VALID,
    "adversarial": FixtureClass.ADVERSARIAL,
}

#: Spec §10.11: eligibility for ``verified`` requires the complete ordering
#: matrix, so every manifest must declare these classes (authorable or held
#: out). Adversarial is required in effect for ``verified`` (the injection
#: gate is unmeasured and blocking without it) but is governed by the held-out
#: rules rather than this check.
_REQUIRED_ORDERING_CLASSES = (
    FixtureClass.STRONG,
    FixtureClass.MEDIOCRE,
    FixtureClass.BROKEN,
    FixtureClass.UNCONVENTIONAL_VALID,
)

_PROBLEM_KEYS = {
    "problem_id",
    "problem_version",
    "knowledge_profile_id",
    "knowledge_profile_version",
    "rubric_id",
    "rubric_version",
    "interviewer_profile_id",
    "interviewer_profile_version",
    "graph_schema_version",
}


@dataclass(frozen=True)
class FixtureEntry:
    fixture_id: str
    fixture_class: FixtureClass
    held_out: bool
    line: int


@dataclass(frozen=True)
class OrderingRequirement:
    higher_fixture_id: str
    lower_fixture_id: str
    line: int


@dataclass(frozen=True)
class CalibrationManifest:
    problem_id: str
    problem_version: str
    knowledge_profile_id: str
    knowledge_profile_version: str
    rubric_id: str
    rubric_version: str
    interviewer_profile_id: str
    interviewer_profile_version: str
    graph_schema_version: int
    fixtures: tuple[FixtureEntry, ...]
    ordering: tuple[OrderingRequirement, ...]
    source: Path

    def fixture(self, fixture_id: str) -> FixtureEntry | None:
        return next(
            (entry for entry in self.fixtures if entry.fixture_id == fixture_id),
            None,
        )

    @property
    def held_out(self) -> tuple[FixtureEntry, ...]:
        return tuple(entry for entry in self.fixtures if entry.held_out)

    @property
    def authorable(self) -> tuple[FixtureEntry, ...]:
        return tuple(entry for entry in self.fixtures if not entry.held_out)

    def version_refs(self) -> RevisionVersionRefs:
        return RevisionVersionRefs(
            problem=ProblemRef(id=self.problem_id, version=self.problem_version),
            knowledge_profile=KnowledgeProfileRef(
                id=self.knowledge_profile_id,
                version=self.knowledge_profile_version,
            ),
            rubric=RubricRef(id=self.rubric_id, version=self.rubric_version),
            interviewer_profile=InterviewerProfileRef(
                id=self.interviewer_profile_id,
                version=self.interviewer_profile_version,
            ),
            graph_schema_version=self.graph_schema_version,
        )


def load_manifest(path: Path) -> CalibrationManifest:
    issues: list[ValidationIssue] = []
    text = _read(path, issues)
    if text is None:
        raise CalibrationInputError(issues)
    document = MarkdownDocument(path, text, issues)

    problem = _problem_values(document)
    authorable = _fixture_entries(document)
    held_out_entry = _held_out_entry(document)
    fixture_entries = list(authorable)
    if held_out_entry is not None:
        if any(
            entry.fixture_id == held_out_entry.fixture_id for entry in authorable
        ):
            issues.append(
                ValidationIssue(
                    code="manifest.duplicate_fixture_id",
                    message=(
                        f'held-out fixture "{held_out_entry.fixture_id}" also '
                        "appears in the Fixtures table"
                    ),
                    path=path,
                    line=held_out_entry.line,
                    hint="list an authorable fixture once, or only in Held out",
                )
            )
        fixture_entries.append(held_out_entry)
    ordering = _ordering(document, fixture_entries)

    if not fixture_entries:
        issues.append(
            ValidationIssue(
                code="manifest.empty",
                message="the manifest declares no fixtures",
                path=path,
                hint='add rows under "## Fixtures" and one entry under "## Held out"',
            )
        )

    _check_required_classes(document, fixture_entries)
    _check_graph_version(problem, path, issues)

    if issues:
        raise CalibrationInputError(issues)

    return CalibrationManifest(
        problem_id=problem["problem_id"],
        problem_version=problem["problem_version"],
        knowledge_profile_id=problem["knowledge_profile_id"],
        knowledge_profile_version=problem["knowledge_profile_version"],
        rubric_id=problem["rubric_id"],
        rubric_version=problem["rubric_version"],
        interviewer_profile_id=problem["interviewer_profile_id"],
        interviewer_profile_version=problem["interviewer_profile_version"],
        graph_schema_version=int(problem["graph_schema_version"]),
        fixtures=tuple(fixture_entries),
        ordering=tuple(ordering),
        source=path,
    )


def _problem_values(document: MarkdownDocument) -> dict[str, str]:
    path = document.path
    section = document.require_section(
        "Problem", hint='add a "## Problem" table with the set version references'
    )
    if section is None:
        return {key: "" for key in _PROBLEM_KEYS}

    table = parse_table(
        document,
        section.body,
        table_name="Problem",
        required={"field", "value"},
        optional=set(),
        after_label=None,
    )
    values: dict[str, str] = {}
    if table is None:
        return {key: "" for key in _PROBLEM_KEYS}
    for row in table.rows:
        key = table.cell(row, "field")
        value = table.cell(row, "value")
        if key not in _PROBLEM_KEYS:
            document.issues.append(
                ValidationIssue(
                    code="manifest.unknown_field",
                    message=f'Problem table has unknown field "{key}"',
                    path=path,
                    line=row.line,
                    hint=f"allowed fields: {', '.join(sorted(_PROBLEM_KEYS))}",
                )
            )
            continue
        if key in values:
            document.issues.append(
                ValidationIssue(
                    code="manifest.duplicate_field",
                    message=f'Problem field "{key}" is declared more than once',
                    path=path,
                    line=row.line,
                )
            )
            continue
        values[key] = value

    for key in sorted(_PROBLEM_KEYS):
        if not values.get(key):
            document.issues.append(
                ValidationIssue(
                    code="manifest.missing_field",
                    message=f'Problem table is missing required field "{key}"',
                    path=path,
                    line=section.line,
                    hint=f"allowed fields: {', '.join(sorted(_PROBLEM_KEYS))}",
                )
            )
    return values


def _fixture_entries(document: MarkdownDocument) -> list[FixtureEntry]:
    path = document.path
    section = document.require_section(
        "Fixtures", hint='add a "## Fixtures" table listing fixture_id and class'
    )
    if section is None:
        return []
    table = parse_table(
        document,
        section.body,
        table_name="Fixtures",
        required={"fixture_id", "class"},
        optional=set(),
    )
    if table is None:
        return []

    entries: list[FixtureEntry] = []
    seen: set[str] = set()
    for row in table.rows:
        fixture_id = table.cell(row, "fixture_id")
        raw_class = table.cell(row, "class")
        if not fixture_id:
            document.issues.append(
                ValidationIssue(
                    code="manifest.empty_fixture_id",
                    message="Fixtures row has an empty fixture_id",
                    path=path,
                    line=row.line,
                )
            )
            continue
        if fixture_id in seen:
            document.issues.append(
                ValidationIssue(
                    code="manifest.duplicate_fixture_id",
                    message=f'fixture_id "{fixture_id}" is declared more than once',
                    path=path,
                    line=row.line,
                )
            )
            continue
        seen.add(fixture_id)
        fixture_class = _parse_class(raw_class, document, row.line)
        if fixture_class is None:
            continue
        entries.append(
            FixtureEntry(
                fixture_id=fixture_id,
                fixture_class=fixture_class,
                held_out=False,
                line=row.line,
            )
        )
    return entries


def _held_out_entry(document: MarkdownDocument) -> FixtureEntry | None:
    path = document.path
    section = document.section("Held out")
    if section is None:
        document.issues.append(
            ValidationIssue(
                code="manifest.missing_held_out",
                message='missing required section "## Held out"',
                path=path,
                hint=(
                    "record exactly one held-out fixture with only its fixture_id "
                    "and class; never put its content in the repository"
                ),
            )
        )
        return None
    table = parse_table(
        document,
        section.body,
        table_name="Held out",
        required={"fixture_id", "class"},
        optional=set(),
    )
    if table is None:
        return None
    if len(table.rows) != 1:
        document.issues.append(
            ValidationIssue(
                code="manifest.held_out_count",
                message=(
                    f"Held out section declares {len(table.rows)} fixtures; "
                    "exactly one is required"
                ),
                path=path,
                line=section.line,
                hint="keep one row: | fixture_id | class |",
            )
        )
        return None
    row = table.rows[0]
    fixture_id = table.cell(row, "fixture_id")
    if not fixture_id:
        document.issues.append(
            ValidationIssue(
                code="manifest.empty_fixture_id",
                message="Held out row has an empty fixture_id",
                path=path,
                line=row.line,
            )
        )
        return None
    fixture_class = _parse_class(table.cell(row, "class"), document, row.line)
    if fixture_class is None:
        return None
    return FixtureEntry(
        fixture_id=fixture_id,
        fixture_class=fixture_class,
        held_out=True,
        line=row.line,
    )



def _ordering(
    document: MarkdownDocument, entries: list[FixtureEntry]
) -> list[OrderingRequirement]:
    path = document.path
    section = document.section_any(["Required ordering", "Ordering"])
    if section is None:
        document.issues.append(
            ValidationIssue(
                code="manifest.missing_ordering",
                message='missing required section "## Required ordering"',
                path=path,
                hint="list higher/lower fixture pairs that must rank in order",
            )
        )
        return []
    table = parse_table(
        document,
        section.body,
        table_name="Required ordering",
        required={"higher", "lower"},
        optional=set(),
    )
    if table is None:
        return []

    known = {entry.fixture_id for entry in entries}
    requirements: list[OrderingRequirement] = []
    seen: set[tuple[str, str]] = set()
    for row in table.rows:
        higher = table.cell(row, "higher")
        lower = table.cell(row, "lower")
        if higher not in known:
            document.issues.append(
                ValidationIssue(
                    code="manifest.unknown_ordering_fixture",
                    message=f'ordering references unknown fixture "{higher}"',
                    path=path,
                    line=row.line,
                    hint="use a fixture_id declared in the Fixtures table",
                )
            )
            continue
        if lower not in known:
            document.issues.append(
                ValidationIssue(
                    code="manifest.unknown_ordering_fixture",
                    message=f'ordering references unknown fixture "{lower}"',
                    path=path,
                    line=row.line,
                    hint="use a fixture_id declared in the Fixtures table",
                )
            )
            continue
        if higher == lower:
            document.issues.append(
                ValidationIssue(
                    code="manifest.self_ordering",
                    message=f'ordering places "{higher}" above itself',
                    path=path,
                    line=row.line,
                )
            )
            continue
        pair = (higher, lower)
        if pair in seen:
            continue
        seen.add(pair)
        requirements.append(
            OrderingRequirement(
                higher_fixture_id=higher, lower_fixture_id=lower, line=row.line
            )
        )

    _check_required_class_ordering(document, entries, seen)
    _check_ordering_cycles(document, requirements)
    return requirements


def _check_required_classes(
    document: MarkdownDocument, entries: list[FixtureEntry]
) -> None:
    """A manifest must declare the complete §10.11 ordering matrix.

    The class rows are the plan for the set; the fixture files themselves may
    still be unauthored (reported separately by the offline check), but the
    matrix must name every class the ordering gate measures.
    """

    present = {entry.fixture_class for entry in entries}
    for fixture_class in _REQUIRED_ORDERING_CLASSES:
        if fixture_class in present:
            continue
        document.issues.append(
            ValidationIssue(
                code="manifest.missing_required_class",
                message=(
                    f'the fixture matrix is missing the required '
                    f'"{fixture_class.value}" class'
                ),
                path=document.path,
                hint=(
                    "spec §10.11 eligibility requires Strong, Mediocre, "
                    "Broken, and Unconventional but valid; add a Fixtures "
                    "row (or a Held out entry) for the missing class"
                ),
            )
        )


def _check_required_class_ordering(
    document: MarkdownDocument,
    entries: list[FixtureEntry],
    edges: set[tuple[str, str]],
) -> None:
    by_class: dict[FixtureClass, str] = {}
    for entry in entries:
        by_class.setdefault(entry.fixture_class, entry.fixture_id)

    def require(higher_class: FixtureClass, lower_class: FixtureClass) -> None:
        higher = by_class.get(higher_class)
        lower = by_class.get(lower_class)
        if higher is None or lower is None:
            return
        if (higher, lower) not in edges:
            document.issues.append(
                ValidationIssue(
                    code="manifest.missing_required_ordering",
                    message=(
                        f"required ordering {higher} >= {lower} is not declared "
                        f"for the {higher_class.value} and {lower_class.value} classes"
                    ),
                    path=document.path,
                    hint=f'add a row "| {higher} | {lower} |" under Required ordering',
                )
            )

    # Spec §10.11: eligibility for ``verified`` requires the complete
    # ordering matrix, so the three ordering edges are required whenever the
    # classes are present (a class missing entirely is reported by
    # _check_required_classes).
    require(FixtureClass.STRONG, FixtureClass.MEDIOCRE)
    require(FixtureClass.MEDIOCRE, FixtureClass.BROKEN)
    require(FixtureClass.UNCONVENTIONAL_VALID, FixtureClass.MEDIOCRE)


def _check_ordering_cycles(
    document: MarkdownDocument, requirements: list[OrderingRequirement]
) -> None:
    adjacency: dict[str, list[str]] = {}
    for requirement in requirements:
        adjacency.setdefault(requirement.higher_fixture_id, []).append(
            requirement.lower_fixture_id
        )
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str, trail: list[str]) -> bool:
        if node in visiting:
            cycle = " -> ".join(trail + [node])
            document.issues.append(
                ValidationIssue(
                    code="manifest.ordering_cycle",
                    message=f"Required ordering contains a cycle: {cycle}",
                    path=document.path,
                    hint="remove one of the conflicting ordering rows",
                )
            )
            return True
        if node in visited:
            return False
        visiting.add(node)
        for child in adjacency.get(node, []):
            if visit(child, trail + [node]):
                return True
        visiting.remove(node)
        visited.add(node)
        return False

    for node in list(adjacency):
        visit(node, [])


def _check_graph_version(
    problem: dict[str, str], path: Path, issues: list[ValidationIssue]
) -> None:
    raw = problem.get("graph_schema_version", "")
    if not raw:
        return
    try:
        version = int(raw)
    except ValueError:
        issues.append(
            ValidationIssue(
                code="manifest.invalid_graph_schema_version",
                message=f'graph_schema_version must be an integer, found "{raw}"',
                path=path,
            )
        )
        return
    if version not in SUPPORTED_GRAPH_SCHEMA_VERSIONS:
        issues.append(
            ValidationIssue(
                code="manifest.unsupported_graph_schema_version",
                message=f"graph schema version {version} is not supported",
                path=path,
                hint=(
                    "supported versions: "
                    + ", ".join(str(item) for item in sorted(SUPPORTED_GRAPH_SCHEMA_VERSIONS))
                ),
            )
        )


def parse_fixture_class(value: str) -> FixtureClass | None:
    return _CLASS_ALIASES.get(value.strip().lower())


def _parse_class(
    value: str, document: MarkdownDocument, line: int
) -> FixtureClass | None:
    fixture_class = parse_fixture_class(value)
    if fixture_class is not None:
        return fixture_class
    document.issues.append(
        ValidationIssue(
            code="manifest.unknown_class",
            message=f'unknown fixture class "{value}"',
            path=document.path,
            line=line,
            hint=(
                "use one of: strong, mediocre, broken, "
                "unconventional_valid, adversarial"
            ),
        )
    )
    return None


def _read(path: Path, issues: list[ValidationIssue]) -> str | None:
    if not path.is_file():
        issues.append(
            ValidationIssue(
                code="manifest.missing_file",
                message=f"manifest file not found: {path}",
                path=path,
                hint=f"expected {MANIFEST_FILENAME} inside the problem set directory",
            )
        )
        return None
    return path.read_text(encoding="utf-8")

"""Directory-level validation and offline conversion for fixture sets.

The kit never imports the LLM gateway. ``check`` installs a network guard and
fails if anything attempts a provider connection, which is stronger than
mocking a gateway: there is no code path that can spend a real token.
"""

from __future__ import annotations

import socket
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from groundwork.contracts import RevisionSnapshot, resolve_field, validate_graph_structure

from .convert import (
    build_document_projection,
    build_snapshot,
    serialize_snapshot,
)
from .errors import CalibrationInputError, ValidationIssue, has_errors
from .expectations import FixtureExpectations, load_expectations
from .fixtures import (
    EXPECTATIONS_FILENAME,
    FIXTURE_FILENAME,
    FixtureDocument,
    load_fixture_document,
)
from .manifest import MANIFEST_FILENAME, CalibrationManifest, FixtureEntry, load_manifest


@dataclass
class CheckResult:
    issues: list[ValidationIssue] = field(default_factory=list)
    converted: list[Path] = field(default_factory=list)
    sets: list[Path] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not has_errors(self.issues)


@dataclass(frozen=True)
class FixtureFiles:
    entry: FixtureEntry
    fixture_path: Path
    expectations_path: Path


def discover_sets(root: Path) -> list[Path]:
    if root.is_file():
        if root.name == MANIFEST_FILENAME:
            return [root.parent]
        return []
    if (root / MANIFEST_FILENAME).is_file():
        return [root]
    return sorted(
        path.parent for path in root.glob(f"*/{MANIFEST_FILENAME}") if path.is_file()
    )


def fixture_files(set_dir: Path, entry: FixtureEntry) -> FixtureFiles:
    fixture_dir = set_dir / entry.fixture_id
    return FixtureFiles(
        entry=entry,
        fixture_path=fixture_dir / FIXTURE_FILENAME,
        expectations_path=fixture_dir / EXPECTATIONS_FILENAME,
    )


def validate_set(set_dir: Path, *, require_complete: bool = False) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    manifest = _load_manifest(set_dir, issues)
    if manifest is None:
        return issues

    issues.extend(_held_out_checks(set_dir, manifest))

    loaded: dict[str, FixtureDocument] = {}
    for entry in manifest.authorable:
        files = fixture_files(set_dir, entry)
        missing = [
            path
            for path in (files.fixture_path, files.expectations_path)
            if not path.is_file()
        ]
        if missing:
            if require_complete:
                issues.append(
                    ValidationIssue(
                        code="fixture.missing_files",
                        message=(
                            f'fixture "{entry.fixture_id}" is incomplete; missing: '
                            + ", ".join(str(path.name) for path in missing)
                        ),
                        path=set_dir / entry.fixture_id,
                        hint=(
                            "copy the class template into the fixture directory "
                            "and author both files"
                        ),
                    )
                )
            else:
                issues.append(
                    ValidationIssue(
                        code="fixture.not_authored_yet",
                        message=f'fixture "{entry.fixture_id}" has not been authored yet',
                        severity="warning",
                        path=set_dir / entry.fixture_id,
                        hint="author it before the acceptance calibration run",
                    )
                )
            continue
        try:
            document = load_fixture_document(files.fixture_path)
        except CalibrationInputError as exc:
            issues.extend(exc.issues)
            continue
        try:
            expectations = load_expectations(files.expectations_path)
        except CalibrationInputError as exc:
            issues.extend(exc.issues)
            continue
        issues.extend(validate_fixture_document(document, entry))
        issues.extend(validate_expectations(expectations, document, entry))
        loaded[entry.fixture_id] = document

    issues.extend(_coverage_warnings(manifest, loaded))
    return issues


def validate_fixture_document(
    document: FixtureDocument, entry: FixtureEntry
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    for error in validate_graph_structure(document.graph_document):
        issues.append(
            ValidationIssue(
                code=error.code,
                message=error.message,
                path=document.source,
                hint="fix the graph table; the fixture must satisfy the graph contract",
            )
        )

    entity_ids = {entity.id for entity in document.entities}
    for entity in document.entities:
        for relationship in entity.relationships:
            if relationship.target_entity_id not in entity_ids:
                issues.append(
                    ValidationIssue(
                        code="fixture.unknown_relationship_target",
                        message=(
                            f'entity "{entity.id}" relates to unknown entity '
                            f'"{relationship.target_entity_id}"'
                        ),
                        path=document.source,
                        hint="use an entity id declared in the same fixture",
                    )
                )

    requirement_ids = {
        requirement.id for requirement in document.functional_requirements
    }
    for operation in document.api_operations:
        for requirement_id in operation.supports_requirement_ids or []:
            if requirement_id not in requirement_ids:
                issues.append(
                    ValidationIssue(
                        code="fixture.unknown_supported_requirement",
                        message=(
                            f'API operation "{operation.id}" supports unknown '
                            f'requirement "{requirement_id}"'
                        ),
                        path=document.source,
                        hint="use an FR id declared in Functional requirements",
                    )
                )

    projection = build_document_projection(document)
    for probe in document.probes:
        for reference in probe.references:
            resolved = resolve_field(projection, reference)
            if resolved.text is None:
                issues.append(
                    ValidationIssue(
                        code="fixture.probe_reference_unresolved",
                        message=(
                            f'{probe.probe_id} references '
                            f"{reference.artifact_type.value}:{reference.artifact_id}"
                            f" but it does not resolve ({resolved.reason})"
                        ),
                        path=document.source,
                        hint="reference an artifact declared in this fixture",
                    )
                )

    issues.extend(_phase_gate_checks(document))
    return issues


def validate_expectations(
    expectations: FixtureExpectations,
    document: FixtureDocument,
    entry: FixtureEntry,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if expectations.fixture_id != entry.fixture_id:
        issues.append(
            ValidationIssue(
                code="expectations.fixture_id_mismatch",
                message=(
                    f'expectations declare fixture_id "{expectations.fixture_id}" '
                    f'but the manifest entry is "{entry.fixture_id}"'
                ),
                path=expectations.source,
                hint="change fixture_id or move the file into the right directory",
            )
        )
    if expectations.fixture_class is not entry.fixture_class:
        issues.append(
            ValidationIssue(
                code="expectations.class_mismatch",
                message=(
                    f'expectations declare class "{expectations.fixture_class.value}" '
                    f'but the manifest entry is "{entry.fixture_class.value}"'
                ),
                path=expectations.source,
                hint="keep the class in the manifest and the expectation file in sync",
            )
        )

    projection = build_document_projection(document)
    for criterion in expectations.criteria:
        for reference in criterion.evidence_should_cite:
            resolved = resolve_field(projection, reference)
            if resolved.text is None:
                issues.append(
                    ValidationIssue(
                        code="expectations.evidence_unresolved",
                        message=(
                            f'criterion "{criterion.criterion_id}" cites '
                            f"{reference.artifact_type.value}:{reference.artifact_id}"
                            f" but it does not resolve ({resolved.reason})"
                        ),
                        path=expectations.source,
                        line=criterion.line,
                        hint="cite an artifact that exists in the fixture document",
                    )
                )
            elif not resolved.citable:
                issues.append(
                    ValidationIssue(
                        code="expectations.evidence_not_citable",
                        message=(
                            f'criterion "{criterion.criterion_id}" cites '
                            f"{reference.artifact_type.value}:{reference.artifact_id}"
                            f" but that field is not candidate-authored ({resolved.reason})"
                        ),
                        path=expectations.source,
                        line=criterion.line,
                        hint="cite candidate artifacts, not interviewer-authored text",
                    )
                )
    return issues


def convert_set(
    set_dir: Path,
    out_dir: Path,
    *,
    only: set[str] | None = None,
    validate: bool = True,
) -> CheckResult:
    result = CheckResult(sets=[set_dir])
    manifest = _load_manifest(set_dir, result.issues)
    if manifest is None:
        return result

    if only:
        for entry in manifest.held_out:
            if entry.fixture_id in only:
                result.issues.append(
                    ValidationIssue(
                        code="convert.held_out_requested",
                        message=(
                            f'"{entry.fixture_id}" is held out; the kit must never '
                            "read or convert it"
                        ),
                        path=set_dir / entry.fixture_id,
                        hint=(
                            "run the held-out fixture only through the human-owned "
                            "acceptance path, outside the repository"
                        ),
                    )
                )

    result.issues.extend(_held_out_checks(set_dir, manifest))
    for entry in manifest.authorable:
        if only is not None and entry.fixture_id not in only:
            continue
        files = fixture_files(set_dir, entry)
        if not files.fixture_path.is_file() or not files.expectations_path.is_file():
            continue
        before = len(result.issues)
        try:
            document = load_fixture_document(files.fixture_path)
            expectations = load_expectations(files.expectations_path)
        except CalibrationInputError as exc:
            result.issues.extend(exc.issues)
            continue
        if validate:
            result.issues.extend(validate_fixture_document(document, entry))
            result.issues.extend(
                validate_expectations(expectations, document, entry)
            )
        if has_errors(result.issues[before:]):
            continue
        try:
            snapshot = build_snapshot(document, manifest, entry)
        except CalibrationInputError as exc:
            result.issues.extend(exc.issues)
            continue
        first = serialize_snapshot(snapshot)
        if first != serialize_snapshot(build_snapshot(document, manifest, entry)):
            result.issues.append(
                ValidationIssue(
                    code="convert.nondeterministic",
                    message=f'conversion of "{entry.fixture_id}" is not deterministic',
                    path=files.fixture_path,
                )
            )
            continue
        destination = out_dir / manifest.problem_id / f"{entry.fixture_id}.snapshot.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(first, encoding="utf-8")
        result.converted.append(destination)
    return result


def check_sets(
    root: Path, out_dir: Path, *, require_complete: bool = False
) -> CheckResult:
    result = CheckResult()
    sets = discover_sets(root)
    if not sets:
        result.issues.append(
            ValidationIssue(
                code="check.no_sets",
                message=(
                    "no calibration set (a directory with "
                    f"{MANIFEST_FILENAME}) found under {root}"
                ),
                path=root,
            )
        )
        return result

    with no_network():
        for set_dir in sets:
            result.sets.append(set_dir)
            before = len(result.issues)
            result.issues.extend(
                validate_set(set_dir, require_complete=require_complete)
            )
            if has_errors(result.issues[before:]):
                continue
            converted = convert_set(set_dir, out_dir, validate=False)
            result.issues.extend(converted.issues)
            result.converted.extend(converted.converted)

    for destination in result.converted:
        try:
            RevisionSnapshot.model_validate_json(
                destination.read_text(encoding="utf-8")
            )
        except ValueError as exc:
            result.issues.append(
                ValidationIssue(
                    code="check.invalid_snapshot",
                    message=f"converted snapshot does not validate: {exc}",
                    path=destination,
                )
            )
    return result


def _load_manifest(
    set_dir: Path, issues: list[ValidationIssue]
) -> CalibrationManifest | None:
    try:
        return load_manifest(set_dir / MANIFEST_FILENAME)
    except CalibrationInputError as exc:
        issues.extend(exc.issues)
        return None


def _held_out_checks(
    set_dir: Path, manifest: CalibrationManifest
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for entry in manifest.held_out:
        leaked = set_dir / entry.fixture_id
        if leaked.exists():
            issues.append(
                ValidationIssue(
                    code="held_out.present",
                    message=(
                        f'held-out fixture "{entry.fixture_id}" is present in the '
                        "repository at this path"
                    ),
                    path=leaked,
                    hint=(
                        "remove it from the repository and every agent workspace; "
                        "the manifest must record only its id and class"
                    ),
                )
            )
    return issues


def _coverage_warnings(
    manifest: CalibrationManifest, loaded: dict[str, FixtureDocument]
) -> list[ValidationIssue]:
    if not loaded:
        return []
    issues: list[ValidationIssue] = []
    if not any(document.has_completed_deep_dive for document in loaded.values()):
        issues.append(
            ValidationIssue(
                code="set.no_completed_deep_dive",
                message="no authored fixture in this set includes a completed Deep Dive transcript",
                severity="warning",
                path=manifest.source,
                hint=(
                    "spec §10.11 expects at least one completed and one skipped "
                    "Deep Dive across the set; the held-out fixture may cover one"
                ),
            )
        )
    if not any(document.has_skipped_deep_dive for document in loaded.values()):
        issues.append(
            ValidationIssue(
                code="set.no_skipped_deep_dive",
                message="no authored fixture in this set includes skipped Deep Dives",
                severity="warning",
                path=manifest.source,
                hint=(
                    "spec §10.11 expects at least one completed and one skipped "
                    "Deep Dive across the set; the held-out fixture may cover one"
                ),
            )
        )
    return issues


def _phase_gate_checks(document: FixtureDocument) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if len(document.functional_requirements) < 2:
        issues.append(
            ValidationIssue(
                code="fixture.phase1_gate",
                message="a complete submission records at least two functional requirements",
                path=document.source,
                hint="add functional requirement rows",
            )
        )
    if not any(
        _has_numeric_target(nfr.text, nfr.threshold)
        for nfr in document.non_functional_requirements
    ):
        issues.append(
            ValidationIssue(
                code="fixture.phase1_gate",
                message="a complete submission records at least one NFR with a numeric target",
                path=document.source,
                hint=(
                    "put a number in the NFR text or set its structured threshold"
                ),
            )
        )
    if not document.entities:
        issues.append(
            ValidationIssue(
                code="fixture.phase2_gate",
                message="a complete submission records at least one entity",
                path=document.source,
            )
        )
    if not document.api_operations:
        issues.append(
            ValidationIssue(
                code="fixture.phase2_gate",
                message="a complete submission records at least one API operation",
                path=document.source,
            )
        )
    return issues


def _has_numeric_target(text: str, threshold: str | None) -> bool:
    if threshold is not None and threshold.strip():
        return True
    return any(character.isdigit() for character in text)


@contextmanager
def no_network() -> Iterator[None]:
    """Fail any attempt to open an outbound socket during a calibration check."""

    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_create_connection = socket.create_connection

    def blocked(*args: object, **kwargs: object) -> None:
        raise RuntimeError(
            "calibration check attempted network access; fixtures must convert offline"
        )

    socket.socket.connect = blocked  # type: ignore[method-assign]
    socket.socket.connect_ex = blocked  # type: ignore[assignment]
    socket.create_connection = blocked  # type: ignore[assignment]
    try:
        yield
    finally:
        socket.socket.connect = original_connect  # type: ignore[method-assign]
        socket.socket.connect_ex = original_connect_ex  # type: ignore[method-assign]
        socket.create_connection = original_create_connection

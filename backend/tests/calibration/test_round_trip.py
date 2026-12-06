"""Round-trip the walkthrough material through authoring -> snapshot -> projection."""

from __future__ import annotations

from pathlib import Path

from helpers import GOLDEN, make_authored_set

from groundwork.calibration import (
    build_document_projection,
    build_snapshot,
    has_errors,
    load_expectations,
    load_fixture_document,
    load_manifest,
    serialize_snapshot,
    validate_set,
)
from groundwork.contracts import RevisionSnapshot, golden_json


def test_walkthrough_example_converts_to_the_frozen_snapshot(tmp_path: Path):
    set_dir = make_authored_set(tmp_path)

    issues = validate_set(set_dir)
    assert not has_errors(issues), "\n".join(issue.render() for issue in issues)

    manifest = load_manifest(set_dir / "manifest.md")
    entry = manifest.fixture("us_strong")
    assert entry is not None
    document = load_fixture_document(set_dir / "us_strong" / "fixture.md")
    load_expectations(set_dir / "us_strong" / "expectations.md")

    snapshot = build_snapshot(document, manifest, entry)
    first = serialize_snapshot(snapshot)
    second = serialize_snapshot(build_snapshot(document, manifest, entry))
    assert first == second, "conversion must be deterministic"

    parsed = RevisionSnapshot.model_validate_json(first)
    assert parsed == snapshot
    assert parsed.graph_layout.positions, "snapshot keeps a deterministic layout"
    assert parsed.deep_dive_probes == []


def test_walkthrough_projection_matches_the_golden_file(tmp_path: Path):
    set_dir = make_authored_set(tmp_path)
    manifest = load_manifest(set_dir / "manifest.md")
    entry = manifest.fixture("us_strong")
    assert entry is not None
    document = load_fixture_document(set_dir / "us_strong" / "fixture.md")
    snapshot = build_snapshot(document, manifest, entry)
    assert snapshot.graph_document.nodes

    projection = build_document_projection(document)
    assert golden_json(projection) == GOLDEN.read_text(encoding="utf-8")

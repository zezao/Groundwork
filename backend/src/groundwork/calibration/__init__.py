"""Calibration module (spec §10.11).

Owns calibration fixtures and expectations, the calibration runner CLI,
reports, and the verified-model registry. It is not part of the interactive
request path, and held-out fixtures never live in this repository.

The Milestone 0 authoring kit lives here: the human-readable fixture format,
its validator, and the mechanical converter to the frozen revision-snapshot
schema. See ``calibration/authoring.md`` for the format and workflow.
"""

from .check import (
    CheckResult,
    FixtureFiles,
    check_sets,
    convert_set,
    discover_sets,
    fixture_files,
    no_network,
    validate_expectations,
    validate_fixture_document,
    validate_set,
)
from .convert import build_document_projection, build_snapshot, serialize_snapshot
from .counters import (
    COUNTERS_FORMAT,
    CounterReadError,
    CountersSnapshot,
    read_counters,
)
from .errors import (
    CalibrationInputError,
    ValidationIssue,
    has_errors,
    render_issues,
)
from .expectations import (
    CriterionExpectation,
    FixtureExpectations,
    load_expectations,
)
from .fixtures import (
    EXPECTATIONS_FILENAME,
    FIXTURE_FILENAME,
    FixtureDocument,
    ProbeSpec,
    TranscriptTurnSpec,
    load_fixture_document,
)
from .manifest import (
    MANIFEST_FILENAME,
    CalibrationManifest,
    FixtureClass,
    FixtureEntry,
    OrderingRequirement,
    load_manifest,
    parse_fixture_class,
)

__all__ = [
    "CONFORMANCE_REPORT_SCHEMA",
    "COUNTERS_FORMAT",
    "EXPECTATIONS_FILENAME",
    "FIXTURE_FILENAME",
    "MANIFEST_FILENAME",
    "CalibrationInputError",
    "CalibrationManifest",
    "CheckResult",
    "CounterReadError",
    "CountersSnapshot",
    "CriterionExpectation",
    "FixtureClass",
    "FixtureDocument",
    "FixtureEntry",
    "FixtureExpectations",
    "FixtureFiles",
    "OrderingRequirement",
    "ProbeSpec",
    "TranscriptTurnSpec",
    "ValidationIssue",
    "build_document_projection",
    "build_snapshot",
    "check_sets",
    "convert_set",
    "discover_sets",
    "fixture_files",
    "has_errors",
    "load_expectations",
    "load_fixture_document",
    "load_manifest",
    "no_network",
    "parse_fixture_class",
    "read_counters",
    "render_issues",
    "serialize_snapshot",
    "validate_expectations",
    "validate_fixture_document",
    "validate_set",
]

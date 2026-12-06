"""Frozen schema and normalization versions for the Milestone 0 contract package.

Every serialized contract carries an explicit ``schema_version``. A change to a
field set, ordering rule, or normalization bumps the relevant version here and
in the checked-in golden file. See ``docs/contracts.md``.

The projection versions are deliberately *not* hash inputs (spec §8.3); they
are recorded on revisions, probes, and evaluations for auditability.
"""

from __future__ import annotations

ARTIFACT_SCHEMA_VERSION = 1
GRAPH_SCHEMA_VERSION = 1
GRAPH_LAYOUT_SCHEMA_VERSION = 1
GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION = 1
DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION = 1
REVISION_SNAPSHOT_SCHEMA_VERSION = 1
JUDGE_INPUT_SCHEMA_VERSION = 1
JUDGE_OUTPUT_SCHEMA_VERSION = 1
DEEP_DIVE_PROBE_SCHEMA_VERSION = 1
DEEP_DIVE_TURN_SCHEMA_VERSION = 1

EXCERPT_NORMALIZATION_VERSION = 1

#: A contract version is a positive integer. The version constants above are
#: the only values a frozen V1 reader accepts today; migrations are explicit.
SUPPORTED_GRAPH_SCHEMA_VERSIONS = frozenset({GRAPH_SCHEMA_VERSION})
SUPPORTED_EXCERPT_NORMALIZATION_VERSIONS = frozenset({EXCERPT_NORMALIZATION_VERSION})

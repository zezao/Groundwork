"""Graph persistence boundary: payload limits and save-time validation.

The frozen contracts own the graph shapes. This module owns the extra determin-
istic checks a *draft* must pass before it is stored. Two classes of problem are
deliberately separated (spec §5.2, §8.3):

* Hard structural defects (duplicate IDs, dangling endpoints, self-connections,
  malformed custom values, unsupported schema versions, layout entries for
  unknown nodes) make the payload not a valid ``GraphDocument``/``GraphLayout``,
  so a save is rejected.
* The Phase 3 completeness minimum (two or more connected nodes) is a gate, not
  a save rule. A saved artifact is not necessarily complete or valid, so an
  incomplete draft persists and the session exposes a failing Phase 3 gate.

The frozen ``validate_graph_structure`` bundles both classes of error. Its
``graph.no_connected_component`` code is therefore treated as gate-only here;
every other code blocks a save.
"""

from __future__ import annotations

import json

from groundwork.contracts import (
    GraphDocument,
    GraphLayout,
    GraphValidationError,
    validate_graph_structure,
)
from groundwork.contracts.version import GRAPH_LAYOUT_SCHEMA_VERSION

#: A whole canonical draft (document + layout) may not exceed this many UTF-8
#: bytes. Element counts and per-field lengths are already bounded by the frozen
#: contracts; this caps the combined payload so a pathological graph is rejected
#: rather than persisted or fed to a model.
MAX_GRAPH_PAYLOAD_BYTES = 2 * 1024 * 1024

#: Error codes the Phase 3 gate owns. They describe incompleteness, not a
#: malformed payload, so they do not block a draft save.
GATE_ONLY_CODES = frozenset({"graph.no_connected_component"})


class InvalidGraphError(ValueError):
    """A draft graph payload is structurally malformed and cannot be stored."""

    def __init__(self, issues: list[GraphValidationError]) -> None:
        self.issues = issues
        super().__init__("; ".join(issue.message for issue in issues))


class GraphTooLargeError(ValueError):
    """A draft graph payload exceeds the combined save limit."""

    def __init__(self, size: int, limit: int) -> None:
        self.size = size
        self.limit = limit
        super().__init__(f"graph payload is {size} bytes; the limit is {limit} bytes")


def graph_payload_size(document: GraphDocument, layout: GraphLayout) -> int:
    """Return the canonical UTF-8 byte size of a stored graph draft."""

    payload = {
        "document": document.model_dump(mode="json"),
        "layout": layout.model_dump(mode="json"),
    }
    text = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return len(text.encode("utf-8"))


def _layout_errors(
    document: GraphDocument, layout: GraphLayout
) -> list[GraphValidationError]:
    errors: list[GraphValidationError] = []

    if layout.schema_version != GRAPH_LAYOUT_SCHEMA_VERSION:
        errors.append(
            GraphValidationError(
                code="graph.layout_unsupported_schema_version",
                message=f"unsupported graph layout schema version {layout.schema_version}",
            )
        )

    node_ids = {node.id for node in document.nodes}
    for node_id in sorted(layout.positions):
        if node_id not in node_ids:
            errors.append(
                GraphValidationError(
                    code="graph.layout_unknown_node",
                    message=f"layout positions reference unknown node {node_id!r}",
                    artifact_id=node_id,
                )
            )

    return errors


def save_validation_errors(
    document: GraphDocument, layout: GraphLayout
) -> list[GraphValidationError]:
    """Return the deterministic errors that block storing a draft."""

    errors = [
        error
        for error in validate_graph_structure(document)
        if error.code not in GATE_ONLY_CODES
    ]
    errors.extend(_layout_errors(document, layout))
    return errors


def gate_errors(document: GraphDocument) -> list[GraphValidationError]:
    """Return every structural error the Phase 3 gate reports.

    Satisfying the gate requires no errors at all, including the connected-
    component minimum. Messages come from the frozen validator and are neutral
    facts about structure, never quality verdicts.
    """

    return validate_graph_structure(document)

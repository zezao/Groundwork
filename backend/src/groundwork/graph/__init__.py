"""Architecture graph module (spec §8.3).

Owns the canonical GraphDocument / GraphLayout contracts, normalization,
deterministic structural validation, and the shared GraphContextProjection.
React Flow objects never cross this boundary. The contract package freezes the
schemas before parallel frontend work starts.

Persistence-facing helpers live in :mod:`groundwork.graph.service`: combined
payload limits, the hard save-time checks, and the Phase 3 gate errors.
"""

from groundwork.contracts import (
    EdgeProtocol,
    GraphDocument,
    GraphEdge,
    GraphLayout,
    GraphNode,
    GraphValidationError,
    InteractionPattern,
    NodePosition,
    NodeRole,
    ProtocolKind,
    build_graph_context_projection,
    validate_graph_structure,
)

from .service import (
    GATE_ONLY_CODES,
    MAX_GRAPH_PAYLOAD_BYTES,
    GraphTooLargeError,
    InvalidGraphError,
    gate_errors,
    graph_payload_size,
    save_validation_errors,
)

__all__ = [
    "GATE_ONLY_CODES",
    "MAX_GRAPH_PAYLOAD_BYTES",
    "EdgeProtocol",
    "GraphDocument",
    "GraphEdge",
    "GraphLayout",
    "GraphNode",
    "GraphTooLargeError",
    "GraphValidationError",
    "InteractionPattern",
    "InvalidGraphError",
    "NodePosition",
    "NodeRole",
    "ProtocolKind",
    "build_graph_context_projection",
    "gate_errors",
    "graph_payload_size",
    "save_validation_errors",
    "validate_graph_structure",
]

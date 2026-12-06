"""Stable artifact references shared by findings, probes, and evidence.

A reference names an artifact type, its stable ID, and an optional field or
location inside it. Model-authored references are untrusted and are resolved by
the backend against the revision's projection (spec §10.10).
"""

from __future__ import annotations

from enum import StrEnum

from .base import ContractModel, Identifier, ShortText


class ArtifactType(StrEnum):
    REQUIREMENT = "requirement"
    NFR = "nfr"
    ASSUMPTION = "assumption"
    ESTIMATE = "estimate"
    ENTITY = "entity"
    API_OPERATION = "api_operation"
    DATA_FLOW_STEP = "data_flow_step"
    GRAPH_NODE = "graph_node"
    GRAPH_EDGE = "graph_edge"
    CLARIFICATION = "clarification"
    DEEP_DIVE_PROBE = "deep_dive_probe"
    DEEP_DIVE_TURN = "deep_dive_turn"


class ArtifactRef(ContractModel):
    artifact_type: ArtifactType
    artifact_id: Identifier
    #: Field or location within the artifact, for example ``text``, ``label``,
    #: ``technology``, or ``annotations[0]``. ``None`` means the artifact's
    #: default text field, which is only valid for short fields or whole items.
    field: ShortText | None = None

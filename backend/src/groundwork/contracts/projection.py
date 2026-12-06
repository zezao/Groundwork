"""Shared graph and design context projections (spec §8.3, §8.5).

``GraphContextProjection`` carries only the semantic graph. ``DesignContext-
Projection`` carries the whole candidate-authored design through one typed,
deterministic shape. Both exclude layout, icon keys, viewport/selection state,
rubric content, evaluator notes, reference-solution content, and interviewer
``rationale`` fields.

Ordering is normalized by ID so the same content in a different insertion order
serializes byte-identically. Candidate text order inside a list-valued field is
preserved exactly.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import Field

from .artifacts import (
    ApiOperation,
    Assumption,
    DataFlow,
    Entity,
    Estimate,
    FunctionalRequirement,
    NonFunctionalRequirement,
)
from .base import (
    MAX_LIST_ITEMS,
    Annotation,
    ContractModel,
    Identifier,
    ShortText,
    Text,
)
from .graph import (
    EdgeProtocol,
    GraphDocument,
    GraphEdge,
    GraphNode,
    InteractionPattern,
    NodeRole,
)
from .references import ArtifactRef
from .version import (
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
)


class GraphContextNode(ContractModel):
    """Semantic node content. ``icon_key`` is deliberately absent."""

    id: Identifier
    role: NodeRole
    custom_role_name: ShortText | None = None
    label: ShortText
    technology: ShortText | None = None
    subtitle: ShortText | None = None
    annotations: list[Annotation] = Field(default_factory=list, max_length=50)

    @classmethod
    def from_node(cls, node: GraphNode) -> GraphContextNode:
        return cls(
            id=node.id,
            role=node.role,
            custom_role_name=node.custom_role_name,
            label=node.label,
            technology=node.technology,
            subtitle=node.subtitle,
            annotations=list(node.annotations),
        )


class GraphContextEdge(ContractModel):
    id: Identifier
    source_node_id: Identifier
    target_node_id: Identifier
    label: ShortText | None = None
    protocol: EdgeProtocol | None = None
    interaction_pattern: InteractionPattern = InteractionPattern.UNSPECIFIED
    custom_interaction_name: ShortText | None = None
    purpose: ShortText | None = None
    annotations: list[Annotation] = Field(default_factory=list, max_length=50)

    @classmethod
    def from_edge(cls, edge: GraphEdge) -> GraphContextEdge:
        return cls(
            id=edge.id,
            source_node_id=edge.source_node_id,
            target_node_id=edge.target_node_id,
            label=edge.label,
            protocol=edge.protocol,
            interaction_pattern=edge.interaction_pattern,
            custom_interaction_name=edge.custom_interaction_name,
            purpose=edge.purpose,
            annotations=list(edge.annotations),
        )


class GraphContextProjection(ContractModel):
    schema_version: int = GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION
    nodes: list[GraphContextNode] = Field(default_factory=list, max_length=500)
    edges: list[GraphContextEdge] = Field(default_factory=list, max_length=2_000)


def build_graph_context_projection(document: GraphDocument) -> GraphContextProjection:
    """Derive the one shared graph projection from a ``GraphDocument``."""

    return GraphContextProjection(
        schema_version=GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
        nodes=[GraphContextNode.from_node(n) for n in sorted(document.nodes, key=lambda n: n.id)],
        edges=[GraphContextEdge.from_edge(e) for e in sorted(document.edges, key=lambda e: e.id)],
    )


class TurnRole(StrEnum):
    CANDIDATE = "candidate"
    INTERVIEWER = "interviewer"


class DesignContextTurn(ContractModel):
    """A Deep Dive turn as the interviewer and judge see it.

    Timestamps, provider metadata, and internal prompt-version fields are not
    part of the projection: they are not candidate content and would break
    determinism. The role is preserved so the judge can tell evidence from
    context (spec §10.6).
    """

    turn_id: Identifier
    probe_id: Identifier
    sequence: int = Field(ge=1)
    role: TurnRole
    content: Text
    artifact_refs: list[ArtifactRef] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)


class ClarificationExchange(ContractModel):
    """A candidate question and its interviewer answer.

    Answers are marked ``interviewer`` because they are not candidate evidence.
    Supporting fact IDs are retained for grounding audits.
    """

    id: Identifier
    question: Text
    question_author: Literal["candidate"] = "candidate"
    answer: Text
    answer_author: Literal["interviewer"] = "interviewer"
    supporting_fact_ids: list[Identifier] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)


class DesignContextProjection(ContractModel):
    """The whole design, through one deterministic, versioned representation."""

    schema_version: int = DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION
    graph: GraphContextProjection
    functional_requirements: list[FunctionalRequirement] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
    non_functional_requirements: list[NonFunctionalRequirement] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
    assumptions: list[Assumption] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    estimates: list[Estimate] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    entities: list[Entity] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    api_operations: list[ApiOperation] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    data_flow: DataFlow | None = None
    clarifications: list[ClarificationExchange] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
    deep_dive_turns: list[DesignContextTurn] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )

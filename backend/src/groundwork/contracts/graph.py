"""Canonical graph contract and deterministic structural validation (spec §8.3).

React Flow is a UI adapter over these models, never the source of truth. Node
role, label, technology, and annotations stay independent, as do edge label,
protocol, interaction pattern, purpose, and annotations. There is no overloaded
``type``/``connection_type`` field.

Edge direction convention: an edge points from the initiator (caller) to the
callee, or from the publisher to the broker/queue and from the broker/queue to
each consumer. The schemas record endpoints; they do not reverse them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pydantic import Field, model_validator

from .base import (
    MAX_ANNOTATIONS,
    MAX_EDGES,
    MAX_NODES,
    Annotation,
    ContractModel,
    Identifier,
    ShortText,
)
from .version import (
    GRAPH_LAYOUT_SCHEMA_VERSION,
    GRAPH_SCHEMA_VERSION,
    SUPPORTED_GRAPH_SCHEMA_VERSIONS,
)


class NodeRole(StrEnum):
    CLIENT = "client"
    SERVICE = "service"
    API_GATEWAY = "api_gateway"
    LOAD_BALANCER = "load_balancer"
    DATABASE = "database"
    CACHE = "cache"
    EVENT_BROKER = "event_broker"
    MESSAGE_QUEUE = "message_queue"
    OBJECT_STORAGE = "object_storage"
    WORKER = "worker"
    CDN = "cdn"
    SEARCH_INDEX = "search_index"
    RATE_LIMITER = "rate_limiter"
    EXTERNAL_SYSTEM = "external_system"
    CUSTOM = "custom"


class ProtocolKind(StrEnum):
    HTTP_REST = "http_rest"
    GRAPHQL = "graphql"
    GRPC = "grpc"
    WEBSOCKET = "websocket"
    SSE = "sse"
    SQL = "sql"
    REDIS = "redis"
    KAFKA = "kafka"
    AMQP = "amqp"
    CUSTOM = "custom"


class InteractionPattern(StrEnum):
    SYNCHRONOUS = "synchronous"
    ASYNCHRONOUS = "asynchronous"
    STREAMING = "streaming"
    CUSTOM = "custom"
    UNSPECIFIED = "unspecified"


class EdgeProtocol(ContractModel):
    """Structured protocol/transport descriptor.

    A protocol describes communication technology; it does not imply synchron-
    ous/asynchronous behavior. The interaction pattern is stored separately.
    """

    kind: ProtocolKind
    custom_name: ShortText | None = None

    @model_validator(mode="after")
    def _custom_name(self) -> EdgeProtocol:
        if self.kind is ProtocolKind.CUSTOM:
            if not self.custom_name:
                raise ValueError("custom_name is required when protocol kind is custom")
        elif self.custom_name is not None:
            raise ValueError("custom_name must be null for a known protocol kind")
        return self


class GraphNode(ContractModel):
    id: Identifier
    role: NodeRole
    custom_role_name: ShortText | None = None
    label: ShortText
    technology: ShortText | None = None
    subtitle: ShortText | None = None
    icon_key: ShortText | None = None
    annotations: list[Annotation] = Field(default_factory=list, max_length=MAX_ANNOTATIONS)

    @model_validator(mode="after")
    def _custom_role(self) -> GraphNode:
        if self.role is NodeRole.CUSTOM:
            if not self.custom_role_name:
                raise ValueError("custom_role_name is required when role is custom")
        elif self.custom_role_name is not None:
            raise ValueError("custom_role_name must be null for a known role")
        return self


class GraphEdge(ContractModel):
    id: Identifier
    source_node_id: Identifier
    target_node_id: Identifier
    label: ShortText | None = None
    protocol: EdgeProtocol | None = None
    interaction_pattern: InteractionPattern = InteractionPattern.UNSPECIFIED
    custom_interaction_name: ShortText | None = None
    purpose: ShortText | None = None
    annotations: list[Annotation] = Field(default_factory=list, max_length=MAX_ANNOTATIONS)

    @model_validator(mode="after")
    def _custom_interaction(self) -> GraphEdge:
        if self.interaction_pattern is InteractionPattern.CUSTOM:
            if not self.custom_interaction_name:
                raise ValueError(
                    "custom_interaction_name is required when interaction_pattern is custom"
                )
        elif self.custom_interaction_name is not None:
            raise ValueError(
                "custom_interaction_name must be null for a known interaction pattern"
            )
        return self


class GraphDocument(ContractModel):
    schema_version: int = GRAPH_SCHEMA_VERSION
    nodes: list[GraphNode] = Field(default_factory=list, max_length=MAX_NODES)
    edges: list[GraphEdge] = Field(default_factory=list, max_length=MAX_EDGES)


class NodePosition(ContractModel):
    x: float
    y: float


class GraphLayout(ContractModel):
    """Node positions, keyed by stable node ID. Presentation only."""

    schema_version: int = GRAPH_LAYOUT_SCHEMA_VERSION
    positions: dict[Identifier, NodePosition] = Field(default_factory=dict)


@dataclass(frozen=True)
class GraphValidationError:
    code: str
    message: str
    artifact_id: str | None = None


#: V1 policy for self-connections. They are rejected rather than permitted,
#: because every V1 role is a component whose self-loop carries no information
#: the label cannot carry, and silently accepting them complicates traversal.
SELF_CONNECTIONS_PERMITTED = False


def validate_graph_structure(document: GraphDocument) -> list[GraphValidationError]:
    """Return deterministic structural errors for ``document``.

    This validates structure, not architecture quality. It never rejects an
    unexpected topology, technology, or role outside the curated palette.
    """

    errors: list[GraphValidationError] = []

    if document.schema_version not in SUPPORTED_GRAPH_SCHEMA_VERSIONS:
        errors.append(
            GraphValidationError(
                code="graph.unsupported_schema_version",
                message=f"unsupported graph schema version {document.schema_version}",
            )
        )

    node_ids: set[str] = set()
    for node in document.nodes:
        if node.id in node_ids:
            errors.append(
                GraphValidationError(
                    code="graph.duplicate_node_id",
                    message=f"duplicate node id {node.id!r}",
                    artifact_id=node.id,
                )
            )
        node_ids.add(node.id)
        if not node.label.strip():
            errors.append(
                GraphValidationError(
                    code="graph.empty_node_label",
                    message=f"node {node.id!r} has an empty label",
                    artifact_id=node.id,
                )
            )

    edge_ids: set[str] = set()
    for edge in document.edges:
        if edge.id in edge_ids:
            errors.append(
                GraphValidationError(
                    code="graph.duplicate_edge_id",
                    message=f"duplicate edge id {edge.id!r}",
                    artifact_id=edge.id,
                )
            )
        edge_ids.add(edge.id)
        if edge.source_node_id not in node_ids:
            errors.append(
                GraphValidationError(
                    code="graph.missing_source_node",
                    message=f"edge {edge.id!r} references unknown source {edge.source_node_id!r}",
                    artifact_id=edge.id,
                )
            )
        if edge.target_node_id not in node_ids:
            errors.append(
                GraphValidationError(
                    code="graph.missing_target_node",
                    message=f"edge {edge.id!r} references unknown target {edge.target_node_id!r}",
                    artifact_id=edge.id,
                )
            )
        if (
            not SELF_CONNECTIONS_PERMITTED
            and edge.source_node_id == edge.target_node_id
        ):
            errors.append(
                GraphValidationError(
                    code="graph.self_connection",
                    message=f"edge {edge.id!r} connects node {edge.source_node_id!r} to itself",
                    artifact_id=edge.id,
                )
            )

    if not _has_connected_component_of_two(document):
        errors.append(
            GraphValidationError(
                code="graph.no_connected_component",
                message="graph has no connected component containing two or more nodes",
            )
        )

    return errors


def _has_connected_component_of_two(document: GraphDocument) -> bool:
    adjacency: dict[str, set[str]] = {node.id: set() for node in document.nodes}
    for edge in document.edges:
        if edge.source_node_id in adjacency and edge.target_node_id in adjacency:
            adjacency[edge.source_node_id].add(edge.target_node_id)
            adjacency[edge.target_node_id].add(edge.source_node_id)

    seen: set[str] = set()
    for node_id in adjacency:
        if node_id in seen:
            continue
        stack = [node_id]
        component: set[str] = set()
        while stack:
            current = stack.pop()
            if current in component:
                continue
            component.add(current)
            stack.extend(adjacency[current] - component)
        seen |= component
        if len(component) >= 2:
            return True
    return False

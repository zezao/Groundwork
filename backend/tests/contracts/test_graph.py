"""Deterministic structural validation and non-canonical topology acceptance."""

from __future__ import annotations

from groundwork.contracts import (
    GraphDocument,
    GraphEdge,
    GraphNode,
    NodeRole,
    validate_graph_structure,
)


def _node(node_id: str, role: NodeRole = NodeRole.SERVICE) -> GraphNode:
    return GraphNode(id=node_id, role=role, label=node_id.replace("_", " ").title())


def _edge(source: str, target: str, edge_id: str = "e1") -> GraphEdge:
    return GraphEdge(id=edge_id, source_node_id=source, target_node_id=target)


def _codes(document: GraphDocument) -> set[str]:
    return {error.code for error in validate_graph_structure(document)}


def test_non_canonical_topology_is_valid():
    document = GraphDocument(
        nodes=[
            _node("client", NodeRole.CLIENT),
            _node("service"),
            _node("worker"),
            _node("store", NodeRole.DATABASE),
        ],
        edges=[
            _edge("client", "service", "e1"),
            _edge("worker", "store", "e2"),
        ],
    )
    assert validate_graph_structure(document) == []


def test_duplicate_node_id_is_rejected():
    document = GraphDocument(nodes=[_node("a"), _node("a")], edges=[])
    assert "graph.duplicate_node_id" in _codes(document)


def test_duplicate_edge_id_is_rejected():
    document = GraphDocument(
        nodes=[_node("a"), _node("b")],
        edges=[_edge("a", "b", "e1"), _edge("b", "a", "e1")],
    )
    assert "graph.duplicate_edge_id" in _codes(document)


def test_edge_must_reference_existing_nodes():
    document = GraphDocument(nodes=[_node("a")], edges=[_edge("a", "missing")])
    codes = _codes(document)
    assert "graph.missing_target_node" in codes
    assert "graph.no_connected_component" in codes


def test_self_connection_is_rejected():
    document = GraphDocument(nodes=[_node("a")], edges=[_edge("a", "a")])
    assert "graph.self_connection" in _codes(document)


def test_single_node_graph_fails_the_phase_three_minimum():
    document = GraphDocument(nodes=[_node("a")], edges=[])
    assert "graph.no_connected_component" in _codes(document)


def test_unsupported_schema_version_is_rejected():
    document = GraphDocument(
        schema_version=99, nodes=[_node("a"), _node("b")], edges=[_edge("a", "b")]
    )
    assert "graph.unsupported_schema_version" in _codes(document)


def test_custom_role_with_name_is_valid():
    document = GraphDocument(
        nodes=[
            _node("client", NodeRole.CLIENT),
            GraphNode(
                id="custom",
                role=NodeRole.CUSTOM,
                custom_role_name="Stream Processor",
                label="Stream Processor",
            ),
        ],
        edges=[_edge("client", "custom")],
    )
    assert validate_graph_structure(document) == []


def test_edge_direction_is_not_inverted_by_validation():
    document = GraphDocument(
        nodes=[_node("producer"), _node("queue", NodeRole.MESSAGE_QUEUE)],
        edges=[_edge("producer", "queue")],
    )
    assert validate_graph_structure(document) == []
    assert document.edges[0].source_node_id == "producer"
    assert document.edges[0].target_node_id == "queue"

"""Graph persistence, the Phase 3 gate, and layout/semantic separation.

These tests exercise the canonical ``GraphDocument`` / ``GraphLayout`` API
boundary (spec §4 Phase 3, §5.1-5.2, §8.3, §9). They deliberately send plain
JSON, never React Flow objects, and assert the deterministic, neutral gate.
"""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from groundwork.contracts import (
    GraphDocument,
    GraphLayout,
    GraphNode,
    NodePosition,
    NodeRole,
    validate_graph_structure,
)
from groundwork.graph import (
    GATE_ONLY_CODES,
    gate_errors,
    graph_payload_size,
    save_validation_errors,
)


def _document() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "nodes": [
            {
                "id": "client",
                "role": "client",
                "label": "Browser",
                "annotations": [],
            },
            {
                "id": "api",
                "role": "service",
                "label": "Redirect API",
                "technology": "FastAPI",
                "annotations": [],
            },
        ],
        "edges": [
            {
                "id": "client_to_api",
                "source_node_id": "client",
                "target_node_id": "api",
                "interaction_pattern": "synchronous",
            }
        ],
    }


def _layout() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "positions": {
            "client": {"x": 10.0, "y": 20.0},
            "api": {"x": 200.0, "y": 20.0},
        },
    }


def _moved_layout() -> dict[str, Any]:
    layout = _layout()
    layout["positions"] = {
        "client": {"x": 410.0, "y": 220.0},
        "api": {"x": 600.0, "y": 220.0},
    }
    return layout


async def _create(client: AsyncClient) -> dict[str, Any]:
    response = await client.post(
        "/api/sessions", json={"problem_id": "url-shortener"}
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _save_graph(
    client: AsyncClient,
    session_id: str,
    document: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
    *,
    key: str | None = None,
    expected_revision: int | None = None,
) -> Any:
    body: dict[str, Any] = {
        "document": document if document is not None else _document(),
        "layout": layout if layout is not None else _layout(),
    }
    if expected_revision is not None:
        body["expected_revision"] = expected_revision
    headers = {"Idempotency-Key": key} if key else {}
    return await client.put(
        f"/api/sessions/{session_id}/graph", json=body, headers=headers
    )


async def test_graph_round_trips_canonically(api_client: AsyncClient) -> None:
    created = await _create(api_client)

    saved = await _save_graph(api_client, created["id"])
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["graph_document"] == GraphDocument.model_validate(_document()).model_dump(
        mode="json"
    )
    assert body["graph_layout"] == _layout()
    assert body["gates"]["phase_3"]["passed"] is True
    assert len(body["content_hash"]) == 64
    assert len(body["semantic_content_hash"]) == 64

    fetched = await api_client.get(f"/api/sessions/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["graph_document"] == body["graph_document"]
    assert fetched.json()["graph_layout"] == _layout()
    assert fetched.json()["semantic_content_hash"] == body["semantic_content_hash"]


async def test_phase_three_gate_passes_and_fails_deterministically(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)

    empty = await api_client.get(f"/api/sessions/{created['id']}/gates")
    assert empty.status_code == 200
    empty_gate = empty.json()["phase_3"]
    assert empty_gate["passed"] is False
    assert [issue["code"] for issue in empty_gate["issues"]] == [
        "graph.no_connected_component"
    ]
    # Neutral completeness message: no verdict vocabulary.
    message = empty_gate["issues"][0]["message"].lower()
    for verdict in ("pass", "fail", "partial", "invalid", "wrong", "bad"):
        assert verdict not in message

    one_node = {"schema_version": 1, "nodes": [_document()["nodes"][0]], "edges": []}
    incomplete = await _save_graph(
        api_client,
        created["id"],
        document=one_node,
        layout={"schema_version": 1, "positions": {}},
    )
    assert incomplete.status_code == 200, incomplete.text
    assert incomplete.json()["gates"]["phase_3"]["passed"] is False

    disconnected = await _save_graph(
        api_client,
        created["id"],
        document={
            "schema_version": 1,
            "nodes": _document()["nodes"],
            "edges": [],
        },
    )
    assert disconnected.status_code == 200
    assert disconnected.json()["gates"]["phase_3"]["passed"] is False

    connected = await _save_graph(api_client, created["id"])
    assert connected.status_code == 200
    assert connected.json()["gates"]["phase_3"]["passed"] is True

    first = await api_client.get(f"/api/sessions/{created['id']}/gates")
    second = await api_client.get(f"/api/sessions/{created['id']}/gates")
    assert first.json()["phase_3"] == second.json()["phase_3"]


async def test_layout_only_save_preserves_semantic_hash(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)

    saved = await _save_graph(api_client, created["id"])
    assert saved.status_code == 200
    before = saved.json()

    moved = await _save_graph(
        api_client, created["id"], layout=_moved_layout()
    )
    assert moved.status_code == 200
    after = moved.json()

    assert after["semantic_content_hash"] == before["semantic_content_hash"]
    assert after["content_hash"] != before["content_hash"]
    assert after["graph_layout"] == _moved_layout()

    # A stored evaluation hash still matches the current draft: repositioning
    # alone does not stale a submitted revision's evaluation.
    stored_evaluation_hash = before["semantic_content_hash"]
    current = (await api_client.get(f"/api/sessions/{created['id']}")).json()
    assert current["semantic_content_hash"] == stored_evaluation_hash


async def test_semantic_graph_change_alters_both_hashes(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)
    saved = await _save_graph(api_client, created["id"])
    assert saved.status_code == 200
    before = saved.json()

    document = _document()
    document["nodes"][0]["annotations"] = ["Only the browser initiates redirects."]
    changed = await _save_graph(api_client, created["id"], document=document)
    assert changed.status_code == 200
    after = changed.json()

    assert after["content_hash"] != before["content_hash"]
    assert after["semantic_content_hash"] != before["semantic_content_hash"]


async def test_custom_role_without_a_name_is_rejected(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)
    document = _document()
    document["nodes"][0]["role"] = "custom"
    document["nodes"][0]["custom_role_name"] = None

    response = await _save_graph(api_client, created["id"], document=document)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "document",
    [
        pytest.param(
            {
                "schema_version": 1,
                "nodes": [
                    {"id": "same", "role": "service", "label": "One"},
                    {"id": "same", "role": "cache", "label": "Two"},
                ],
                "edges": [],
            },
            id="duplicate-node-id",
        ),
        pytest.param(
            {
                "schema_version": 1,
                "nodes": [{"id": "a", "role": "service", "label": "A"}],
                "edges": [
                    {
                        "id": "dangling",
                        "source_node_id": "a",
                        "target_node_id": "missing",
                    }
                ],
            },
            id="dangling-edge",
        ),
        pytest.param(
            {
                "schema_version": 1,
                "nodes": [{"id": "a", "role": "service", "label": "A"}],
                "edges": [
                    {
                        "id": "loop",
                        "source_node_id": "a",
                        "target_node_id": "a",
                    }
                ],
            },
            id="self-loop",
        ),
        pytest.param(
            {
                "schema_version": 99,
                "nodes": _document()["nodes"],
                "edges": _document()["edges"],
            },
            id="unsupported-schema",
        ),
        pytest.param(
            {
                "schema_version": 1,
                "nodes": [{"id": "blank", "role": "service", "label": "   "}],
                "edges": [],
            },
            id="blank-label",
        ),
    ],
)
async def test_malformed_graphs_are_rejected(
    api_client: AsyncClient, document: dict[str, Any]
) -> None:
    created = await _create(api_client)

    response = await _save_graph(api_client, created["id"], document=document)
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "session.invalid_graph"
    assert detail["issues"], detail


async def test_self_loop_is_rejected_with_a_clear_issue(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)
    document = {
        "schema_version": 1,
        "nodes": _document()["nodes"],
        "edges": [
            {
                "id": "loop",
                "source_node_id": "api",
                "target_node_id": "api",
            }
        ],
    }

    response = await _save_graph(api_client, created["id"], document=document)
    assert response.status_code == 422
    codes = {issue["code"] for issue in response.json()["detail"]["issues"]}
    assert "graph.self_connection" in codes


async def test_layout_positions_for_removed_nodes_are_rejected(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)
    layout = _layout()
    layout["positions"]["ghost"] = {"x": 0.0, "y": 0.0}

    response = await _save_graph(api_client, created["id"], layout=layout)
    assert response.status_code == 422
    codes = {issue["code"] for issue in response.json()["detail"]["issues"]}
    assert "graph.layout_unknown_node" in codes


async def test_graph_save_is_idempotent_and_detects_lost_updates(
    api_client: AsyncClient,
) -> None:
    created = await _create(api_client)

    first = await _save_graph(api_client, created["id"], key="graph-1")
    assert first.status_code == 200
    replay = await _save_graph(api_client, created["id"], key="graph-1")
    assert replay.status_code == 200
    assert replay.json() == first.json()

    fetched = await api_client.get(f"/api/sessions/{created['id']}")
    assert fetched.json()["revision"] == first.json()["revision"]

    stale = await _save_graph(
        api_client,
        created["id"],
        layout=_moved_layout(),
        expected_revision=first.json()["revision"] - 1,
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "session.revision_conflict"

    conflict = await _save_graph(
        api_client,
        created["id"],
        document={
            "schema_version": 1,
            "nodes": _document()["nodes"],
            "edges": [],
        },
        key="graph-1",
    )
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "session.idempotency_conflict"


async def test_graph_payload_limit_is_enforced(
    api_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from groundwork.sessions import service

    monkeypatch.setattr(service, "MAX_GRAPH_PAYLOAD_BYTES", 100)
    created = await _create(api_client)

    response = await _save_graph(api_client, created["id"])
    assert response.status_code == 413, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "session.graph_too_large"
    assert detail["limit_bytes"] == 100


def test_gate_only_codes_are_completeness_not_malformed_payloads() -> None:
    incomplete = GraphDocument(
        nodes=[GraphNode(id="only", role=NodeRole.SERVICE, label="Only")]
    )
    codes = {error.code for error in validate_graph_structure(incomplete)}
    assert codes == GATE_ONLY_CODES

    assert {error.code for error in gate_errors(incomplete)} == GATE_ONLY_CODES
    assert save_validation_errors(incomplete, GraphLayout()) == []


def test_layout_never_changes_the_structural_gate() -> None:
    document = GraphDocument.model_validate(_document())
    empty_layout = GraphLayout()
    placed = GraphLayout(
        positions={
            "client": NodePosition(x=1.0, y=2.0),
            "api": NodePosition(x=3.0, y=4.0),
        }
    )
    assert gate_errors(document) == []
    assert save_validation_errors(document, empty_layout) == []
    assert save_validation_errors(document, placed) == []
    assert graph_payload_size(document, placed) > graph_payload_size(
        document, empty_layout
    )

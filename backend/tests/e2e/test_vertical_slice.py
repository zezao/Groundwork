"""One complete URL Shortener vertical-slice flow over a mocked gateway (spec §15).

This exercises all request cases in §15 "End-to-end" against the real app and
persistence; only the provider transport is canned. The mocked evaluation runs
after confirmation, and a later semantic edit marks it stale without mutating the
immutable revision.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from clarification_support import payload as clarification_payload
from deep_dive_support import (
    CANDIDATE_RESPONSE,
    FakeTransport,
    close_payload,
    follow_up_payload,
    make_registry,
    make_target,
    no_sleep,
    probe_payload,
)
from evaluation_support import artifacts_payload, graph_payload, submit
from httpx import ASGITransport, AsyncClient
from judge_support import judge_payload, make_preview
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.llm_gateway import LLMGateway
from groundwork.main import create_app
from groundwork.models import DeepDiveProbeRecord

HOT_KEY_CONCERN = "hot_link_read_concentration"
SECOND_CONCERN = "analytics_off_critical_path"


def _gateway(transport: FakeTransport) -> LLMGateway:
    return LLMGateway(
        transport,
        make_registry(),
        max_transport_attempts=1,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )


def _resolver():
    async def resolve():
        return make_target()

    return resolve


@pytest.fixture
async def e2e_client(
    migrated_settings: AppSettings,
) -> AsyncIterator[tuple[AsyncClient, FakeTransport]]:
    transport = FakeTransport()
    app = create_app(
        migrated_settings,
        llm_gateway=_gateway(transport),
        clarification_target_resolver=_resolver(),
        deep_dive_target_resolver=_resolver(),
        evaluation_target_resolver=_resolver(),
        evaluator_preview=make_preview(),
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        try:
            yield client, transport
        finally:
            engine = getattr(app.state, "engine", None)
            if engine is not None:
                await engine.dispose()


@pytest.fixture
async def db_factory(
    migrated_settings: AppSettings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(migrated_settings)
    try:
        yield create_sessionmaker(engine)
    finally:
        await engine.dispose()


async def _probe_snapshot(
    db_factory: async_sessionmaker[AsyncSession], probe_id: str
) -> dict[str, Any]:
    async with db_factory() as db:
        record = await db.scalar(
            select(DeepDiveProbeRecord).where(
                DeepDiveProbeRecord.probe_id == probe_id
            )
        )
    assert record is not None
    return json.loads(record.context_snapshot_json)


def _snapshot_nodes(snapshot: dict[str, Any]) -> set[str]:
    return {
        node["id"] for node in snapshot["design_context"]["graph"]["nodes"]
    }


async def test_complete_url_shortener_vertical_slice(
    e2e_client: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = e2e_client

    # 1. Create a session from the catalog.
    response = await client.post(
        "/api/sessions", json={"problem_id": "url-shortener"}
    )
    assert response.status_code == 201, response.text
    session_id = response.json()["id"]

    # 2. Ask a grounded clarifying question.
    transport.responses.append(
        clarification_payload("Short codes are fixed length.", ["F_CODE_FORMAT"])
    )
    response = await client.post(
        f"/api/sessions/{session_id}/clarifications",
        json={"question": "How long are the short codes?"},
    )
    assert response.status_code in (200, 201), response.text

    # 3-4. Complete Phase 1/2 artifacts, including an entity and an API operation.
    saved = await client.put(
        f"/api/sessions/{session_id}/artifacts",
        json={"artifacts": artifacts_payload()},
    )
    assert saved.status_code == 200, saved.text

    # 5. Build a valid architecture graph.
    saved = await client.put(
        f"/api/sessions/{session_id}/graph", json=graph_payload()
    )
    assert saved.status_code == 200, saved.text

    # 6. Start Deep Dives and generate a probe over the mocked gateway.
    transport.responses.append(probe_payload())
    response = await client.post(f"/api/sessions/{session_id}/deep-dive/probes")
    assert response.status_code == 201, response.text
    state = response.json()
    probe_id = state["active_probe_id"]
    assert probe_id is not None
    probe = next(item for item in state["probes"] if item["probe_id"] == probe_id)
    assert probe["concern_id"] == HOT_KEY_CONCERN

    # 7. The probe references only real artifacts in the supplied design.
    reference_ids = {ref["artifact_id"] for ref in probe["references"]}
    assert reference_ids == {"redirect_cache", "link_store"}

    snapshot_one = await _probe_snapshot(db_factory, probe_id)
    nodes_one = _snapshot_nodes(snapshot_one)
    assert {"redirect_cache", "link_store"} <= nodes_one

    # 8. Submit a candidate answer; it is persisted before the follow-up operation.
    transport.responses.append(follow_up_payload())
    response = await client.post(
        f"/api/sessions/{session_id}/deep-dive/turns",
        json={"probe_id": probe_id, "content": CANDIDATE_RESPONSE},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert [turn["role"] for turn in body["turns"]] == [
        "interviewer",
        "candidate",
        "interviewer",
    ]
    assert body["turns"][1]["content"] == CANDIDATE_RESPONSE
    assert body["turns"][2]["operation"] == "follow_up"

    # 9. Close the probe, then select another concern for the next probe.
    transport.responses.append(close_payload())
    response = await client.post(
        f"/api/sessions/{session_id}/deep-dive/turns",
        json={"probe_id": probe_id, "content": "That covers the hot-key path."},
    )
    assert response.status_code == 201, response.text
    closed = next(
        item for item in response.json()["probes"] if item["probe_id"] == probe_id
    )
    assert closed["status"] == "completed"

    # 10. Change the architecture. The next probe's snapshot sees the new graph;
    #     the original probe's snapshot stays unchanged.
    changed_graph = graph_payload()
    changed_graph["document"]["nodes"].append(
        {
            "id": "analytics_store",
            "role": "database",
            "label": "Analytics Store",
            "annotations": [],
        }
    )
    changed_graph["document"]["edges"].append(
        {
            "id": "service_to_analytics",
            "source_node_id": "redirect_service",
            "target_node_id": "analytics_store",
            "interaction_pattern": "asynchronous",
        }
    )
    saved = await client.put(
        f"/api/sessions/{session_id}/graph", json=changed_graph
    )
    assert saved.status_code == 200, saved.text

    transport.responses.append(
        probe_payload(
            concern_id=SECOND_CONCERN,
            question=(
                "What happens to click processing when the traffic pattern "
                "changes sharply?"
            ),
            stress_scenario_id=None,
            references=[
                {"artifact_type": "graph_node", "artifact_id": "analytics_store"}
            ],
        )
    )
    response = await client.post(f"/api/sessions/{session_id}/deep-dive/probes")
    assert response.status_code == 201, response.text
    second_state = response.json()
    second_probe_id = second_state["active_probe_id"]
    assert second_probe_id is not None
    assert second_probe_id != probe_id

    snapshot_two = await _probe_snapshot(db_factory, second_probe_id)
    assert "analytics_store" in _snapshot_nodes(snapshot_two)
    assert "analytics_store" not in nodes_one
    assert await _probe_snapshot(db_factory, probe_id) == snapshot_one

    # 11. Finish Deep Dives.
    response = await client.post(f"/api/sessions/{session_id}/deep-dive/finish")
    assert response.status_code in (200, 201), response.text

    # 12. Review and explicitly confirm submission.
    review = await client.get(f"/api/sessions/{session_id}/submission")
    assert review.status_code == 200, review.text
    transport.responses.append(judge_payload())
    response = await submit(client, session_id, confirmed=True)
    assert response.status_code == 201, response.text
    scorecard = response.json()

    # 13. An immutable revision carrying the full Deep Dive history.
    assert scorecard["revision_number"] == 1
    assert len(scorecard["revision_id"]) > 0
    detail = (
        await client.get(
            f"/api/sessions/{session_id}/revisions/{scorecard['revision_id']}"
        )
    ).json()
    assert len(detail["content_hash"]) == 64
    assert len(detail["semantic_content_hash"]) == 64
    snapshot = detail["snapshot"]
    assert len(snapshot["deep_dive_probes"]) == 2
    assert any(turn["role"] == "candidate" for turn in snapshot["deep_dive_turns"])
    assert len(snapshot["graph_document"]["nodes"]) == 5

    # 14-15. The real judge result is labelled and the scorecard is evidence-linked.
    assert scorecard["evaluation_status"] == "completed"
    assert scorecard["evaluator"]["kind"] == "model"
    assert scorecard["evaluator"]["provider"] == "test"
    assert scorecard["evaluator"]["model"] == "m"
    assert scorecard["evaluator"]["is_mock"] is False
    assert scorecard["evaluator"]["verified"] is False
    assert scorecard["reference_solution_unlocked"] is True
    assert scorecard["criteria"]
    assert any(criterion["evidence"] for criterion in scorecard["criteria"])

    # 16. A semantic edit marks the evaluation stale without mutating the revision.
    edited = artifacts_payload()
    edited["functional_requirements"][0]["text"] = (
        "Users can create a short link from a long URL with a custom alias."
    )
    saved = await client.put(
        f"/api/sessions/{session_id}/artifacts", json={"artifacts": edited}
    )
    assert saved.status_code == 200, saved.text

    stale = (await client.get(f"/api/sessions/{session_id}/scorecard")).json()
    assert stale["stale"] is True
    assert (
        stale["evaluated_semantic_content_hash"]
        == scorecard["evaluated_semantic_content_hash"]
    )
    unchanged = (
        await client.get(
            f"/api/sessions/{session_id}/revisions/{scorecard['revision_id']}"
        )
    ).json()
    assert unchanged["snapshot"]["artifacts"]["functional_requirements"][0][
        "text"
    ] == "Users can create a short link from a long URL."

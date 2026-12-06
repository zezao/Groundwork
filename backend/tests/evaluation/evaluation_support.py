"""Payload builders and helpers for submission/evaluation tests."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from typing import Any

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.contracts import (
    GraphDocument,
    ProbeContextSnapshot,
    ProbeStatus,
    ProbeVersionMetadata,
    build_design_context_projection,
    design_context_fingerprint,
)
from groundwork.contracts.version import (
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    EXCERPT_NORMALIZATION_VERSION,
    GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
)
from groundwork.models import DeepDiveProbeRecord


def artifacts_payload(
    *,
    unlinked_p0: bool = False,
    vague_nfr: bool = False,
) -> dict[str, Any]:
    return {
        "functional_requirements": [
            {
                "id": "fr_create",
                "priority": "P0",
                "text": "Users can create a short link from a long URL.",
            },
            {
                "id": "fr_redirect",
                "priority": "P0",
                "text": "Visitors are redirected to the original URL.",
            },
        ],
        "non_functional_requirements": [
            {
                "id": "nfr_latency",
                "text": (
                    "Redirects must be fast."
                    if vague_nfr
                    else "p99 redirect latency stays under 100 ms."
                ),
            }
        ],
        "assumptions": [
            {
                "id": "assumption_read_heavy",
                "text": "Reads greatly outnumber writes.",
            }
        ],
        "estimates": [
            {
                "id": "estimate_qps",
                "text": "About 50 redirects per second at baseline.",
                "calculation": "50 redirects/s from one million daily redirects.",
            }
        ],
        "entities": [
            {
                "id": "link",
                "name": "Link",
                "fields": [{"name": "code", "type": "string"}],
            }
        ],
        "api_operations": [
            {
                "id": "api_post_links",
                "interface_type": "rest",
                "method": "POST",
                "path_or_name": "/links",
                "supports_requirement_ids": ["fr_create"],
            },
            {
                "id": "api_get_code",
                "interface_type": "rest",
                "method": "GET",
                "path_or_name": "/{code}",
                "supports_requirement_ids": (
                    [] if unlinked_p0 else ["fr_redirect"]
                ),
            },
        ],
    }


def graph_payload(*, orphan: bool = False) -> dict[str, Any]:
    nodes = [
        {
            "id": "client",
            "role": "client",
            "label": "Browser",
            "annotations": [],
        },
        {
            "id": "redirect_service",
            "role": "service",
            "label": "Redirect Service",
            "annotations": [],
        },
        {
            "id": "redirect_cache",
            "role": "cache",
            "label": "Redirect Cache",
            "technology": "Redis",
            "annotations": ["Cache-aside lookup for each code"],
        },
        {
            "id": "link_store",
            "role": "database",
            "label": "Link Store",
            "annotations": ["Unique code primary key"],
        },
    ]
    if orphan:
        nodes.append(
            {
                "id": "worker_1",
                "role": "worker",
                "label": "Analytics Worker",
                "annotations": [],
            }
        )
    document = {
        "schema_version": 1,
        "nodes": nodes,
        "edges": [
            {
                "id": "client_to_service",
                "source_node_id": "client",
                "target_node_id": "redirect_service",
                "interaction_pattern": "synchronous",
            },
            {
                "id": "service_to_cache",
                "source_node_id": "redirect_service",
                "target_node_id": "redirect_cache",
                "interaction_pattern": "synchronous",
            },
            {
                "id": "service_to_store",
                "source_node_id": "redirect_service",
                "target_node_id": "link_store",
                "interaction_pattern": "synchronous",
            },
        ],
    }
    return {
        "document": document,
        "layout": {
            "schema_version": 1,
            "positions": {
                "client": {"x": 0.0, "y": 0.0},
                "redirect_service": {"x": 220.0, "y": 0.0},
                "redirect_cache": {"x": 440.0, "y": -80.0},
                "link_store": {"x": 440.0, "y": 80.0},
            },
        },
    }


def moved_layout_payload() -> dict[str, Any]:
    payload = copy.deepcopy(graph_payload())
    payload["layout"]["positions"]["client"] = {"x": 40.0, "y": 120.0}
    return payload


async def create_session(client: AsyncClient) -> str:
    response = await client.post(
        "/api/sessions", json={"problem_id": "url-shortener"}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def seed_design(
    client: AsyncClient,
    session_id: str,
    *,
    unlinked_p0: bool = False,
    vague_nfr: bool = False,
    orphan: bool = False,
) -> None:
    saved = await client.put(
        f"/api/sessions/{session_id}/artifacts",
        json={
            "artifacts": artifacts_payload(
                unlinked_p0=unlinked_p0, vague_nfr=vague_nfr
            )
        },
    )
    assert saved.status_code == 200, saved.text
    saved = await client.put(
        f"/api/sessions/{session_id}/graph",
        json=graph_payload(orphan=orphan),
    )
    assert saved.status_code == 200, saved.text


async def submit(
    client: AsyncClient,
    session_id: str,
    *,
    confirmed: bool = True,
    key: str | None = None,
    expected_revision: int | None = None,
):
    headers = {"Idempotency-Key": key} if key else {}
    body: dict[str, Any] = {"confirmed": confirmed}
    if expected_revision is not None:
        body["expected_revision"] = expected_revision
    return await client.post(
        f"/api/sessions/{session_id}/revisions", json=body, headers=headers
    )


async def insert_unanswered_probe(
    db_factory: async_sessionmaker[AsyncSession], session_id: str
) -> str:
    projection = build_design_context_projection(
        graph=GraphDocument(nodes=[], edges=[])
    )
    snapshot = ProbeContextSnapshot(
        design_context_schema_version=projection.schema_version,
        design_context=projection,
        fingerprint=design_context_fingerprint(projection),
    )
    versions = ProbeVersionMetadata(
        problem_id="url-shortener",
        problem_version="1.0-draft",
        knowledge_profile_id="url-shortener-kp",
        knowledge_profile_version="1.0-draft",
        interviewer_profile_id="standard",
        interviewer_profile_version="1",
        prompt_template_version="probe-1",
        provider="test",
        model="m",
        gateway_capability_tier="B",
        graph_schema_version=1,
        graph_context_projection_schema_version=(
            GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION
        ),
        design_context_projection_schema_version=(
            DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION
        ),
        excerpt_normalization_version=EXCERPT_NORMALIZATION_VERSION,
    )
    now = datetime.now(UTC)
    probe_id = "probe_unanswered"
    async with db_factory() as db:
        db.add(
            DeepDiveProbeRecord(
                probe_id=probe_id,
                session_id=session_id,
                probe_order=2,
                concern_id="hot_link_read_concentration",
                topic="Traffic concentration & caching",
                category="Traffic concentration & caching",
                title="Hot link read concentration",
                question_text="How does the redirect path protect a hot key?",
                rationale=None,
                references_json="[]",
                stress_scenario_id=None,
                context_snapshot_json=json.dumps(
                    snapshot.model_dump(mode="json"),
                    sort_keys=True,
                ),
                versions_json=json.dumps(
                    versions.model_dump(mode="json"),
                    sort_keys=True,
                ),
                status=ProbeStatus.ACTIVE.value,
                follow_up_count=0,
                created_at=now,
                updated_at=now,
            )
        )
        await db.commit()
    return probe_id

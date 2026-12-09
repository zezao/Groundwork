"""Explicit confirmation, immutable revision, both hashes (spec §4, §8.3, §9)."""

from __future__ import annotations

from typing import Any

from evaluation_support import create_session, seed_design, submit
from httpx import AsyncClient


def _walk_keys(value: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        keys.update(value.keys())
        for item in value.values():
            keys.update(_walk_keys(item))
    elif isinstance(value, list):
        for item in value:
            keys.update(_walk_keys(item))
    return keys


async def test_submission_requires_explicit_confirmation(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)

    response = await submit(api_client, session_id, confirmed=False)
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "submission.confirmation_required"

    revisions = await api_client.get(f"/api/sessions/{session_id}/revisions")
    assert revisions.json() == []


async def test_confirmed_submission_creates_an_immutable_revision(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)

    response = await submit(api_client, session_id)
    assert response.status_code == 201, response.text
    scorecard = response.json()

    assert scorecard["revision_number"] == 1
    assert scorecard["evaluation_status"] == "completed"
    assert scorecard["stale"] is False
    assert scorecard["evaluator"]["kind"] == "model"
    assert scorecard["evaluator"]["provider"] == "test"
    assert scorecard["evaluator"]["model"] == "m"
    assert scorecard["evaluator"]["is_mock"] is False
    assert scorecard["evaluator"]["verified"] is False
    assert scorecard["static_findings"] == []
    assert scorecard["criteria"]

    # No aggregate score anywhere in the payload (spec §4).
    keys = _walk_keys(scorecard)
    assert not {"score", "aggregate_score", "average", "percentage"} & keys

    revisions = (await api_client.get(f"/api/sessions/{session_id}/revisions")).json()
    assert len(revisions) == 1
    summary = revisions[0]
    assert summary["revision_number"] == 1
    assert len(summary["content_hash"]) == 64
    assert len(summary["semantic_content_hash"]) == 64
    assert summary["evaluation_status"] == "completed"

    detail = (
        await api_client.get(
            f"/api/sessions/{session_id}/revisions/{summary['revision_id']}"
        )
    ).json()
    assert detail["content_hash"] == summary["content_hash"]
    assert detail["semantic_content_hash"] == summary["semantic_content_hash"]
    assert detail["snapshot"]["artifacts"]["functional_requirements"][0]["id"] == (
        "fr_create"
    )
    assert len(detail["snapshot"]["graph_document"]["nodes"]) == 4

    # The session's own semantic hash matches the revision's so staleness agrees.
    session = (await api_client.get(f"/api/sessions/{session_id}")).json()
    assert session["semantic_content_hash"] == summary["semantic_content_hash"]


async def test_revision_creation_is_idempotent(api_client: AsyncClient) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)

    first = await submit(api_client, session_id, key="submit-1")
    second = await submit(api_client, session_id, key="submit-1")
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["revision_id"] == second.json()["revision_id"]

    revisions = (await api_client.get(f"/api/sessions/{session_id}/revisions")).json()
    assert len(revisions) == 1


async def test_stale_expected_revision_is_rejected(api_client: AsyncClient) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)

    response = await submit(api_client, session_id, expected_revision=999)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "session.revision_conflict"
    assert (
        await api_client.get(f"/api/sessions/{session_id}/revisions")
    ).json() == []

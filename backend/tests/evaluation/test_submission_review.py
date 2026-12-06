"""Submission review reads the draft and never writes (spec §4, §5.2)."""

from __future__ import annotations

from evaluation_support import artifacts_payload, create_session, seed_design
from httpx import AsyncClient

MOCK_LABEL = "Mocked evaluator (not a real model)"


async def test_review_summarizes_the_draft_without_creating_a_revision(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)

    response = await api_client.get(f"/api/sessions/{session_id}/submission")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["session_id"] == session_id
    assert body["current_revision"] == 0
    assert body["can_submit"] is True
    assert body["confirmation_required"] is True
    assert body["deep_dive_status"] == "not_started"
    assert body["evaluator"]["label"] == MOCK_LABEL
    assert body["evaluator"]["is_mock"] is True
    assert body["evaluator"]["verified"] is False
    assert body["evaluator"]["calibration_status"] == "unverified"
    assert body["disclosure"]["external_request"] is False

    sections = {section["key"]: section for section in body["artifact_sections"]}
    assert set(sections) == {
        "requirements",
        "nfrs",
        "assumptions",
        "estimates",
        "entities",
        "api",
        "architecture",
    }
    assert all(section["count"] == 0 for section in sections.values())
    assert any("Estimates were skipped." in item for item in body["missing_or_partial"])

    revisions = await api_client.get(f"/api/sessions/{session_id}/revisions")
    assert revisions.status_code == 200
    assert revisions.json() == []
    assert (
        await api_client.get(f"/api/sessions/{session_id}/scorecard")
    ).status_code == 404


async def test_review_reflects_recorded_artifacts(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)

    body = (await api_client.get(f"/api/sessions/{session_id}/submission")).json()
    sections = {section["key"]: section for section in body["artifact_sections"]}

    assert sections["requirements"]["count"] == 2
    assert sections["requirements"]["status"] == "included"
    assert sections["nfrs"]["count"] == 1
    assert sections["entities"]["count"] == 1
    assert sections["api"]["count"] == 2
    assert sections["architecture"]["detail"] == "4 nodes · 3 edges"
    assert body["current_semantic_content_hash"]

    # The review still never wrote anything.
    assert (await api_client.get(f"/api/sessions/{session_id}/revisions")).json() == []
    assert artifacts_payload()["functional_requirements"][0]["id"] == "fr_create"

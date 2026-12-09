"""Submission review reads the draft and never writes (spec §4, §5.2)."""

from __future__ import annotations

from evaluation_support import (
    artifacts_payload,
    create_session,
    seed_design,
    submit,
)
from httpx import AsyncClient


async def test_review_summarizes_the_draft_without_creating_a_revision(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)

    response = await api_client.get(f"/api/sessions/{session_id}/submission")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["session_id"] == session_id
    assert body["current_revision"] == 0
    assert body["next_revision"] == 1
    assert body["can_submit"] is True
    assert body["confirmation_required"] is True
    assert body["deep_dive_status"] == "not_started"
    assert body["evaluator"]["kind"] == "model"
    assert body["evaluator"]["label"] == "test/m"
    assert body["evaluator"]["is_mock"] is False
    assert body["evaluator"]["verified"] is False
    assert body["evaluator"]["calibration_status"] == "unverified"
    assert body["disclosure"]["external_request"] is True
    assert body["disclosure"]["provider_host"] == "api.example.test"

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


async def test_review_reports_the_next_immutable_revision_number(
    api_client: AsyncClient,
) -> None:
    """The review label is the submitted revision, not the draft save counter.

    The draft save counter advances on every autosave, so it diverges from the
    monotonic immutable revision number. Showing it as "rev N" made the review
    claim a revision that was never submitted (spec §8.3, §9).
    """

    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)
    for _ in range(3):
        await seed_design(api_client, session_id)

    first_review = (
        await api_client.get(f"/api/sessions/{session_id}/submission")
    ).json()
    assert first_review["current_revision"] > 1
    assert first_review["next_revision"] == 1

    first = (await submit(api_client, session_id)).json()
    assert first["revision_number"] == first_review["next_revision"] == 1

    changed = artifacts_payload()
    changed["functional_requirements"][0]["text"] = (
        "Users can create a short link from a long URL with a custom alias."
    )
    saved = await api_client.put(
        f"/api/sessions/{session_id}/artifacts", json={"artifacts": changed}
    )
    assert saved.status_code == 200, saved.text

    second_review = (
        await api_client.get(f"/api/sessions/{session_id}/submission")
    ).json()
    assert second_review["next_revision"] == 2

    second = (await submit(api_client, session_id)).json()
    assert second["revision_number"] == second_review["next_revision"] == 2


async def test_review_resolves_the_registry_label_before_submission(
    api_client: AsyncClient, monkeypatch: object
) -> None:
    """The pre-submission preview already carries the registry's label (§10.11)."""

    import groundwork.evaluation.service as service

    monkeypatch.setattr(  # type: ignore[attr-defined]
        service,
        "resolve_calibration_status",
        lambda **_kwargs: "verified",
    )
    session_id = await create_session(api_client)

    body = (await api_client.get(f"/api/sessions/{session_id}/submission")).json()
    evaluator = body["evaluator"]
    assert evaluator["calibration_status"] == "verified"
    assert evaluator["verified"] is True
    assert "met Groundwork's calibration gates" in evaluator["notice"]

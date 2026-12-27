"""Mocked scorecard: labels, evidence anchoring, static findings (spec §4, §10.7-§10.10)."""

from __future__ import annotations

from evaluation_support import (
    create_session,
    insert_unanswered_probe,
    seed_design,
    submit,
)
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.contracts import (
    ArtifactRef,
    Evidence,
    RevisionSnapshot,
    check_evidence,
)
from groundwork.evaluation.judge import build_projection
from groundwork.evaluation.static_findings import (
    KIND_NFR_WITHOUT_NUMERIC_TARGET,
    KIND_ORPHAN_NODE,
    KIND_UNANSWERED_PROBE,
    KIND_UNLINKED_API,
)
from groundwork.models import InterviewSession


async def test_static_findings_are_separate_deterministic_facts(
    api_client: AsyncClient,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    session_id = await create_session(api_client)
    await seed_design(
        api_client,
        session_id,
        unlinked_p0=True,
        vague_nfr=True,
        orphan=True,
    )
    await insert_unanswered_probe(db_factory, session_id)

    response = await submit(api_client, session_id)
    assert response.status_code == 201, response.text
    scorecard = response.json()

    findings = scorecard["static_findings"]
    kinds = {finding["kind"] for finding in findings}
    assert kinds == {
        KIND_ORPHAN_NODE,
        KIND_UNLINKED_API,
        KIND_NFR_WITHOUT_NUMERIC_TARGET,
        KIND_UNANSWERED_PROBE,
    }
    for finding in findings:
        assert set(finding) == {
            "finding_id",
            "kind",
            "artifact_refs",
            "fact_text",
        }
        assert "status" not in finding
        assert finding["artifact_refs"]

    unlinked = next(
        finding for finding in findings if finding["kind"] == KIND_UNLINKED_API
    )
    assert unlinked["fact_text"] == (
        "fr_redirect is not listed as supported by any API operation."
    )
    nfr = next(
        finding
        for finding in findings
        if finding["kind"] == KIND_NFR_WITHOUT_NUMERIC_TARGET
    )
    assert "no digit in its text and no structured threshold" in nfr["fact_text"]

    # Findings are never criteria.
    criterion_ids = {item["criterion_id"] for item in scorecard["criteria"]}
    assert not criterion_ids & kinds


async def test_legacy_pinned_session_still_submits_and_reads_scorecard(
    api_client: AsyncClient,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    session_id = await create_session(api_client)
    async with db_factory() as db:
        session = await db.get(InterviewSession, session_id)
        assert session is not None
        session.rubric_version = "1.0-draft"
        await db.commit()

    await seed_design(api_client, session_id)
    response = await submit(api_client, session_id)
    assert response.status_code == 201, response.text
    scorecard = response.json()
    assert scorecard["evaluation_status"] == "completed"
    assert len(scorecard["criteria"]) == 11

    read = await api_client.get(f"/api/sessions/{session_id}/scorecard")
    assert read.status_code == 200, read.text
    assert read.json()["evaluation_id"] == scorecard["evaluation_id"]


async def test_scorecard_names_the_real_evaluator_and_is_unverified(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)

    scorecard = (await submit(api_client, session_id)).json()
    evaluator = scorecard["evaluator"]
    assert evaluator["kind"] == "model"
    assert evaluator["label"] == "test/m"
    assert evaluator["provider"] == "test"
    assert evaluator["model"] == "m"
    assert evaluator["capability_tier"] == "B"
    assert evaluator["is_mock"] is False
    assert evaluator["verified"] is False
    assert evaluator["calibration_status"] == "unverified"
    assert "has not been checked" in evaluator["notice"]

    assert len(scorecard["criteria"]) == 11
    assert {item["status"] for item in scorecard["criteria"]} <= {
        "pass",
        "partial",
        "fail",
    }
    dimensions = {item["dimension"] for item in scorecard["dimensions"]}
    assert dimensions == {
        "Scoping & NFRs",
        "Data Model & APIs",
        "Architecture, Deep Dives & Trade-offs",
    }
    assert scorecard["reference_solution_unlocked"] is True
    reference = scorecard["reference_solution"]
    assert reference is not None
    assert reference["requirements_restated"]
    assert all(
        set(section) == {"key", "title", "content"}
        for section in reference["sections"]
    )
    assert [section["key"] for section in reference["sections"]] == [
        "key_generation",
        "storage",
        "write_path",
        "redirect_path",
        "analytics_path",
        "availability_and_failure_handling",
        "capacity",
    ]
    assert "key_generation" not in reference
    assert "redirect_path" not in reference
    assert "analytics_path" not in reference


async def test_every_evidence_item_anchors_to_the_revision(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)
    scorecard = (await submit(api_client, session_id)).json()

    detail = (
        await api_client.get(
            f"/api/sessions/{session_id}/revisions/{scorecard['revision_id']}"
        )
    ).json()
    snapshot = RevisionSnapshot.model_validate(detail["snapshot"])
    projection = build_projection(snapshot)

    evidence_count = 0
    for criterion in scorecard["criteria"]:
        for item in criterion["evidence"]:
            evidence_count += 1
            evidence = Evidence(
                reference=ArtifactRef.model_validate(item["reference"]),
                excerpt=item["excerpt"],
            )
            check = check_evidence(projection, evidence)
            assert check.ok, (criterion["criterion_id"], item, check.reason)
            assert item["display_text"]
    assert evidence_count > 0


async def test_reevaluating_a_revision_keeps_the_prior_evaluation(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)
    first = (await submit(api_client, session_id)).json()

    response = await api_client.post(
        f"/api/sessions/{session_id}/revisions/{first['revision_id']}/evaluate"
    )
    assert response.status_code == 201, response.text
    second = response.json()
    assert second["revision_id"] == first["revision_id"]
    assert second["evaluation_id"] != first["evaluation_id"]

    revisions = (
        await api_client.get(f"/api/sessions/{session_id}/revisions")
    ).json()
    assert len(revisions) == 1


async def test_scorecard_calibration_label_comes_from_the_registry(
    api_client: AsyncClient, monkeypatch: object
) -> None:
    import groundwork.evaluation.service as service

    monkeypatch.setattr(  # type: ignore[attr-defined]
        service,
        "resolve_calibration_status",
        lambda **_kwargs: "verified",
    )
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)

    scorecard = (await submit(api_client, session_id)).json()
    evaluator = scorecard["evaluator"]
    assert evaluator["calibration_status"] == "verified"
    assert evaluator["verified"] is True
    assert "met Groundwork's calibration gates" in evaluator["notice"]

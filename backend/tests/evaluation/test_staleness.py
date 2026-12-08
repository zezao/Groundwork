"""Staleness: semantic edits stale an evaluation; layout edits never do (§5.4)."""

from __future__ import annotations

from evaluation_support import (
    artifacts_payload,
    create_session,
    graph_payload,
    insert_unanswered_probe,
    moved_layout_payload,
    seed_design,
    submit,
)
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def _scorecard(api_client: AsyncClient, session_id: str) -> dict:
    response = await api_client.get(f"/api/sessions/{session_id}/scorecard")
    assert response.status_code == 200, response.text
    return response.json()


async def test_layout_only_edit_does_not_stale_the_evaluation(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)
    submitted = (await submit(api_client, session_id)).json()
    assert submitted["stale"] is False

    saved = await api_client.put(
        f"/api/sessions/{session_id}/graph",
        json=moved_layout_payload(),
    )
    assert saved.status_code == 200, saved.text

    scorecard = await _scorecard(api_client, session_id)
    assert scorecard["stale"] is False
    assert (
        scorecard["evaluated_semantic_content_hash"]
        == scorecard["current_semantic_content_hash"]
    )

    # Only the content hash (which includes layout) changed on the draft.
    session = (await api_client.get(f"/api/sessions/{session_id}")).json()
    revisions = (
        await api_client.get(f"/api/sessions/{session_id}/revisions")
    ).json()
    assert session["semantic_content_hash"] == revisions[0]["semantic_content_hash"]
    assert session["content_hash"] != revisions[0]["content_hash"]


async def test_semantic_edit_marks_the_evaluation_stale_without_mutating_it(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)
    submitted = (await submit(api_client, session_id)).json()
    original_revision_id = submitted["revision_id"]
    original_hash = submitted["evaluated_semantic_content_hash"]

    changed = artifacts_payload()
    changed["functional_requirements"][0]["text"] = (
        "Users can create a short link from a long URL with a custom alias."
    )
    saved = await api_client.put(
        f"/api/sessions/{session_id}/artifacts",
        json={"artifacts": changed},
    )
    assert saved.status_code == 200, saved.text

    scorecard = await _scorecard(api_client, session_id)
    assert scorecard["stale"] is True
    assert scorecard["evaluated_semantic_content_hash"] == original_hash
    assert (
        scorecard["current_semantic_content_hash"]
        != scorecard["evaluated_semantic_content_hash"]
    )

    # The prior revision and its snapshot are unchanged.
    detail = (
        await api_client.get(
            f"/api/sessions/{session_id}/revisions/{original_revision_id}"
        )
    ).json()
    assert detail["semantic_content_hash"] == original_hash
    assert detail["snapshot"]["artifacts"]["functional_requirements"][0]["text"] == (
        "Users can create a short link from a long URL."
    )

    revisions = (
        await api_client.get(f"/api/sessions/{session_id}/revisions")
    ).json()
    assert revisions[0]["evaluation_status"] == "completed"
    assert revisions[0]["stale"] is True


async def test_new_submission_creates_a_second_revision_and_clears_staleness(
    api_client: AsyncClient,
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)
    await submit(api_client, session_id)

    changed = artifacts_payload()
    changed["non_functional_requirements"][0]["text"] = (
        "p99 redirect latency stays under 50 ms."
    )
    await api_client.put(
        f"/api/sessions/{session_id}/artifacts", json={"artifacts": changed}
    )

    second = (await submit(api_client, session_id)).json()
    assert second["revision_number"] == 2
    assert second["stale"] is False

    revisions = (
        await api_client.get(f"/api/sessions/{session_id}/revisions")
    ).json()
    assert [item["revision_number"] for item in revisions] == [1, 2]

    # The latest scorecard is revision 2; revision 1's scorecard stays bound to
    # its own immutable revision and is now stale relative to the draft.
    latest = await _scorecard(api_client, session_id)
    assert latest["revision_number"] == 2
    first = (
        await api_client.get(
            f"/api/sessions/{session_id}/revisions/{revisions[0]['revision_id']}/scorecard"
        )
    ).json()
    assert first["revision_number"] == 1
    assert first["stale"] is True
    assert graph_payload()["document"]["schema_version"] == 1


async def test_deep_dive_history_with_an_unchanged_draft_is_not_stale(
    api_client: AsyncClient,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Content that was present at submission is not an edit after submission.

    A session that carries Deep Dive history (here a persisted probe) must not be
    marked stale when the submitted revision stores the same semantic hash
    (spec §5.4, §8.3). This exercises the same-hash comparison with
    non-artifact semantic content present.
    """

    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)
    await insert_unanswered_probe(db_factory, session_id)

    submitted = (await submit(api_client, session_id)).json()
    assert submitted["revision_number"] == 1
    assert submitted["stale"] is False
    assert (
        submitted["evaluated_semantic_content_hash"]
        == submitted["current_semantic_content_hash"]
    )

    scorecard = await _scorecard(api_client, session_id)
    assert scorecard["revision_number"] == 1
    assert scorecard["stale"] is False
    assert (
        scorecard["evaluated_semantic_content_hash"]
        == scorecard["current_semantic_content_hash"]
    )

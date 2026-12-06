"""Startup recovery for interrupted evaluations (spec §9)."""

from __future__ import annotations

from evaluation_support import create_session, seed_design, submit
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.evaluation.service import recover_interrupted_evaluations
from groundwork.models import EvaluationRecord


async def test_recovery_marks_a_running_evaluation_interrupted(
    api_client: AsyncClient,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    session_id = await create_session(api_client)
    await seed_design(api_client, session_id)
    scorecard = (await submit(api_client, session_id)).json()

    async with db_factory() as db:
        evaluation = await db.get(EvaluationRecord, scorecard["evaluation_id"])
        assert evaluation is not None
        evaluation.status = "running"
        evaluation.result_json = None
        await db.commit()

        recovered = await recover_interrupted_evaluations(db)
        assert recovered >= 1

        evaluation = await db.get(EvaluationRecord, scorecard["evaluation_id"])
        assert evaluation is not None
        assert evaluation.status == "interrupted"
        assert evaluation.error_json is not None

    response = await api_client.get(f"/api/sessions/{session_id}/scorecard")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "evaluation.not_completed"

    # A retry against the same immutable revision is still available.
    retry = await api_client.post(
        f"/api/sessions/{session_id}/revisions/{scorecard['revision_id']}/evaluate"
    )
    assert retry.status_code == 201, retry.text
    assert retry.json()["evaluation_status"] == "completed"

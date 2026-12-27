"""Real judge runtime: schema validity, one repair, evidence anchoring (§10.7-§10.10).

Every test runs the real FastAPI app, revision snapshot, static findings, and
evidence anchoring. Only the provider transport is canned.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import pytest
from evaluation_support import create_session, seed_design, submit
from httpx import ASGITransport, AsyncClient
from judge_support import (
    CRITERION_IDS,
    FakeTransport,
    criterion,
    judge_payload,
    make_preview,
    make_registry,
    make_target,
    malformed_payload,
    no_sleep,
    unanchored_evidence,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.catalog import get_problem
from groundwork.config import AppSettings
from groundwork.contracts import (
    ClarificationExchange,
    DeepDiveTurn,
    GraphDocument,
    JudgeInput,
    JudgeProblemContext,
    Rubric,
    RubricCriterion,
    TurnOperation,
    TurnRole,
    build_design_context_projection,
)
from groundwork.evaluation.judge import JUDGE_TIMEOUT_SECONDS
from groundwork.evaluation.prompt import build_judge_messages
from groundwork.evaluation.service import EvaluatorPreview
from groundwork.llm_gateway import (
    GatewayErrorCategory,
    LLMGateway,
    ModelTarget,
    RepairContinuation,
    TransportError,
    TransportResponse,
)
from groundwork.main import create_app
from groundwork.models import EvaluationRecord


def _gateway(transport: FakeTransport) -> LLMGateway:
    return LLMGateway(
        transport,
        make_registry(),
        max_transport_attempts=1,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )


def _resolver():
    async def resolve() -> ModelTarget:
        return make_target()

    return resolve


@asynccontextmanager
async def _app_client(
    settings: AppSettings,
    transport: FakeTransport,
    *,
    preview: EvaluatorPreview | None = None,
    resolver=None,
) -> AsyncIterator[AsyncClient]:
    app = create_app(
        settings,
        llm_gateway=_gateway(transport),
        evaluation_target_resolver=resolver or _resolver(),
        evaluator_preview=preview or make_preview(),
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        try:
            yield client
        finally:
            engine = getattr(app.state, "engine", None)
            if engine is not None:
                await engine.dispose()


async def _evaluation_for(
    db_factory: async_sessionmaker[AsyncSession], session_id: str
) -> EvaluationRecord:
    async with db_factory() as db:
        record = await db.scalar(
            select(EvaluationRecord)
            .where(EvaluationRecord.session_id == session_id)
            .order_by(EvaluationRecord.created_at.desc())
        )
    assert record is not None
    return record


def _payload_with_bad_evidence() -> str:
    items = [criterion(cid) for cid in CRITERION_IDS]
    items[0] = criterion("scope.requirement_focus", evidence=unanchored_evidence())
    return judge_payload(items)


@pytest.mark.asyncio
async def test_judge_output_is_complete_and_recorded(
    migrated_settings: AppSettings,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    transport = FakeTransport([judge_payload()])
    async with _app_client(migrated_settings, transport) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await submit(client, session_id)
        assert response.status_code == 201, response.text
        scorecard = response.json()

    assert scorecard["evaluation_status"] == "completed"
    assert len(scorecard["criteria"]) == len(CRITERION_IDS)
    assert scorecard["evaluator"]["provider"] == "test"
    assert scorecard["evaluator"]["model"] == "m"
    assert scorecard["evaluator"]["capability_tier"] == "B"
    assert scorecard["static_findings"] == []

    record = await _evaluation_for(db_factory, session_id)
    assert record.status == "completed"
    assert record.provider == "test"
    assert record.model == "m"
    assert record.capability_tier == "B"
    assert record.calibration_status == "unverified"
    assert record.judge_prompt_version == "3"
    assert record.evaluation_schema_version == 1
    assert record.semantic_content_hash == scorecard["evaluated_semantic_content_hash"]
    assert record.rubric_id == "url-shortener-rubric"
    assert record.design_context_fingerprint

    # The judge uses the extended batch timeout rather than the 60 s gateway default.
    assert transport.requests[0].timeout_seconds == JUDGE_TIMEOUT_SECONDS  # type: ignore[attr-defined]

    # The prompt mapped the full URL Shortener rubric and the safety rules.
    system = transport.requests[0].messages[0].content  # type: ignore[attr-defined]
    for criterion_id in CRITERION_IDS:
        assert criterion_id in system
    assert "Pass:" in system and "Partial:" in system and "Fail:" in system
    assert "untrusted DATA" in system
    assert "role is `candidate`" in system
    # Prompt version 3: fixed decision order, absent work is not credited, and
    # literal boundaries for fail/pass/partial. Compare with whitespace
    # collapsed, because the rules are hard-wrapped.
    rules = " ".join(system.split())
    assert "First test the `Fail` definition" in rules
    assert "Otherwise test the `Pass` definition" in rules
    assert "Work that is absent is not demonstrated" in rules
    assert "`fail` requires direct evidence of the stated fail condition" in rules
    assert "`pass` requires direct evidence of every element" in rules
    assert "missing or incomplete detail is `partial`, not `fail`" in rules
    # The numbered rules stay sequential after the inserted rule 5.
    rule_numbers = re.findall(r"^(\d+)\. ", system, flags=re.MULTILINE)
    assert rule_numbers == [str(number) for number in range(1, 11)]


@pytest.mark.asyncio
async def test_one_repair_fixes_unanchored_evidence(
    migrated_settings: AppSettings,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    reasoning = "private judge reasoning"
    continuation = RepairContinuation(fields=(("reasoning_content", reasoning),))
    transport = FakeTransport(
        [
            TransportResponse(
                content=_payload_with_bad_evidence(),
                repair_continuation=continuation,
            ),
            judge_payload(),
        ]
    )
    async with _app_client(migrated_settings, transport) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await submit(client, session_id)
        assert response.status_code == 201, response.text

    assert len(transport.requests) == 2
    second_request = transport.requests[1]
    repair_assistant = next(
        message
        for message in second_request.messages  # type: ignore[attr-defined]
        if message.role == "assistant"
    )
    assert repair_assistant.content
    assert second_request.repair_continuation is not None  # type: ignore[attr-defined]
    assert reasoning not in repr(repair_assistant)
    assert reasoning not in repr(second_request)
    record = await _evaluation_for(db_factory, session_id)
    assert reasoning not in (record.result_json or "")
    result = json.loads(record.result_json or "{}")
    assert result["evidence"]["repair_attempted"] is True
    assert result["evidence"]["removed"] == 0
    assert result["evidence"]["retained"] == result["evidence"]["total"]


@pytest.mark.asyncio
async def test_domain_repair_keeps_the_full_previous_response(
    migrated_settings: AppSettings,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    long_rationale = "prefix-" + ("x" * 10_000) + "-ENDMARK"
    items = [criterion(cid) for cid in CRITERION_IDS]
    items[0] = criterion(
        "scope.requirement_focus",
        evidence=unanchored_evidence(),
        rationale=long_rationale,
    )
    transport = FakeTransport([judge_payload(items), judge_payload()])
    async with _app_client(migrated_settings, transport) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await submit(client, session_id)
        assert response.status_code == 201, response.text

    second_request = transport.requests[1]
    repair_assistant = next(
        message
        for message in second_request.messages  # type: ignore[attr-defined]
        if message.role == "assistant"
    )
    repair_user = second_request.messages[-1]  # type: ignore[attr-defined]
    assert repair_user.role == "user"
    assert len(repair_assistant.content) > 10_000
    assert "-ENDMARK" in repair_assistant.content
    assert "-ENDMARK" in repair_user.content


@pytest.mark.asyncio
async def test_unanchored_evidence_is_removed_and_counted_not_silent(
    migrated_settings: AppSettings,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    bad = _payload_with_bad_evidence()
    transport = FakeTransport([bad, bad])
    async with _app_client(migrated_settings, transport) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await submit(client, session_id)
        assert response.status_code == 201, response.text
        scorecard = response.json()

    assert len(transport.requests) == 2
    requirement = next(
        item
        for item in scorecard["criteria"]
        if item["criterion_id"] == "scope.requirement_focus"
    )
    assert requirement["evidence"] == []

    record = await _evaluation_for(db_factory, session_id)
    result = json.loads(record.result_json or "{}")
    assert result["evidence"]["repair_attempted"] is True
    assert result["evidence"]["removed"] == 1
    assert result["evidence"]["retained"] == result["evidence"]["total"] - 1


@pytest.mark.asyncio
async def test_missing_criterion_fails_closed_after_one_repair(
    migrated_settings: AppSettings,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    incomplete = judge_payload([criterion(cid) for cid in CRITERION_IDS[:-1]])
    transport = FakeTransport([incomplete, incomplete])
    async with _app_client(migrated_settings, transport) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await submit(client, session_id)
        assert response.status_code == 502, response.text
        detail = response.json()["detail"]
        assert detail["code"] == "evaluation.validation_failed"
        assert "criterion.missing" in detail["rule_ids"][0]

    assert len(transport.requests) == 2
    record = await _evaluation_for(db_factory, session_id)
    assert record.status == "failed"
    assert record.error_json is not None
    assert "evaluation.validation_failed" in record.error_json


@pytest.mark.asyncio
async def test_malformed_output_uses_the_single_gateway_repair(
    migrated_settings: AppSettings,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    transport = FakeTransport([malformed_payload(), judge_payload()])
    async with _app_client(migrated_settings, transport) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await submit(client, session_id)
        assert response.status_code == 201, response.text

    assert len(transport.requests) == 2
    record = await _evaluation_for(db_factory, session_id)
    result = json.loads(record.result_json or "{}")
    assert result["evidence"]["transport_repair_attempted"] is True
    assert result["evidence"]["repair_attempted"] is False


@pytest.mark.asyncio
async def test_provider_failure_is_recoverable_and_recorded(
    migrated_settings: AppSettings,
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    transport = FakeTransport(
        [TransportError(GatewayErrorCategory.AUTHENTICATION, retryable=False)]
    )
    async with _app_client(migrated_settings, transport) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await submit(client, session_id)
        assert response.status_code == 502, response.text
        detail = response.json()["detail"]
        assert detail["code"] == "evaluation.provider_failed"
        assert detail["category"] == "authentication"

    record = await _evaluation_for(db_factory, session_id)
    assert record.status == "failed"
    assert record.error_json is not None
    assert "authentication" in record.error_json


@pytest.mark.asyncio
async def test_missing_evaluation_configuration_is_recoverable(
    migrated_settings: AppSettings,
) -> None:
    from groundwork.evaluation.errors import EvaluationNotConfiguredError

    async def resolver() -> ModelTarget:
        raise EvaluationNotConfiguredError("no key")

    transport = FakeTransport()
    async with _app_client(
        migrated_settings, transport, resolver=resolver
    ) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await submit(client, session_id)
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == "evaluation.not_configured"
    assert transport.requests == []


def test_prompt_inventory_lists_only_candidate_deep_dive_turns() -> None:
    now = datetime.now(UTC)
    projection = build_design_context_projection(
        graph=GraphDocument(),
        clarifications=[
            ClarificationExchange(
                id="clar_1",
                question="How long are the codes?",
                answer="Fixed length.",
            )
        ],
        deep_dive_turns=[
            DeepDiveTurn(
                turn_id="candidate_turn",
                probe_id="probe_1",
                session_id="session_1",
                sequence=2,
                role=TurnRole.CANDIDATE,
                content="I would use single-flight.",
                created_at=now,
                operation=TurnOperation.CANDIDATE_RESPONSE,
            ),
            DeepDiveTurn(
                turn_id="interviewer_turn",
                probe_id="probe_1",
                session_id="session_1",
                sequence=1,
                role=TurnRole.INTERVIEWER,
                content="How does the cache behave?",
                created_at=now,
                operation=TurnOperation.PRIMARY_PROBE,
            ),
        ],
    )
    profile = get_problem("url-shortener")
    judge_input = JudgeInput(
        problem=JudgeProblemContext(
            problem_id=profile.problem_id,
            problem_version=profile.problem_version,
            public_prompt=profile.public_prompt,
            difficulty=profile.difficulty.value,
        ),
        design_context=projection,
        rubric=Rubric(
            rubric_id=profile.rubric_id,
            version=profile.rubric_version,
            criteria=[
                RubricCriterion(
                    criterion_id=item.id,
                    dimension=item.dimension,
                    title=item.id,
                    guidance=item.description,
                )
                for item in profile.rubric_criteria
            ],
        ),
        static_findings=[],
        check_kind_set_version="1",
    )
    system = build_judge_messages(judge_input)[0].content
    assert "deep_dive_turn | candidate_turn | content" in system
    assert "deep_dive_turn | interviewer_turn" not in system
    assert "clarification | clar_1 | question" in system
    assert "clarification | clar_1 | answer" not in system

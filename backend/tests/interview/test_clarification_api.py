"""Grounded clarification over the real HTTP boundary and a canned gateway.

Spec §4 (Phase 1), §5.2, §8.4, §10.2, §10.9, §10.10. The running app's service
and persistence are exercised end to end; only the provider transport is canned.
"""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator
from typing import Any

import pytest
from clarification_support import (
    CANARY_KEY,
    QUESTION,
    FakeTransport,
    make_registry,
    make_target,
    message_text,
    no_sleep,
    payload,
)
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.api.deps import TargetResolver
from groundwork.catalog import get_problem
from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.interview.errors import ClarificationNotConfiguredError
from groundwork.interview.policy import NOT_SPECIFIED_TEXT
from groundwork.interview.validation import (
    RULE_TECHNOLOGY_NAME,
    RULE_UNKNOWN_SUPPORTING_FACT,
)
from groundwork.llm_gateway import (
    GatewayErrorCategory,
    LLMGateway,
    TransportError,
)
from groundwork.main import create_app
from groundwork.models import (
    ClarificationRecord,
    InterviewSession,
    ValidationRuleCount,
    normalization_counter_key,
)


def _gateway(transport: FakeTransport) -> LLMGateway:
    return LLMGateway(
        transport,
        make_registry(),
        max_transport_attempts=1,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )


def _resolver() -> TargetResolver:
    async def resolve():
        return make_target()

    return resolve


@pytest.fixture
async def client_and_transport(
    migrated_settings: AppSettings,
) -> AsyncIterator[tuple[AsyncClient, FakeTransport]]:
    transport = FakeTransport()
    app = create_app(
        migrated_settings,
        llm_gateway=_gateway(transport),
        clarification_target_resolver=_resolver(),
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


async def _create_session(client: AsyncClient) -> str:
    response = await client.post(
        "/api/sessions", json={"problem_id": "url-shortener"}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _ask(
    client: AsyncClient,
    session_id: str,
    question: str = QUESTION,
    key: str | None = None,
) -> Any:
    headers = {"Idempotency-Key": key} if key else {}
    return await client.post(
        f"/api/sessions/{session_id}/clarifications",
        json={"question": question},
        headers=headers,
    )


async def _session_factory(
    settings: AppSettings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(settings)
    try:
        yield create_sessionmaker(engine)
    finally:
        await engine.dispose()


@pytest.fixture
async def db_factory(
    migrated_settings: AppSettings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    async for factory in _session_factory(migrated_settings):
        yield factory


async def _rule_count(
    factory: async_sessionmaker[AsyncSession], rule_id: str
) -> int:
    async with factory() as db:
        count = await db.scalar(
            select(ValidationRuleCount.count).where(
                ValidationRuleCount.rule_id == rule_id
            )
        )
    return int(count or 0)


async def _record_count(
    factory: async_sessionmaker[AsyncSession], session_id: str
) -> int:
    async with factory() as db:
        records = (
            await db.scalars(
                select(ClarificationRecord).where(
                    ClarificationRecord.session_id == session_id
                )
            )
        ).all()
    return len(records)


async def test_grounded_answer_is_persisted_and_returns_history(
    client_and_transport: tuple[AsyncClient, FakeTransport],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload(
            "Short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
            ["F_CODE_FORMAT"],
        )
    )

    response = await _ask(client, session_id)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["grounded"] is True
    assert body["supporting_fact_ids"] == ["F_CODE_FORMAT"]
    assert body["sequence"] == 1
    assert body["remaining_questions"] == 4
    assert body["provider"] == "test"
    assert body["model"] == "m"
    assert body["capability_tier"] == "B"

    history = await client.get(f"/api/sessions/{session_id}/clarifications")
    assert history.status_code == 200
    payload_json = history.json()
    assert payload_json["max_questions"] == 5
    assert payload_json["remaining_questions"] == 4
    assert payload_json["clarifications"][0]["id"] == body["id"]


async def test_user_facing_clarification_answer_hides_internal_fact_ids(
    client_and_transport: tuple[AsyncClient, FakeTransport],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload(
            "According to F_CODE_FORMAT, short codes are exactly 7 characters "
            "drawn from [a-zA-Z0-9].",
            ["F_CODE_FORMAT"],
        )
    )

    response = await _ask(client, session_id)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["grounded"] is True
    assert body["answer"] == (
        "Short codes are exactly 7 characters drawn from [a-zA-Z0-9]."
    )
    assert re.search(r"\bF_[A-Z0-9_]+\b", body["answer"]) is None
    assert body["supporting_fact_ids"] == ["F_CODE_FORMAT"]

    history = await client.get(f"/api/sessions/{session_id}/clarifications")
    persisted = history.json()["clarifications"][0]
    assert persisted["answer"] == body["answer"]
    assert re.search(r"\bF_[A-Z0-9_]+\b", persisted["answer"]) is None


async def test_prompt_contains_only_public_prompt_and_answerable_facts(
    client_and_transport: tuple[AsyncClient, FakeTransport],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload("Short codes are exactly 7 characters.", ["F_CODE_FORMAT"])
    )

    response = await _ask(client, session_id)
    assert response.status_code == 201

    profile = get_problem("url-shortener")
    request = transport.requests[0]
    system = request.messages[0].content  # type: ignore[attr-defined]
    user = request.messages[1].content  # type: ignore[attr-defined]
    combined = message_text(request)

    assert request.messages[0].role == "system"  # type: ignore[attr-defined]
    assert request.messages[1].role == "user"  # type: ignore[attr-defined]
    assert QUESTION not in system
    assert QUESTION in user
    assert profile.public_prompt in system
    assert profile.unspecified_areas[0].text in system
    assert "F_CODE_FORMAT" in system
    for fact in profile.facts:
        if fact.answerable:
            assert fact.id in system
    assert profile.reference_solution.requirements_restated not in combined
    for section in profile.reference_solution.sections:
        assert section.content not in combined
    assert profile.rubric_criteria[0].description not in combined
    assert profile.concerns[0].expected_considerations[0] not in combined
    assert CANARY_KEY not in combined


async def test_unknown_fact_falls_back_and_counts_the_rule(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload("Short codes are 7 characters.", ["F_NOT_A_REAL_FACT"])
    )

    response = await _ask(client, session_id)

    assert response.status_code == 201
    body = response.json()
    assert body["grounded"] is False
    assert body["answer"] == NOT_SPECIFIED_TEXT
    assert body["supporting_fact_ids"] == []
    assert await _rule_count(db_factory, RULE_UNKNOWN_SUPPORTING_FACT) == 1


async def test_technology_name_falls_back_and_counts_the_rule(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload(
            "Store every link in a Redis cache to keep latency low.",
            ["F_REDIRECT_LATENCY"],
        )
    )

    response = await _ask(client, session_id)

    assert response.status_code == 201
    assert response.json()["answer"] == NOT_SPECIFIED_TEXT
    assert await _rule_count(db_factory, RULE_TECHNOLOGY_NAME) == 1


async def test_pre_parse_normalization_is_counted_durably(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    body = payload(
        "Short codes are exactly 7 characters drawn from [a-zA-Z0-9].",
        ["F_CODE_FORMAT"],
    )
    transport.responses.append(f"```json\n{body}\n```")

    response = await _ask(client, session_id)

    assert response.status_code == 201
    assert response.json()["grounded"] is True
    assert (
        await _rule_count(db_factory, normalization_counter_key("answer_clarification"))
        == 1
    )


async def test_retry_with_the_same_key_does_not_call_the_provider_again(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload("Short codes are exactly 7 characters.", ["F_CODE_FORMAT"])
    )

    first = await _ask(client, session_id, key="clarify-1")
    second = await _ask(client, session_id, key="clarify-1")

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json() == first.json()
    assert len(transport.requests) == 1
    assert await _record_count(db_factory, session_id) == 1


async def test_reusing_a_key_for_a_different_question_is_a_conflict(
    client_and_transport: tuple[AsyncClient, FakeTransport],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload("Short codes are exactly 7 characters.", ["F_CODE_FORMAT"])
    )
    await _ask(client, session_id, key="clarify-1")

    response = await _ask(
        client, session_id, question="What is the capital of France?", key="clarify-1"
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "clarification.idempotency_conflict"
    assert len(transport.requests) == 1


async def test_the_five_question_budget_is_enforced_by_the_backend(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    for _ in range(5):
        transport.responses.append(
            payload("Short codes are exactly 7 characters.", ["F_CODE_FORMAT"])
        )

    for index in range(5):
        response = await _ask(client, session_id, question=f"Question {index}?")
        assert response.status_code == 201
        assert response.json()["remaining_questions"] == 4 - index

    exhausted = await _ask(client, session_id, question="One more?")

    assert exhausted.status_code == 409
    assert exhausted.json()["detail"]["code"] == "clarification.limit_reached"
    assert exhausted.json()["detail"]["limit"] == 5
    assert len(transport.requests) == 5
    assert await _record_count(db_factory, session_id) == 5


async def test_unknown_session_is_a_structured_404(
    client_and_transport: tuple[AsyncClient, FakeTransport],
) -> None:
    client, _ = client_and_transport

    response = await _ask(client, "missing-session")

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "session.not_found"

    history = await client.get("/api/sessions/missing-session/clarifications")
    assert history.status_code == 404


async def test_provider_failure_is_recoverable_and_persists_nothing(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(TransportError(GatewayErrorCategory.TIMEOUT))

    response = await _ask(client, session_id)

    assert response.status_code == 502
    detail = response.json()["detail"]
    assert detail["code"] == "clarification.provider_failed"
    assert detail["category"] == "timeout"
    assert "did not respond in time" in detail["message"]
    assert await _record_count(db_factory, session_id) == 0

    history = await client.get(f"/api/sessions/{session_id}/clarifications")
    assert history.json()["clarifications"] == []


async def test_unconfigured_provider_is_an_actionable_error(
    migrated_settings: AppSettings,
) -> None:
    async def resolve():
        raise ClarificationNotConfiguredError("no active provider")

    app = create_app(
        migrated_settings,
        llm_gateway=_gateway(FakeTransport()),
        clarification_target_resolver=resolve,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        session_id = await _create_session(client)
        response = await _ask(client, session_id)
        engine = getattr(app.state, "engine", None)
        if engine is not None:
            await engine.dispose()

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "clarification.not_configured"


async def test_a_pinned_problem_version_mismatch_is_rejected(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, _ = client_and_transport
    session_id = await _create_session(client)
    async with db_factory() as db:
        session = await db.get(InterviewSession, session_id)
        assert session is not None
        session.problem_version = "0.0-old"
        await db.commit()

    response = await _ask(client, session_id)

    assert response.status_code == 409
    assert (
        response.json()["detail"]["code"]
        == "clarification.profile_version_mismatch"
    )
    assert (
        response.json()["detail"]["message"]
        == "The session's pinned problem version is not available in the catalog"
    )


async def test_no_key_or_candidate_question_is_logged(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload("Short codes are exactly 7 characters.", ["F_CODE_FORMAT"])
    )

    with caplog.at_level(logging.DEBUG, logger="groundwork"):
        response = await _ask(client, session_id)

    assert response.status_code == 201
    assert CANARY_KEY not in caplog.text
    assert QUESTION not in caplog.text
    assert "F_CODE_FORMAT" not in caplog.text


async def test_load_exchanges_provides_the_snapshot_shape(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload("Short codes are exactly 7 characters.", ["F_CODE_FORMAT"])
    )
    assert (await _ask(client, session_id)).status_code == 201

    from groundwork.interview.service import InterviewService

    service = InterviewService(_gateway(FakeTransport()), _resolver())
    async with db_factory() as db:
        exchanges = await service.load_exchanges(db, session_id)

    assert len(exchanges) == 1
    assert exchanges[0].question == QUESTION
    assert exchanges[0].supporting_fact_ids == ["F_CODE_FORMAT"]
    assert exchanges[0].answer_author == "interviewer"
    assert exchanges[0].question_author == "candidate"


async def test_the_provider_key_is_not_persisted(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    migrated_settings: AppSettings,
) -> None:
    client, transport = client_and_transport
    session_id = await _create_session(client)
    transport.responses.append(
        payload("Short codes are exactly 7 characters.", ["F_CODE_FORMAT"])
    )
    assert (await _ask(client, session_id)).status_code == 201

    database = migrated_settings.database_path
    files = [database, database.with_name(database.name + "-wal")]
    for path in files:
        if path.exists():
            assert CANARY_KEY.encode() not in path.read_bytes()

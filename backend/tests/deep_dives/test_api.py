"""Deep Dive HTTP orchestration over the real app and a canned gateway.

Spec §4, §5.6-5.7, §8.1-8.2, §9, §10.3-10.5, §10.9-10.10. Only the provider
transport is canned; the service, persistence, migrations, and state machine are
the running implementation.
"""

from __future__ import annotations

import json
import logging

import pytest
from deep_dive_support import (
    CANARY_KEY,
    CANDIDATE_RESPONSE,
    PROBE_QUESTION,
    FakeTransport,
    close_payload,
    create_session,
    follow_up_payload,
    make_registry,
    message_text,
    no_sleep,
    probe_payload,
    seed_design,
    start_probe,
    submit_turn,
)
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.config import AppSettings
from groundwork.deep_dives import DeepDiveNotConfiguredError
from groundwork.llm_gateway import (
    GatewayErrorCategory,
    LLMGateway,
    RepairContinuation,
    TransportError,
    TransportResponse,
)
from groundwork.main import create_app
from groundwork.models import (
    DeepDiveProbeRecord,
    DeepDiveTurnRecord,
    InterviewSession,
    ValidationRuleCount,
    normalization_counter_key,
)


async def _probe_record(
    factory: async_sessionmaker[AsyncSession], session_id: str
) -> DeepDiveProbeRecord:
    async with factory() as db:
        record = await db.scalar(
            select(DeepDiveProbeRecord).where(
                DeepDiveProbeRecord.session_id == session_id
            )
        )
    assert record is not None
    return record


async def _turns(
    factory: async_sessionmaker[AsyncSession], session_id: str
) -> list[DeepDiveTurnRecord]:
    async with factory() as db:
        result = await db.scalars(
            select(DeepDiveTurnRecord)
            .where(DeepDiveTurnRecord.session_id == session_id)
            .order_by(DeepDiveTurnRecord.sequence)
        )
        return list(result.all())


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


async def test_start_probe_persists_a_snapshot_and_is_idempotent(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    transport.responses.append(probe_payload())

    response = await start_probe(client, session_id, key="probe-1")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "active"
    assert body["active_probe_id"] is not None
    assert body["primary_probes_used"] == 1
    assert body["remaining_primary_probes"] == 2
    assert len(body["probes"]) == 1
    probe = body["probes"][0]
    assert probe["concern_id"] == "hot_link_read_concentration"
    assert probe["status"] == "active"
    assert probe["is_hypothetical"] is True
    assert probe["stress_scenario_id"] == "SS_HOT_LINK"
    assert [ref["artifact_id"] for ref in probe["references"]] == [
        "redirect_cache",
        "link_store",
    ]
    assert body["turns"][0]["role"] == "interviewer"
    assert body["turns"][0]["operation"] == "primary_probe"

    record = await _probe_record(db_factory, session_id)
    snapshot = json.loads(record.context_snapshot_json)
    node_ids = {node["id"] for node in snapshot["design_context"]["graph"]["nodes"]}
    assert {"redirect_cache", "link_store"} <= node_ids
    assert len(snapshot["fingerprint"]) == 64
    versions = json.loads(record.versions_json)
    assert versions["provider"] == "test"
    assert versions["model"] == "m"
    assert versions["gateway_capability_tier"] == "B"

    replay = await start_probe(client, session_id, key="probe-1")
    assert replay.status_code == 201
    assert replay.json() == body
    assert len(transport.requests) == 1

    state = await client.get(f"/api/sessions/{session_id}/deep-dive")
    assert state.status_code == 200
    assert state.json()["probes"][0]["probe_id"] == probe["probe_id"]


async def test_follow_up_reacts_to_the_candidate_and_is_saved_first(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    transport.responses.append(probe_payload())
    started = (await start_probe(client, session_id)).json()
    probe_id = started["active_probe_id"]
    transport.responses.append(follow_up_payload())

    response = await submit_turn(
        client, session_id, probe_id, key="turn-1"
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["probes"][0]["follow_up_count"] == 1
    roles = [turn["role"] for turn in body["turns"]]
    assert roles == ["interviewer", "candidate", "interviewer"]
    assert body["turns"][1]["content"] == CANDIDATE_RESPONSE
    assert body["turns"][2]["operation"] == "follow_up"
    assert body["turns"][2]["content"].startswith("Your answer leans")

    request = transport.requests[1]
    system = request.messages[0].content  # type: ignore[attr-defined]
    combined = message_text(request)
    assert "untrusted" in system.casefold()
    assert CANDIDATE_RESPONSE in combined
    assert CANARY_KEY not in combined

    replay = await submit_turn(
        client, session_id, probe_id, key="turn-1"
    )
    assert replay.status_code == 201
    assert replay.json() == body
    assert len(transport.requests) == 2
    turns = await _turns(db_factory, session_id)
    assert sum(1 for turn in turns if turn.role == "candidate") == 1


async def test_pre_parse_normalization_is_counted_for_probe_and_follow_up(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    transport.responses.append(f"```json\n{probe_payload()}\n```")
    started = (await start_probe(client, session_id)).json()
    probe_id = started["active_probe_id"]
    transport.responses.append(f"```json\n{follow_up_payload()}\n```")

    response = await submit_turn(client, session_id, probe_id, key="turn-norm")

    assert response.status_code == 201, response.text
    assert (
        await _rule_count(
            db_factory, normalization_counter_key("generate_deep_dive_probe")
        )
        == 1
    )
    assert (
        await _rule_count(db_factory, normalization_counter_key("continue_deep_dive"))
        == 1
    )


async def test_provider_failure_keeps_the_candidate_turn_and_retry_resumes(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    transport.responses.append(probe_payload())
    probe_id = (await start_probe(client, session_id)).json()["active_probe_id"]
    transport.responses.append(TransportError(GatewayErrorCategory.TIMEOUT))

    failed = await submit_turn(client, session_id, probe_id, key="turn-1")

    assert failed.status_code == 502
    detail = failed.json()["detail"]
    assert detail["code"] == "deep_dive.provider_failed"
    assert detail["category"] == "timeout"
    turns = await _turns(db_factory, session_id)
    assert [turn.role for turn in turns] == ["interviewer", "candidate"]

    state = await client.get(f"/api/sessions/{session_id}/deep-dive")
    assert state.json()["probes"][0]["follow_up_count"] == 0
    assert state.json()["status"] == "active"

    transport.responses.append(follow_up_payload())
    resumed = await submit_turn(client, session_id, probe_id, key="turn-1")

    assert resumed.status_code == 201, resumed.text
    assert resumed.json()["probes"][0]["follow_up_count"] == 1
    turns_after = await _turns(db_factory, session_id)
    assert sum(1 for turn in turns_after if turn.role == "candidate") == 1


async def test_follow_up_budget_closes_the_probe_without_an_extra_call(
    client_and_transport: tuple[AsyncClient, FakeTransport],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    transport.responses.append(probe_payload())
    probe_id = (await start_probe(client, session_id)).json()["active_probe_id"]
    transport.responses.extend([follow_up_payload(), follow_up_payload()])

    first = await submit_turn(client, session_id, probe_id)
    second = await submit_turn(client, session_id, probe_id)
    third = await submit_turn(client, session_id, probe_id)

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["probes"][0]["follow_up_count"] == 2
    assert third.status_code == 201, third.text
    body = third.json()
    assert body["probes"][0]["status"] == "completed"
    assert body["probes"][0]["follow_up_count"] == 2
    assert body["status"] == "active"
    assert body["active_probe_id"] is None
    assert len(transport.requests) == 3


async def test_skip_finish_and_revisit(
    client_and_transport: tuple[AsyncClient, FakeTransport],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    transport.responses.append(probe_payload())
    first = (await start_probe(client, session_id)).json()
    probe_id = first["active_probe_id"]

    skipped = await client.post(
        f"/api/sessions/{session_id}/deep-dive/probes/{probe_id}/skip"
    )
    assert skipped.status_code == 200
    body = skipped.json()
    assert body["probes"][0]["status"] == "skipped"
    assert body["active_probe_id"] is None
    assert body["status"] == "active"

    transport.responses.append(
        probe_payload(concern_id="redirect_latency_caching")
    )
    second = await start_probe(client, session_id)
    assert second.status_code == 201
    assert second.json()["primary_probes_used"] == 2

    detail = await client.get(
        f"/api/sessions/{session_id}/deep-dive/probes/{probe_id}"
    )
    assert detail.status_code == 200
    assert detail.json()["probe"]["status"] == "skipped"

    finished = await client.post(f"/api/sessions/{session_id}/deep-dive/finish")
    assert finished.status_code == 200
    assert finished.json()["status"] == "finished_early"

    blocked = await start_probe(client, session_id)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "deep_dive.finished"


async def test_invalid_transitions_are_rejected(
    client_and_transport: tuple[AsyncClient, FakeTransport],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)

    not_active = await submit_turn(client, session_id, "missing-probe")
    assert not_active.status_code == 409
    assert not_active.json()["detail"]["code"] == "deep_dive.not_active"

    transport.responses.append(probe_payload())
    started = await start_probe(client, session_id)
    probe_id = started.json()["active_probe_id"]

    second = await start_probe(client, session_id)
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "deep_dive.probe_active"

    wrong = await client.post(
        f"/api/sessions/{session_id}/deep-dive/probes/not-the-active-one/skip"
    )
    assert wrong.status_code == 409
    assert wrong.json()["detail"]["code"] == "deep_dive.probe_not_active"

    missing = await client.post(
        f"/api/sessions/{session_id}/deep-dive/probes/{probe_id}/skip"
    )
    assert missing.status_code == 200


async def test_tier1_violation_gets_one_repair_then_succeeds(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    reasoning = "private interviewer reasoning"
    continuation = RepairContinuation(fields=(("reasoning_content", reasoning),))
    transport.responses.extend(
        [
            TransportResponse(
                content=probe_payload(
                    references=[
                        {
                            "artifact_type": "graph_node",
                            "artifact_id": "not_a_real_node",
                        }
                    ]
                ),
                repair_continuation=continuation,
            ),
            probe_payload(),
        ]
    )

    response = await start_probe(client, session_id)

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
    assert reasoning not in response.text
    record = await _probe_record(db_factory, session_id)
    persisted = " ".join(
        str(getattr(record, column.name)) for column in record.__table__.columns
    )
    assert persisted.strip()
    assert reasoning not in persisted
    assert await _rule_count(
        db_factory, "tier1.artifact_reference_exists"
    ) == 1


async def test_repair_history_keeps_the_full_previous_response(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    long_rationale = "prefix-" + ("x" * 10_000) + "-ENDMARK"
    payload = json.loads(
        probe_payload(
            references=[
                {"artifact_type": "graph_node", "artifact_id": "not_a_real_node"}
            ]
        )
    )
    payload["rationale"] = long_rationale
    transport.responses.extend([json.dumps(payload), probe_payload()])

    response = await start_probe(client, session_id)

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


async def test_repeated_validation_failure_is_recoverable_and_persists_nothing(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    transport.responses.extend(
        [
            probe_payload(
                references=[
                    {"artifact_type": "graph_node", "artifact_id": "not_a_real_node"}
                ]
            ),
            probe_payload(
                references=[
                    {"artifact_type": "graph_node", "artifact_id": "not_a_real_node"}
                ]
            ),
        ]
    )

    response = await start_probe(client, session_id)

    assert response.status_code == 502
    detail = response.json()["detail"]
    assert detail["code"] == "deep_dive.validation_failed"
    assert "tier1.artifact_reference_exists" in detail["rule_ids"]
    async with db_factory() as db:
        probes = (
            await db.scalars(
                select(DeepDiveProbeRecord).where(
                    DeepDiveProbeRecord.session_id == session_id
                )
            )
        ).all()
    assert probes == []
    state = await client.get(f"/api/sessions/{session_id}/deep-dive")
    assert state.json()["status"] == "not_started"


async def test_no_key_candidate_text_or_question_is_logged(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, transport = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    transport.responses.append(probe_payload())
    with caplog.at_level(logging.DEBUG, logger="groundwork"):
        started = await start_probe(client, session_id)
        probe_id = started.json()["active_probe_id"]
        transport.responses.append(close_payload())
        await submit_turn(client, session_id, probe_id)

    assert CANARY_KEY not in caplog.text
    assert CANDIDATE_RESPONSE not in caplog.text
    assert PROBE_QUESTION not in caplog.text


async def test_pinned_problem_version_mismatch_is_rejected(
    client_and_transport: tuple[AsyncClient, FakeTransport],
    db_factory: async_sessionmaker[AsyncSession],
) -> None:
    client, _ = client_and_transport
    session_id = await create_session(client)
    await seed_design(client, session_id)
    async with db_factory() as db:
        session = await db.get(InterviewSession, session_id)
        assert session is not None
        session.problem_version = "0.0-old"
        await db.commit()

    response = await client.get(f"/api/sessions/{session_id}/deep-dive")

    assert response.status_code == 409
    assert (
        response.json()["detail"]["code"]
        == "deep_dive.profile_version_mismatch"
    )


async def test_unconfigured_provider_is_actionable(
    migrated_settings: AppSettings,
) -> None:
    async def resolve():
        raise DeepDiveNotConfiguredError("no active provider")

    app = create_app(
        migrated_settings,
        llm_gateway=LLMGateway(
            FakeTransport(),
            make_registry(),
            max_transport_attempts=1,
            retry_backoff_seconds=0.0,
            sleep=no_sleep,
        ),
        deep_dive_target_resolver=resolve,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        session_id = await create_session(client)
        await seed_design(client, session_id)
        response = await start_probe(client, session_id)
        engine = getattr(app.state, "engine", None)
        if engine is not None:
            await engine.dispose()

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "deep_dive.not_configured"

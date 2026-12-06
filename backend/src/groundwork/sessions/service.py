"""Session lifecycle, Phase 1-2 artifact persistence, and idempotency.

Writes are short and transactional (spec §8.4). A caller-supplied idempotency
key stores the exact response it produced, so a retried create/save returns the
original result instead of duplicating a session or advancing the revision
twice. The service raises typed errors; the HTTP layer maps them to structured
responses.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from groundwork.catalog import UnknownProblemError, get_problem
from groundwork.contracts import (
    InterviewerProfileRef,
    KnowledgeProfileRef,
    ProblemRef,
    RubricRef,
    SnapshotArtifacts,
)
from groundwork.contracts.hashing import canonical_json, sha256_hex
from groundwork.models import IdempotencyRecord, InterviewSession, utcnow

from .gates import GateSummary, evaluate_gates, unlocked_phase
from .schemas import (
    CreateSessionRequest,
    PhaseUpdateRequest,
    SaveArtifactsRequest,
    SessionResponse,
    SessionSummary,
    SessionVersions,
)
from .validation import validate_artifacts

CREATE_OPERATION = "create_session"
SAVE_OPERATION = "save_artifacts"
PHASE_OPERATION = "update_phase"


class SessionNotFoundError(KeyError):
    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        super().__init__(session_id)


class RevisionConflictError(Exception):
    def __init__(self, expected: int, current: int) -> None:
        self.expected = expected
        self.current = current
        super().__init__(f"expected revision {expected}, current revision is {current}")


class IdempotencyConflictError(Exception):
    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(f"idempotency key {key!r} was used for a different request")


class PhaseNotAvailableError(Exception):
    def __init__(self, phase: int) -> None:
        self.phase = phase
        super().__init__(f"phase {phase} is not available in this milestone")


class PhaseBlockedError(Exception):
    def __init__(self, phase: int, gates: GateSummary) -> None:
        self.phase = phase
        self.gates = gates
        super().__init__(f"phase {phase} is blocked by incomplete earlier phases")


def _dump_artifacts(artifacts: SnapshotArtifacts) -> str:
    return json.dumps(artifacts.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _load_artifacts(session: InterviewSession) -> SnapshotArtifacts:
    return SnapshotArtifacts.model_validate_json(session.artifacts_json)


def _request_hash(payload: object) -> str:
    return sha256_hex(canonical_json(payload))


def _response_json(response: SessionResponse) -> str:
    return json.dumps(response.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _versions(session: InterviewSession) -> SessionVersions:
    return SessionVersions(
        problem=ProblemRef(id=session.problem_id, version=session.problem_version),
        knowledge_profile=KnowledgeProfileRef(
            id=session.knowledge_profile_id,
            version=session.knowledge_profile_version,
        ),
        rubric=RubricRef(id=session.rubric_id, version=session.rubric_version),
        interviewer_profile=InterviewerProfileRef(
            id=session.interviewer_profile_id,
            version=session.interviewer_profile_version,
        ),
    )


def _build_response(
    session: InterviewSession,
    artifacts: SnapshotArtifacts,
    *,
    gates: GateSummary | None = None,
) -> SessionResponse:
    gate_summary = gates or evaluate_gates(artifacts)
    return SessionResponse(
        id=session.id,
        problem_id=session.problem_id,
        current_phase=session.current_phase,
        unlocked_phase=unlocked_phase(gate_summary),
        revision=session.revision,
        versions=_versions(session),
        artifacts=artifacts,
        gates=gate_summary,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def _build_summary(session: InterviewSession, artifacts: SnapshotArtifacts) -> SessionSummary:
    gates = evaluate_gates(artifacts)
    title = session.problem_id
    difficulty = "unknown"
    try:
        profile = get_problem(session.problem_id)
    except UnknownProblemError:
        pass
    else:
        title = profile.title
        difficulty = profile.difficulty.value
    return SessionSummary(
        id=session.id,
        problem_id=session.problem_id,
        title=title,
        difficulty=difficulty,
        current_phase=session.current_phase,
        unlocked_phase=unlocked_phase(gates),
        revision=session.revision,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


async def _check_idempotency(
    db: AsyncSession,
    key: str | None,
    operation: str,
    request_hash: str,
) -> tuple[int, str] | None:
    if not key:
        return None
    record = await db.get(IdempotencyRecord, key)
    if record is None:
        return None
    if record.operation != operation or record.request_hash != request_hash:
        raise IdempotencyConflictError(key)
    return record.status_code, record.response_json


def _add_idempotency(
    db: AsyncSession,
    key: str | None,
    operation: str,
    request_hash: str,
    status_code: int,
    response_json: str,
    created_at: datetime,
) -> None:
    if not key:
        return
    db.add(
        IdempotencyRecord(
            key=key,
            operation=operation,
            request_hash=request_hash,
            status_code=status_code,
            response_json=response_json,
            created_at=created_at,
        )
    )


async def _replay_after_race(
    db: AsyncSession,
    exc: IntegrityError,
    key: str | None,
    operation: str,
    request_hash: str,
) -> tuple[int, str]:
    await db.rollback()
    if not key:
        raise exc
    record = await db.get(IdempotencyRecord, key)
    if record is None or record.operation != operation or record.request_hash != request_hash:
        raise IdempotencyConflictError(key)
    return record.status_code, record.response_json


def _replay_response(response_json: str) -> SessionResponse:
    return SessionResponse.model_validate_json(response_json)


async def create_session(
    db: AsyncSession,
    request: CreateSessionRequest,
    idempotency_key: str | None = None,
) -> tuple[SessionResponse, int]:
    request_hash = _request_hash(request.model_dump(mode="json"))
    replay = await _check_idempotency(db, idempotency_key, CREATE_OPERATION, request_hash)
    if replay is not None:
        return _replay_response(replay[1]), replay[0]

    profile = get_problem(request.problem_id)

    now = utcnow()
    session = InterviewSession(
        id=uuid.uuid4().hex,
        problem_id=profile.problem_id,
        problem_version=profile.problem_version,
        knowledge_profile_id=profile.knowledge_profile_id,
        knowledge_profile_version=profile.knowledge_profile_version,
        rubric_id=profile.rubric_id,
        rubric_version=profile.rubric_version,
        interviewer_profile_id=profile.interviewer_profile_id,
        interviewer_profile_version=profile.interviewer_profile_version,
        current_phase=1,
        revision=0,
        artifacts_json=_dump_artifacts(SnapshotArtifacts()),
        created_at=now,
        updated_at=now,
    )
    db.add(session)
    await db.flush()

    artifacts = SnapshotArtifacts()
    response = _build_response(session, artifacts)
    _add_idempotency(
        db,
        idempotency_key,
        CREATE_OPERATION,
        request_hash,
        201,
        _response_json(response),
        now,
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        status_code, body = await _replay_after_race(
            db, exc, idempotency_key, CREATE_OPERATION, request_hash
        )
        return _replay_response(body), status_code

    return response, 201


async def list_sessions(db: AsyncSession) -> list[SessionSummary]:
    result = await db.scalars(
        select(InterviewSession).order_by(InterviewSession.updated_at.desc())
    )
    return [
        _build_summary(session, _load_artifacts(session))
        for session in result.all()
    ]


async def get_session(db: AsyncSession, session_id: str) -> SessionResponse:
    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise SessionNotFoundError(session_id)
    return _build_response(session, _load_artifacts(session))


async def save_artifacts(
    db: AsyncSession,
    session_id: str,
    request: SaveArtifactsRequest,
    idempotency_key: str | None = None,
) -> tuple[SessionResponse, int]:
    request_hash = _request_hash(request.model_dump(mode="json"))
    replay = await _check_idempotency(db, idempotency_key, SAVE_OPERATION, request_hash)
    if replay is not None:
        return _replay_response(replay[1]), replay[0]

    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    if request.expected_revision is not None and session.revision != request.expected_revision:
        raise RevisionConflictError(request.expected_revision, session.revision)

    validate_artifacts(request.artifacts)

    now = utcnow()
    session.artifacts_json = _dump_artifacts(request.artifacts)
    session.revision += 1
    session.updated_at = now
    await db.flush()

    response = _build_response(session, request.artifacts)
    _add_idempotency(
        db,
        idempotency_key,
        SAVE_OPERATION,
        request_hash,
        200,
        _response_json(response),
        now,
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        status_code, body = await _replay_after_race(
            db, exc, idempotency_key, SAVE_OPERATION, request_hash
        )
        return _replay_response(body), status_code

    return response, 200


async def update_phase(
    db: AsyncSession,
    session_id: str,
    request: PhaseUpdateRequest,
    idempotency_key: str | None = None,
) -> tuple[SessionResponse, int]:
    request_hash = _request_hash(request.model_dump(mode="json"))
    replay = await _check_idempotency(db, idempotency_key, PHASE_OPERATION, request_hash)
    if replay is not None:
        return _replay_response(replay[1]), replay[0]

    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    if request.expected_revision is not None and session.revision != request.expected_revision:
        raise RevisionConflictError(request.expected_revision, session.revision)

    if request.phase == 4:
        raise PhaseNotAvailableError(4)

    artifacts = _load_artifacts(session)
    gates = evaluate_gates(artifacts)
    if request.phase > session.current_phase and request.phase > unlocked_phase(gates):
        raise PhaseBlockedError(request.phase, gates)

    now = utcnow()
    session.current_phase = request.phase
    session.revision += 1
    session.updated_at = now
    await db.flush()

    response = _build_response(session, artifacts, gates=gates)
    _add_idempotency(
        db,
        idempotency_key,
        PHASE_OPERATION,
        request_hash,
        200,
        _response_json(response),
        now,
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        status_code, body = await _replay_after_race(
            db, exc, idempotency_key, PHASE_OPERATION, request_hash
        )
        return _replay_response(body), status_code

    return response, 200

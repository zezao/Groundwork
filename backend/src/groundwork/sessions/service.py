"""Session lifecycle, artifact/graph persistence, gates, and idempotency.

Writes are short and transactional (spec §8.4). A caller-supplied idempotency
key stores the exact response it produced, so a retried create/save returns the
original result instead of duplicating a session or advancing the revision
twice. The service raises typed errors; the HTTP layer maps them to structured
responses.

The canonical graph and its layout are stored separately. The dual hashes in
this module are computed over the same ``RevisionSnapshot`` payload submission
will use, so a layout-only save changes ``content_hash`` but not
``semantic_content_hash`` (spec §8.3, §9).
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
    ClarificationExchange,
    DeepDiveProbe,
    DeepDiveTurn,
    GraphDocument,
    GraphLayout,
    InterviewerProfileRef,
    KnowledgeProfileRef,
    ProblemRef,
    RevisionSnapshot,
    RevisionVersionRefs,
    RubricRef,
    SnapshotArtifacts,
    content_hash,
    semantic_content_hash,
)
from groundwork.contracts.hashing import canonical_json, sha256_hex
from groundwork.deep_dives import load_persisted_probes, load_persisted_turns
from groundwork.graph import (
    MAX_GRAPH_PAYLOAD_BYTES,
    GraphTooLargeError,
    InvalidGraphError,
    graph_payload_size,
    save_validation_errors,
)
from groundwork.interview import load_clarification_exchanges
from groundwork.models import IdempotencyRecord, InterviewSession, utcnow

from .gates import GateSummary, evaluate_gates, unlocked_phase
from .schemas import (
    CreateSessionRequest,
    PhaseUpdateRequest,
    SaveArtifactsRequest,
    SaveGraphRequest,
    SessionResponse,
    SessionSummary,
    SessionVersions,
)
from .validation import validate_artifacts

CREATE_OPERATION = "create_session"
SAVE_OPERATION = "save_artifacts"
PHASE_OPERATION = "update_phase"
GRAPH_OPERATION = "save_graph"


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


def _dump_graph(document: GraphDocument, layout: GraphLayout) -> tuple[str, str]:
    document_json = json.dumps(
        document.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )
    layout_json = json.dumps(
        layout.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )
    return document_json, layout_json


def _load_graph(session: InterviewSession) -> tuple[GraphDocument, GraphLayout]:
    return (
        GraphDocument.model_validate_json(session.graph_document_json),
        GraphLayout.model_validate_json(session.graph_layout_json),
    )


def _build_snapshot(
    session: InterviewSession,
    artifacts: SnapshotArtifacts,
    document: GraphDocument,
    layout: GraphLayout,
    *,
    clarifications: list[ClarificationExchange] | None = None,
    probes: list[DeepDiveProbe] | None = None,
    turns: list[DeepDiveTurn] | None = None,
) -> RevisionSnapshot:
    """Assemble the immutable-snapshot payload the dual hashes are computed over.

    The same shape submission uses, including clarification history and the
    Deep Dive conversation, so a session's reported ``semantic_content_hash``
    matches the hash a revision would store and edit-after-submission staleness
    is computed against the same content (spec §5.4, §8.3, §9).
    """

    return RevisionSnapshot(
        versions=RevisionVersionRefs(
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
            graph_schema_version=document.schema_version,
        ),
        artifacts=artifacts,
        graph_document=document,
        graph_layout=layout,
        clarifications=list(clarifications or ()),
        deep_dive_probes=list(probes or ()),
        deep_dive_turns=list(turns or ()),
    )


async def _load_history(
    db: AsyncSession, session_id: str
) -> tuple[list[ClarificationExchange], list[DeepDiveProbe], list[DeepDiveTurn]]:
    clarifications = await load_clarification_exchanges(db, session_id)
    probes = await load_persisted_probes(db, session_id)
    turns = await load_persisted_turns(db, session_id)
    return clarifications, probes, turns


def _session_hashes(
    session: InterviewSession,
    artifacts: SnapshotArtifacts,
    document: GraphDocument,
    layout: GraphLayout,
    clarifications: list[ClarificationExchange],
    probes: list[DeepDiveProbe],
    turns: list[DeepDiveTurn],
) -> tuple[str, str]:
    snapshot = _build_snapshot(
        session,
        artifacts,
        document,
        layout,
        clarifications=clarifications,
        probes=probes,
        turns=turns,
    )
    return content_hash(snapshot), semantic_content_hash(snapshot)


async def build_current_snapshot(
    db: AsyncSession, session: InterviewSession
) -> RevisionSnapshot:
    """Build the snapshot the current mutable draft would submit as.

    The evaluation slice and the session response use this one builder so
    staleness and revision hashes agree byte-for-byte (spec §5.4, §9).
    """

    document, layout = _load_graph(session)
    clarifications, probes, turns = await _load_history(db, session.id)
    return _build_snapshot(
        session,
        _load_artifacts(session),
        document,
        layout,
        clarifications=clarifications,
        probes=probes,
        turns=turns,
    )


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


async def _build_response(
    db: AsyncSession,
    session: InterviewSession,
    artifacts: SnapshotArtifacts,
    document: GraphDocument,
    layout: GraphLayout,
    *,
    gates: GateSummary | None = None,
) -> SessionResponse:
    gate_summary = gates or evaluate_gates(artifacts, document)
    clarifications, probes, turns = await _load_history(db, session.id)
    content, semantic = _session_hashes(
        session,
        artifacts,
        document,
        layout,
        clarifications,
        probes,
        turns,
    )
    return SessionResponse(
        id=session.id,
        problem_id=session.problem_id,
        current_phase=session.current_phase,
        unlocked_phase=unlocked_phase(gate_summary),
        revision=session.revision,
        versions=_versions(session),
        artifacts=artifacts,
        graph_document=document,
        graph_layout=layout,
        content_hash=content,
        semantic_content_hash=semantic,
        gates=gate_summary,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def _build_summary(
    session: InterviewSession,
    artifacts: SnapshotArtifacts,
    document: GraphDocument,
) -> SessionSummary:
    gates = evaluate_gates(artifacts, document)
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

    artifacts = SnapshotArtifacts()
    document = GraphDocument()
    layout = GraphLayout()
    document_json, layout_json = _dump_graph(document, layout)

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
        artifacts_json=_dump_artifacts(artifacts),
        graph_document_json=document_json,
        graph_layout_json=layout_json,
        created_at=now,
        updated_at=now,
    )
    db.add(session)
    await db.flush()

    response = await _build_response(db, session, artifacts, document, layout)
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
        _build_summary(session, _load_artifacts(session), _load_graph(session)[0])
        for session in result.all()
    ]


async def get_session(db: AsyncSession, session_id: str) -> SessionResponse:
    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise SessionNotFoundError(session_id)
    document, layout = _load_graph(session)
    return await _build_response(db, session, _load_artifacts(session), document, layout)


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

    document, layout = _load_graph(session)

    now = utcnow()
    session.artifacts_json = _dump_artifacts(request.artifacts)
    session.revision += 1
    session.updated_at = now
    await db.flush()

    response = await _build_response(db, session, request.artifacts, document, layout)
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
    document, layout = _load_graph(session)
    gates = evaluate_gates(artifacts, document)
    if request.phase > session.current_phase and request.phase > unlocked_phase(gates):
        raise PhaseBlockedError(request.phase, gates)

    now = utcnow()
    session.current_phase = request.phase
    session.revision += 1
    session.updated_at = now
    await db.flush()

    response = await _build_response(db, session, artifacts, document, layout, gates=gates)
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


async def save_graph(
    db: AsyncSession,
    session_id: str,
    request: SaveGraphRequest,
    idempotency_key: str | None = None,
) -> tuple[SessionResponse, int]:
    """Persist a canonical graph draft and its separate layout.

    A layout-only save leaves the semantic content unchanged, so its semantic
    hash is identical to the previous draft's. The caller may supply
    ``expected_revision`` to detect a lost update; the response always reports
    the current revision.
    """

    request_hash = _request_hash(request.model_dump(mode="json"))
    replay = await _check_idempotency(db, idempotency_key, GRAPH_OPERATION, request_hash)
    if replay is not None:
        return _replay_response(replay[1]), replay[0]

    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    if request.expected_revision is not None and session.revision != request.expected_revision:
        raise RevisionConflictError(request.expected_revision, session.revision)

    size = graph_payload_size(request.document, request.layout)
    if size > MAX_GRAPH_PAYLOAD_BYTES:
        raise GraphTooLargeError(size, MAX_GRAPH_PAYLOAD_BYTES)

    issues = save_validation_errors(request.document, request.layout)
    if issues:
        raise InvalidGraphError(issues)

    artifacts = _load_artifacts(session)
    document_json, layout_json = _dump_graph(request.document, request.layout)

    now = utcnow()
    session.graph_document_json = document_json
    session.graph_layout_json = layout_json
    session.revision += 1
    session.updated_at = now
    await db.flush()

    response = await _build_response(db, session, artifacts, request.document, request.layout)
    _add_idempotency(
        db,
        idempotency_key,
        GRAPH_OPERATION,
        request_hash,
        200,
        _response_json(response),
        now,
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        status_code, body = await _replay_after_race(
            db, exc, idempotency_key, GRAPH_OPERATION, request_hash
        )
        return _replay_response(body), status_code

    return response, 200

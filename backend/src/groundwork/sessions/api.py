"""Session lifecycle and Phase 1-2 artifact routes (spec §4, §5.1-5.2, §9).

Saves replace the whole current artifact set so autosave is a simple idempotent
PUT. A caller may send ``Idempotency-Key`` to make a retry return the original
response, and ``expected_revision`` to detect a lost update.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from groundwork.api.deps import get_db
from groundwork.catalog import UnknownProblemError
from groundwork.graph import GraphTooLargeError, InvalidGraphError

from .gates import GateSummary
from .schemas import (
    CreateSessionRequest,
    PhaseUpdateRequest,
    SaveArtifactsRequest,
    SaveGraphRequest,
    SessionResponse,
    SessionSummary,
)
from .service import (
    IdempotencyConflictError,
    PhaseBlockedError,
    PhaseNotAvailableError,
    RevisionConflictError,
    SessionNotFoundError,
    create_session,
    get_session,
    list_sessions,
    save_artifacts,
    save_graph,
    update_phase,
)
from .validation import ArtifactValidationError

router = APIRouter(prefix="/api/sessions", tags=["sessions"])

IdempotencyKey = Annotated[
    str | None,
    Header(alias="Idempotency-Key", max_length=255),
]


def _detail(code: str, message: str, **extra: object) -> dict[str, object]:
    return {"code": code, "message": message, **extra}


def _key(value: str | None) -> str | None:
    return value or None


def _session_not_found(error: SessionNotFoundError) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=_detail(
            "session.not_found", f"session {error.session_id!r} does not exist"
        ),
    )


def _revision_conflict(error: RevisionConflictError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "session.revision_conflict",
            f"expected revision {error.expected}, but the current revision is "
            f"{error.current}",
            current_revision=error.current,
        ),
    )


def _idempotency_conflict(error: IdempotencyConflictError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "session.idempotency_conflict",
            f"idempotency key {error.key!r} was already used for a different request",
        ),
    )


def _phase_blocked(error: PhaseBlockedError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "session.phase_blocked",
            f"phase {error.phase} is blocked by incomplete earlier phases",
            gates=error.gates.model_dump(mode="json"),
        ),
    )


def _phase_unavailable(error: PhaseNotAvailableError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "session.phase_not_available",
            f"phase {error.phase} is not available in this milestone",
        ),
    )


def _invalid_artifacts(error: ArtifactValidationError) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail=_detail(
            "session.invalid_artifacts",
            "the artifact set has invalid references",
            issues=[issue.model_dump(mode="json") for issue in error.issues],
        ),
    )


def _invalid_graph(error: InvalidGraphError) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail=_detail(
            "session.invalid_graph",
            "the graph draft is structurally invalid",
            issues=[
                {
                    "code": issue.code,
                    "message": issue.message,
                    "artifact_id": issue.artifact_id,
                }
                for issue in error.issues
            ],
        ),
    )


def _graph_too_large(error: GraphTooLargeError) -> HTTPException:
    return HTTPException(
        status_code=413,
        detail=_detail(
            "session.graph_too_large",
            f"the graph draft is {error.size} bytes; the limit is {error.limit} bytes",
            limit_bytes=error.limit,
        ),
    )


@router.post("", response_model=SessionResponse, status_code=201)
async def create(
    request: CreateSessionRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: IdempotencyKey = None,
) -> SessionResponse:
    try:
        response, _status = await create_session(db, request, _key(idempotency_key))
    except UnknownProblemError as error:
        raise HTTPException(
            status_code=404,
            detail=_detail(
                "catalog.problem_not_found",
                f"unknown problem {error.problem_id!r}",
            ),
        ) from error
    except IdempotencyConflictError as error:
        raise _idempotency_conflict(error) from error
    return response


@router.get("", response_model=list[SessionSummary])
async def index(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SessionSummary]:
    return await list_sessions(db)


@router.get("/{session_id}", response_model=SessionResponse)
async def show(
    session_id: str, db: Annotated[AsyncSession, Depends(get_db)]
) -> SessionResponse:
    try:
        return await get_session(db, session_id)
    except SessionNotFoundError as error:
        raise _session_not_found(error) from error


@router.get("/{session_id}/gates", response_model=GateSummary)
async def gates(
    session_id: str, db: Annotated[AsyncSession, Depends(get_db)]
) -> GateSummary:
    try:
        response = await get_session(db, session_id)
    except SessionNotFoundError as error:
        raise _session_not_found(error) from error
    return response.gates


@router.put("/{session_id}/artifacts", response_model=SessionResponse)
async def save(
    session_id: str,
    request: SaveArtifactsRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: IdempotencyKey = None,
) -> SessionResponse:
    try:
        response, _status = await save_artifacts(
            db, session_id, request, _key(idempotency_key)
        )
    except SessionNotFoundError as error:
        raise _session_not_found(error) from error
    except RevisionConflictError as error:
        raise _revision_conflict(error) from error
    except IdempotencyConflictError as error:
        raise _idempotency_conflict(error) from error
    except ArtifactValidationError as error:
        raise _invalid_artifacts(error) from error
    return response


@router.put("/{session_id}/graph", response_model=SessionResponse)
async def save_graph_route(
    session_id: str,
    request: SaveGraphRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: IdempotencyKey = None,
) -> SessionResponse:
    try:
        response, _status = await save_graph(
            db, session_id, request, _key(idempotency_key)
        )
    except SessionNotFoundError as error:
        raise _session_not_found(error) from error
    except RevisionConflictError as error:
        raise _revision_conflict(error) from error
    except IdempotencyConflictError as error:
        raise _idempotency_conflict(error) from error
    except InvalidGraphError as error:
        raise _invalid_graph(error) from error
    except GraphTooLargeError as error:
        raise _graph_too_large(error) from error
    return response


@router.patch("/{session_id}/phase", response_model=SessionResponse)
async def change_phase(
    session_id: str,
    request: PhaseUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: IdempotencyKey = None,
) -> SessionResponse:
    try:
        response, _status = await update_phase(
            db, session_id, request, _key(idempotency_key)
        )
    except SessionNotFoundError as error:
        raise _session_not_found(error) from error
    except RevisionConflictError as error:
        raise _revision_conflict(error) from error
    except IdempotencyConflictError as error:
        raise _idempotency_conflict(error) from error
    except PhaseBlockedError as error:
        raise _phase_blocked(error) from error
    except PhaseNotAvailableError as error:
        raise _phase_unavailable(error) from error
    return response

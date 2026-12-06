"""Deep Dive routes (spec §5.6, §5.7, §8.1-§8.2, §10.3-§10.5).

Exact route names are an API-design choice (spec §8.2). The operations are
domain actions, never raw provider shapes:

* ``GET  .../deep-dive`` — current workflow state, probes, and conversation.
* ``GET  .../deep-dive/probes/{probe_id}`` — read-only revisit of one probe.
* ``POST .../deep-dive/probes`` — start or generate the next primary probe.
* ``POST .../deep-dive/turns`` — submit a candidate response; may add a
  follow-up or close the probe.
* ``POST .../deep-dive/probes/{probe_id}/skip`` — skip the active probe.
* ``POST .../deep-dive/finish`` — finish Deep Dives early.

Every POST accepts ``Idempotency-Key`` so a browser retry does not create a
duplicate probe or candidate message.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from groundwork.api.deps import get_db, get_deep_dive_service

from .errors import (
    DeepDiveBudgetExhaustedError,
    DeepDiveIdempotencyConflictError,
    DeepDiveInvalidStateError,
    DeepDiveNotConfiguredError,
    DeepDiveProbeNotFoundError,
    DeepDiveProfileMismatchError,
    DeepDiveProviderError,
    DeepDiveSessionNotFoundError,
    DeepDiveValidationError,
)
from .schemas import (
    DeepDiveStateResponse,
    ProbeDetailResponse,
    SubmitTurnRequest,
)
from .service import DeepDiveService

router = APIRouter(prefix="/api/sessions", tags=["deep-dives"])

IdempotencyKey = Annotated[
    str | None,
    Header(alias="Idempotency-Key", max_length=255),
]


def _detail(code: str, message: str, **extra: object) -> dict[str, object]:
    return {"code": code, "message": message, **extra}


def _session_not_found(error: DeepDiveSessionNotFoundError) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=_detail(
            "session.not_found", f"session {error.session_id!r} does not exist"
        ),
    )


def _probe_not_found(error: DeepDiveProbeNotFoundError) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=_detail(
            "deep_dive.probe_not_found",
            f"probe {error.probe_id!r} does not exist in this session",
        ),
    )


def _invalid_state(error: DeepDiveInvalidStateError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(error.code, str(error)),
    )


def _budget_exhausted(error: DeepDiveBudgetExhaustedError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "deep_dive.budget_exhausted",
            str(error),
            budget=error.budget,
        ),
    )


def _idempotency_conflict(error: DeepDiveIdempotencyConflictError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "deep_dive.idempotency_conflict",
            f"idempotency key {error.key!r} was already used for a different request",
        ),
    )


def _profile_mismatch(error: DeepDiveProfileMismatchError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "deep_dive.profile_version_mismatch",
            "the session's pinned profile version is not available in this build",
            profile_id=error.profile_id,
        ),
    )


def _not_configured(error: DeepDiveNotConfiguredError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "deep_dive.not_configured",
            "No interviewer provider is configured. Store a key and select a "
            "provider and model with the settings CLI.",
        ),
    )


def _provider_failed(error: DeepDiveProviderError) -> HTTPException:
    return HTTPException(
        status_code=502,
        detail=_detail(
            "deep_dive.provider_failed",
            error.public_message,
            category=error.category.value,
        ),
    )


def _validation_failed(error: DeepDiveValidationError) -> HTTPException:
    return HTTPException(
        status_code=502,
        detail=_detail(
            "deep_dive.validation_failed",
            "The interviewer returned output that failed deterministic validation. "
            "Retry the request.",
            operation=error.operation,
            rule_ids=list(error.rule_ids),
        ),
    )


_MAPPERS = (
    (DeepDiveSessionNotFoundError, _session_not_found),
    (DeepDiveProbeNotFoundError, _probe_not_found),
    (DeepDiveInvalidStateError, _invalid_state),
    (DeepDiveBudgetExhaustedError, _budget_exhausted),
    (DeepDiveIdempotencyConflictError, _idempotency_conflict),
    (DeepDiveProfileMismatchError, _profile_mismatch),
    (DeepDiveNotConfiguredError, _not_configured),
    (DeepDiveProviderError, _provider_failed),
    (DeepDiveValidationError, _validation_failed),
)


def _http_exception(error: Exception) -> HTTPException:
    for error_type, mapper in _MAPPERS:
        if isinstance(error, error_type):
            return mapper(error)  # type: ignore[arg-type]
    raise error


@router.get("/{session_id}/deep-dive", response_model=DeepDiveStateResponse)
async def get_deep_dive(
    session_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[DeepDiveService, Depends(get_deep_dive_service)],
) -> DeepDiveStateResponse:
    try:
        return await service.state(db, session_id)
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error


@router.get(
    "/{session_id}/deep-dive/probes/{probe_id}",
    response_model=ProbeDetailResponse,
)
async def get_probe(
    session_id: str,
    probe_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[DeepDiveService, Depends(get_deep_dive_service)],
) -> ProbeDetailResponse:
    try:
        return await service.probe_detail(db, session_id, probe_id)
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error


@router.post(
    "/{session_id}/deep-dive/probes",
    response_model=DeepDiveStateResponse,
    status_code=201,
)
async def generate_probe(
    session_id: str,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[DeepDiveService, Depends(get_deep_dive_service)],
    idempotency_key: IdempotencyKey = None,
) -> DeepDiveStateResponse:
    try:
        state, status = await service.generate_probe(
            db, session_id, idempotency_key or None
        )
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error
    response.status_code = status
    return state


@router.post(
    "/{session_id}/deep-dive/turns",
    response_model=DeepDiveStateResponse,
    status_code=201,
)
async def submit_turn(
    session_id: str,
    request: SubmitTurnRequest,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[DeepDiveService, Depends(get_deep_dive_service)],
    idempotency_key: IdempotencyKey = None,
) -> DeepDiveStateResponse:
    try:
        state, status = await service.submit_turn(
            db,
            session_id,
            request.probe_id,
            request.content,
            idempotency_key or None,
        )
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error
    response.status_code = status
    return state


@router.post(
    "/{session_id}/deep-dive/probes/{probe_id}/skip",
    response_model=DeepDiveStateResponse,
)
async def skip_probe(
    session_id: str,
    probe_id: str,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[DeepDiveService, Depends(get_deep_dive_service)],
    idempotency_key: IdempotencyKey = None,
) -> DeepDiveStateResponse:
    try:
        state, status = await service.skip_probe(
            db, session_id, probe_id, idempotency_key or None
        )
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error
    response.status_code = status
    return state


@router.post(
    "/{session_id}/deep-dive/finish",
    response_model=DeepDiveStateResponse,
)
async def finish(
    session_id: str,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[DeepDiveService, Depends(get_deep_dive_service)],
    idempotency_key: IdempotencyKey = None,
) -> DeepDiveStateResponse:
    try:
        state, status = await service.finish(
            db, session_id, idempotency_key or None
        )
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error
    response.status_code = status
    return state

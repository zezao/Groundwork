"""Phase 1 clarification routes (spec §4, §8.2, §10.2).

One request asks one question. The backend enforces the five-question budget,
validates the answer against the pinned profile's answerable facts, and returns
the persisted exchange plus the remaining budget. A retry with the same
``Idempotency-Key`` returns the original answer without a second provider call.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from groundwork.api.deps import get_db, get_interview_service

from .errors import (
    ClarificationIdempotencyConflictError,
    ClarificationLimitReachedError,
    ClarificationNotConfiguredError,
    ClarificationProfileMismatchError,
    ClarificationProviderError,
    ClarificationSessionNotFoundError,
)
from .schemas import (
    ClarificationAnswerResponse,
    ClarificationHistoryResponse,
    ClarificationRequest,
)
from .service import InterviewService

router = APIRouter(prefix="/api/sessions", tags=["clarifications"])

IdempotencyKey = Annotated[
    str | None,
    Header(alias="Idempotency-Key", max_length=255),
]


def _detail(code: str, message: str, **extra: object) -> dict[str, object]:
    return {"code": code, "message": message, **extra}


def _session_not_found(error: ClarificationSessionNotFoundError) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=_detail(
            "session.not_found", f"session {error.session_id!r} does not exist"
        ),
    )


def _limit_reached(error: ClarificationLimitReachedError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "clarification.limit_reached",
            f"the clarification budget of {error.limit} questions is exhausted",
            limit=error.limit,
        ),
    )


def _idempotency_conflict(
    error: ClarificationIdempotencyConflictError,
) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "clarification.idempotency_conflict",
            f"idempotency key {error.key!r} was already used for a different request",
        ),
    )


def _profile_mismatch(error: ClarificationProfileMismatchError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "clarification.profile_version_mismatch",
            "the session's pinned problem version is not available in the catalog",
            problem_id=error.problem_id,
        ),
    )


def _not_configured(error: ClarificationNotConfiguredError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "clarification.not_configured",
            "No interviewer provider is configured. Store a key and select a "
            "provider and model with the settings CLI.",
        ),
    )


def _provider_failed(error: ClarificationProviderError) -> HTTPException:
    return HTTPException(
        status_code=502,
        detail=_detail(
            "clarification.provider_failed",
            str(error),
            category=error.category.value,
        ),
    )


@router.post(
    "/{session_id}/clarifications",
    response_model=ClarificationAnswerResponse,
    status_code=201,
)
async def ask_clarification(
    session_id: str,
    request: ClarificationRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[InterviewService, Depends(get_interview_service)],
    idempotency_key: IdempotencyKey = None,
) -> ClarificationAnswerResponse:
    try:
        response, _status = await service.answer_clarification(
            db, session_id, request.question, idempotency_key or None
        )
    except ClarificationSessionNotFoundError as error:
        raise _session_not_found(error) from error
    except ClarificationLimitReachedError as error:
        raise _limit_reached(error) from error
    except ClarificationIdempotencyConflictError as error:
        raise _idempotency_conflict(error) from error
    except ClarificationProfileMismatchError as error:
        raise _profile_mismatch(error) from error
    except ClarificationNotConfiguredError as error:
        raise _not_configured(error) from error
    except ClarificationProviderError as error:
        raise _provider_failed(error) from error
    return response


@router.get(
    "/{session_id}/clarifications",
    response_model=ClarificationHistoryResponse,
)
async def clarification_history(
    session_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[InterviewService, Depends(get_interview_service)],
) -> ClarificationHistoryResponse:
    try:
        return await service.history(db, session_id)
    except ClarificationSessionNotFoundError as error:
        raise _session_not_found(error) from error
    except ClarificationProfileMismatchError as error:
        raise _profile_mismatch(error) from error

"""Submission, revision, and scorecard routes (spec §4, §5.4, §9).

* ``GET  .../submission`` — review the current draft; never writes.
* ``POST .../revisions`` — require explicit confirmation, then create an
  immutable revision and a durable evaluation.
* ``GET  .../revisions`` — list immutable revisions.
* ``GET  .../revisions/{revision_id}`` — one revision and its snapshot.
* ``POST .../revisions/{revision_id}/evaluate`` — re-evaluate an existing
  immutable revision.
* ``GET  .../revisions/{revision_id}/scorecard`` — that revision's scorecard.
* ``GET  .../scorecard`` — the latest scorecard.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from groundwork.api.deps import (
    get_db,
    get_evaluator_preview,
    get_judge_runner,
)

from .errors import (
    ConfirmationRequiredError,
    EvaluationIdempotencyConflictError,
    EvaluationNotCompletedError,
    EvaluationNotConfiguredError,
    EvaluationNotFoundError,
    EvaluationProfileMismatchError,
    EvaluationProviderError,
    EvaluationRevisionConflictError,
    EvaluationSessionNotFoundError,
    EvaluationValidationError,
    RevisionNotFoundError,
)
from .judge import JudgeRunner
from .schemas import (
    CreateRevisionRequest,
    RevisionDetail,
    RevisionSummary,
    ScorecardResponse,
    SubmissionReviewResponse,
)
from .service import (
    EvaluatorPreview,
    create_revision,
    evaluate_revision,
    get_latest_scorecard,
    get_revision,
    get_revision_scorecard,
    list_revisions,
    review_submission,
)

router = APIRouter(prefix="/api/sessions", tags=["evaluation"])

IdempotencyKey = Annotated[
    str | None,
    Header(alias="Idempotency-Key", max_length=255),
]


def _detail(code: str, message: str, **extra: object) -> dict[str, object]:
    return {"code": code, "message": message, **extra}


def _session_not_found(error: EvaluationSessionNotFoundError) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=_detail(
            "session.not_found", f"session {error.session_id!r} does not exist"
        ),
    )


def _revision_not_found(error: RevisionNotFoundError) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=_detail(
            "revision.not_found",
            f"revision {error.revision_id!r} does not exist for this session",
        ),
    )


def _evaluation_not_found(error: EvaluationNotFoundError) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail=_detail(
            "evaluation.not_found",
            "this session has no evaluation yet; submit a revision first",
        ),
    )


def _evaluation_not_completed(
    error: EvaluationNotCompletedError,
) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "evaluation.not_completed",
            f"evaluation {error.evaluation_id!r} is {error.status!r}",
            status=error.status,
        ),
    )


def _confirmation_required(error: ConfirmationRequiredError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "submission.confirmation_required",
            "an explicit confirmation is required before a revision is created",
        ),
    )


def _revision_conflict(error: EvaluationRevisionConflictError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "session.revision_conflict",
            f"expected revision {error.expected}, but the current revision is "
            f"{error.current}",
            current_revision=error.current,
        ),
    )


def _idempotency_conflict(
    error: EvaluationIdempotencyConflictError,
) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "evaluation.idempotency_conflict",
            f"idempotency key {error.key!r} was already used for a different request",
        ),
    )


def _profile_mismatch(error: EvaluationProfileMismatchError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "evaluation.profile_version_mismatch",
            "the session's pinned profile version is not available in this build",
            profile_id=error.problem_id,
        ),
    )


def _not_configured(error: EvaluationNotConfiguredError) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=_detail(
            "evaluation.not_configured",
            "No evaluation provider is configured. Store a key and select a "
            "provider and model with the settings CLI.",
        ),
    )


def _provider_failed(error: EvaluationProviderError) -> HTTPException:
    return HTTPException(
        status_code=502,
        detail=_detail(
            "evaluation.provider_failed",
            error.public_message,
            category=error.category.value,
        ),
    )


def _validation_failed(error: EvaluationValidationError) -> HTTPException:
    return HTTPException(
        status_code=502,
        detail=_detail(
            "evaluation.validation_failed",
            "The judge returned output that failed deterministic validation. "
            "Retry the evaluation.",
            rule_ids=list(error.rule_ids),
        ),
    )


_MAPPERS = (
    (EvaluationSessionNotFoundError, _session_not_found),
    (RevisionNotFoundError, _revision_not_found),
    (EvaluationNotFoundError, _evaluation_not_found),
    (EvaluationNotCompletedError, _evaluation_not_completed),
    (ConfirmationRequiredError, _confirmation_required),
    (EvaluationRevisionConflictError, _revision_conflict),
    (EvaluationIdempotencyConflictError, _idempotency_conflict),
    (EvaluationProfileMismatchError, _profile_mismatch),
    (EvaluationNotConfiguredError, _not_configured),
    (EvaluationProviderError, _provider_failed),
    (EvaluationValidationError, _validation_failed),
)


def _http_exception(error: Exception) -> HTTPException:
    for error_type, mapper in _MAPPERS:
        if isinstance(error, error_type):
            return mapper(error)  # type: ignore[arg-type]
    raise error


@router.get(
    "/{session_id}/submission",
    response_model=SubmissionReviewResponse,
)
async def submission_review(
    session_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    preview: Annotated[EvaluatorPreview, Depends(get_evaluator_preview)],
) -> SubmissionReviewResponse:
    try:
        return await review_submission(db, session_id, preview)
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error


@router.post(
    "/{session_id}/revisions",
    response_model=ScorecardResponse,
    status_code=201,
)
async def submit_revision(
    session_id: str,
    request: CreateRevisionRequest,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    runner: Annotated[JudgeRunner, Depends(get_judge_runner)],
    idempotency_key: IdempotencyKey = None,
) -> ScorecardResponse:
    try:
        scorecard, status = await create_revision(
            db, session_id, request, idempotency_key or None, runner=runner
        )
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error
    response.status_code = status
    return scorecard


@router.get(
    "/{session_id}/revisions",
    response_model=list[RevisionSummary],
)
async def revisions(
    session_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[RevisionSummary]:
    try:
        return await list_revisions(db, session_id)
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error


@router.get(
    "/{session_id}/revisions/{revision_id}",
    response_model=RevisionDetail,
)
async def revision_detail(
    session_id: str,
    revision_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RevisionDetail:
    try:
        return await get_revision(db, session_id, revision_id)
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error


@router.post(
    "/{session_id}/revisions/{revision_id}/evaluate",
    response_model=ScorecardResponse,
    status_code=201,
)
async def reevaluate_revision(
    session_id: str,
    revision_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    runner: Annotated[JudgeRunner, Depends(get_judge_runner)],
) -> ScorecardResponse:
    try:
        return await evaluate_revision(db, session_id, revision_id, runner=runner)
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error


@router.get(
    "/{session_id}/revisions/{revision_id}/scorecard",
    response_model=ScorecardResponse,
)
async def revision_scorecard(
    session_id: str,
    revision_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ScorecardResponse:
    try:
        return await get_revision_scorecard(db, session_id, revision_id)
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error


@router.get(
    "/{session_id}/scorecard",
    response_model=ScorecardResponse,
)
async def latest_scorecard(
    session_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ScorecardResponse:
    try:
        return await get_latest_scorecard(db, session_id)
    except Exception as error:  # noqa: BLE001 - mapped below
        raise _http_exception(error) from error

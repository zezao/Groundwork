"""Submission, immutable revisions, and the real judge evaluation runner (spec §4, §5.4, §9).

The flow is deliberately explicit:

* ``review_submission`` summarizes the draft and never writes.
* ``create_revision`` requires ``confirmed=True``, snapshots the *whole* current
  draft transactionally, stores both hashes, and records a durable evaluation.
* The evaluation runner computes static findings from the immutable revision and
  runs the configured judge model over it. The backend merges findings into
  the stored result; they are never model-authored criteria.
* Staleness compares the evaluated ``semantic_content_hash`` with the current
  draft's semantic hash. Presentation-only edits never stale a scorecard.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from groundwork.calibration.registry import resolve_calibration_status
from groundwork.catalog import (
    UnknownInterviewerProfileError,
    UnknownPinnedProblemError,
    get_interviewer_profile,
    get_problem_for_pins,
)
from groundwork.catalog.interviewer import InterviewerProfile
from groundwork.catalog.profile import ProblemProfile
from groundwork.contracts import (
    ProbeStatus,
    RevisionSnapshot,
    StaticFinding,
    TurnRole,
    check_evidence,
    content_hash,
    design_context_fingerprint,
    semantic_content_hash,
)
from groundwork.contracts.hashing import canonical_json, sha256_hex
from groundwork.contracts.version import (
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    EXCERPT_NORMALIZATION_VERSION,
    GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
)
from groundwork.evaluation.errors import (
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
from groundwork.evaluation.judge import (
    EVALUATION_SCHEMA_VERSION,
    JudgeRunner,
    build_projection,
)
from groundwork.evaluation.prompt import JUDGE_PROMPT_VERSION
from groundwork.evaluation.schemas import (
    CreateRevisionRequest,
    DimensionSummary,
    EvaluatorInfo,
    RevisionDetail,
    RevisionSummary,
    ScorecardCriterion,
    ScorecardEvidence,
    ScorecardResponse,
    SubmissionArtifactSection,
    SubmissionDisclosure,
    SubmissionReviewResponse,
)
from groundwork.evaluation.static_findings import (
    CHECK_KIND_SET_VERSION,
    compute_static_findings,
)
from groundwork.models import (
    EvaluationRecord,
    IdempotencyRecord,
    InterviewRevision,
    InterviewSession,
    utcnow,
)
from groundwork.sessions.service import build_current_snapshot

CREATE_REVISION_OPERATION = "evaluation.create_revision"
PENDING_STATUS = 0

DIMENSIONS = (
    "Scoping & NFRs",
    "Data Model & APIs",
    "Architecture, Deep Dives & Trade-offs",
)

_UNVERIFIED_NOTICE = (
    "This model has not been checked against Groundwork's calibration set. Treat "
    "the scorecard as indicative."
)
_VERIFIED_NOTICE = (
    "This evaluator combination met Groundwork's calibration gates on a small "
    "fixture set. That is not a claim of general accuracy."
)
_NOT_CONFIGURED_NOTICE = (
    "No evaluation provider and model are configured yet. Store a provider key "
    "and select a model before submitting for evaluation."
)


@dataclass(frozen=True)
class EvaluatorPreview:
    """What the submission review shows before an evaluation is run.

    It is built from non-secret settings only, so reviewing a submission never
    loads a credential. The actual provider, model, and capability tier are
    recorded from the operation metadata when the evaluation runs.
    """

    evaluator: EvaluatorInfo
    disclosure: SubmissionDisclosure


def build_evaluator_preview(
    *,
    provider_id: str | None,
    model: str | None,
    capability_tier: str | None,
    base_url: str | None,
) -> EvaluatorPreview:
    if not provider_id or not model:
        return _unconfigured_preview()
    host = urlparse(base_url).hostname if base_url else None
    return EvaluatorPreview(
        evaluator=EvaluatorInfo(
            kind="model",
            label=f"{provider_id}/{model}",
            provider=provider_id,
            model=model,
            capability_tier=capability_tier or "unknown",
            calibration_status="unverified",
            verified=False,
            is_mock=False,
            notice=_UNVERIFIED_NOTICE,
        ),
        disclosure=SubmissionDisclosure(
            external_request=True, provider_host=host
        ),
    )


def _unconfigured_preview() -> EvaluatorPreview:
    return EvaluatorPreview(
        evaluator=EvaluatorInfo(
            kind="model",
            label="Model evaluator (not configured)",
            provider="",
            model="",
            capability_tier="unknown",
            calibration_status="unverified",
            verified=False,
            is_mock=False,
            notice=_NOT_CONFIGURED_NOTICE,
        ),
        disclosure=SubmissionDisclosure(external_request=False, provider_host=None),
    )


def _resolve_preview_status(
    preview: EvaluatorPreview, profile: ProblemProfile
) -> EvaluatorPreview:
    """Resolve the pre-submission label from the verified-model registry.

    The judge has not run yet, but the configured (provider, model, judge
    prompt, rubric) combination is already known. Resolving the label here keeps
    the review's verified/unverified badge consistent with the scorecard that
    follows the same combination (spec §10.11).
    """

    evaluator = preview.evaluator
    if not evaluator.provider or not evaluator.model:
        return preview
    status = resolve_calibration_status(
        provider=evaluator.provider,
        model=evaluator.model,
        judge_prompt_version=JUDGE_PROMPT_VERSION,
        rubric_id=profile.rubric_id,
        rubric_version=profile.rubric_version,
    )
    verified = status == "verified"
    return EvaluatorPreview(
        evaluator=evaluator.model_copy(
            update={
                "calibration_status": "verified" if verified else "unverified",
                "verified": verified,
                "notice": _VERIFIED_NOTICE if verified else _UNVERIFIED_NOTICE,
            }
        ),
        disclosure=preview.disclosure,
    )


# -- submission review ---------------------------------------------------


async def review_submission(
    db: AsyncSession,
    session_id: str,
    preview: EvaluatorPreview | None = None,
) -> SubmissionReviewResponse:
    session = await _load_session(db, session_id)
    profile = _profile_for(session)
    interviewer = _interviewer_for(session)
    snapshot = await build_current_snapshot(db, session)
    sections, missing = _artifact_sections(snapshot)
    deep_dive_status, deep_dive_detail = _deep_dive_coverage(snapshot, interviewer)
    if deep_dive_status != "complete":
        missing.append(f"Deep Dives: {deep_dive_detail}.")
    resolved = _resolve_preview_status(
        preview or _unconfigured_preview(), profile
    )
    return SubmissionReviewResponse(
        session_id=session.id,
        problem_id=session.problem_id,
        title=profile.title,
        current_revision=session.revision,
        next_revision=await _next_revision_number(db, session.id),
        current_semantic_content_hash=semantic_content_hash(snapshot),
        artifact_sections=sections,
        deep_dive_status=deep_dive_status,
        deep_dive_detail=deep_dive_detail,
        missing_or_partial=missing,
        can_submit=True,
        confirmation_required=True,
        evaluator=resolved.evaluator,
        disclosure=resolved.disclosure,
    )


def _artifact_sections(
    snapshot: RevisionSnapshot,
) -> tuple[list[SubmissionArtifactSection], list[str]]:
    artifacts = snapshot.artifacts
    graph = snapshot.graph_document
    missing: list[str] = []

    def section(key: str, title: str, count: int, detail: str) -> SubmissionArtifactSection:
        status = "included" if count else "skipped"
        if not count:
            missing.append(f"{title} were skipped.")
        return SubmissionArtifactSection(
            key=key, title=title, status=status, count=count, detail=detail
        )

    requirements = len(artifacts.functional_requirements)
    nfrs = len(artifacts.non_functional_requirements)
    assumptions = len(artifacts.assumptions)
    estimates = len(artifacts.estimates)
    entities = len(artifacts.entities)
    operations = len(artifacts.api_operations)
    nodes = len(graph.nodes)
    edges = len(graph.edges)

    sections = [
        section("requirements", "Requirements", requirements, f"{requirements} items"),
        section("nfrs", "NFRs", nfrs, f"{nfrs} targets"),
        section("assumptions", "Assumptions", assumptions, f"{assumptions} notes"),
        section("estimates", "Estimates", estimates, f"{estimates} entries"),
        section("entities", "Entities", entities, f"{entities} tables"),
        section("api", "API", operations, f"{operations} endpoints"),
        section(
            "architecture",
            "Architecture",
            nodes,
            f"{nodes} nodes · {edges} edges",
        ),
    ]
    return sections, missing


def _deep_dive_coverage(
    snapshot: RevisionSnapshot, interviewer: InterviewerProfile
) -> tuple[str, str]:
    probes = snapshot.deep_dive_probes
    total = max(interviewer.max_primary_probes, len(probes))
    if not probes:
        return "not_started", f"0 of {total} probes explored"
    answered = {
        turn.probe_id
        for turn in snapshot.deep_dive_turns
        if turn.role is TurnRole.CANDIDATE
    }
    explored = sum(
        1
        for probe in probes
        if probe.status in {ProbeStatus.COMPLETED, ProbeStatus.SKIPPED}
        or probe.probe_id in answered
    )
    detail = f"{explored} of {total} probes explored"
    if explored >= total:
        return "complete", detail
    return "partial", detail


# -- revision creation and evaluation ------------------------------------


async def create_revision(
    db: AsyncSession,
    session_id: str,
    request: CreateRevisionRequest,
    idempotency_key: str | None = None,
    *,
    runner: JudgeRunner,
) -> tuple[ScorecardResponse, int]:
    request_hash = _request_hash(
        {"session_id": session_id, **request.model_dump(mode="json")}
    )
    replay = await _check_idempotency(
        db, idempotency_key, CREATE_REVISION_OPERATION, request_hash
    )
    if replay is not None:
        status_code, body = replay
        if status_code != PENDING_STATUS:
            return _replay_scorecard(body), status_code
        evaluation_id = _pending_evaluation_id(body)
        if evaluation_id is None:
            raise EvaluationIdempotencyConflictError(idempotency_key or "")
        await _run_evaluation(db, evaluation_id, runner)
        return await _scorecard_for_evaluation(db, session_id, evaluation_id), 201

    if not request.confirmed:
        raise ConfirmationRequiredError()

    session = await _load_session(db, session_id)
    if (
        request.expected_revision is not None
        and session.revision != request.expected_revision
    ):
        raise EvaluationRevisionConflictError(
            request.expected_revision, session.revision
        )

    _profile_for(session)
    snapshot = await build_current_snapshot(db, session)
    revision = _new_revision(session, snapshot)
    await _assign_revision_number(db, revision)
    evaluation = _new_evaluation(session, revision)
    # Flush the revision first: SQLAlchemy orders writes by mapper relationship,
    # not by a bare foreign key, so the evaluation insert must not race it.
    db.add(revision)
    await db.flush()
    db.add(evaluation)
    await db.flush()

    if idempotency_key:
        _add_idempotency(
            db,
            idempotency_key,
            CREATE_REVISION_OPERATION,
            request_hash,
            PENDING_STATUS,
            json.dumps(
                {
                    "revision_id": revision.revision_id,
                    "evaluation_id": evaluation.evaluation_id,
                },
                sort_keys=True,
                separators=(",", ":"),
            ),
            utcnow(),
        )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        replay = await _check_idempotency(
            db, idempotency_key, CREATE_REVISION_OPERATION, request_hash
        )
        if replay is None or replay[0] == PENDING_STATUS:
            raise
        return _replay_scorecard(replay[1]), replay[0]

    await _run_evaluation(db, evaluation.evaluation_id, runner)
    scorecard = await _scorecard_for_evaluation(
        db, session_id, evaluation.evaluation_id
    )
    if idempotency_key:
        record = await db.get(IdempotencyRecord, idempotency_key)
        if record is not None:
            record.status_code = 201
            record.response_json = _dump(scorecard)
            await db.commit()
    return scorecard, 201


async def evaluate_revision(
    db: AsyncSession,
    session_id: str,
    revision_id: str,
    *,
    runner: JudgeRunner,
) -> ScorecardResponse:
    """Run a new evaluation against an existing immutable revision."""

    session = await _load_session(db, session_id)
    revision = await _load_revision(db, session_id, revision_id)
    profile = _profile_for(session)
    evaluation = _new_evaluation(session, revision, profile=profile)
    db.add(evaluation)
    await db.commit()
    await _run_evaluation(db, evaluation.evaluation_id, runner)
    return await _scorecard_for_evaluation(db, session_id, evaluation.evaluation_id)


def _new_revision(
    session: InterviewSession, snapshot: RevisionSnapshot
) -> InterviewRevision:
    projection = build_projection(snapshot)
    return InterviewRevision(
        revision_id=uuid.uuid4().hex,
        session_id=session.id,
        revision_number=0,
        snapshot_json=_dump(snapshot),
        content_hash=content_hash(snapshot),
        semantic_content_hash=semantic_content_hash(snapshot),
        versions_json=_dump(snapshot.versions),
        graph_context_projection_schema_version=(
            GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION
        ),
        design_context_projection_schema_version=(
            DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION
        ),
        excerpt_normalization_version=EXCERPT_NORMALIZATION_VERSION,
        design_context_fingerprint=design_context_fingerprint(projection),
        created_at=utcnow(),
    )


async def _assign_revision_number(
    db: AsyncSession, revision: InterviewRevision
) -> None:
    revision.revision_number = await _next_revision_number(db, revision.session_id)


async def _next_revision_number(db: AsyncSession, session_id: str) -> int:
    current = await db.scalar(
        select(func.max(InterviewRevision.revision_number)).where(
            InterviewRevision.session_id == session_id
        )
    )
    return int(current or 0) + 1


def _new_evaluation(
    session: InterviewSession,
    revision: InterviewRevision,
    *,
    profile: ProblemProfile | None = None,
) -> EvaluationRecord:
    resolved = profile or _profile_for(session)
    now = utcnow()
    return EvaluationRecord(
        evaluation_id=uuid.uuid4().hex,
        revision_id=revision.revision_id,
        session_id=session.id,
        # Resolved from the operation metadata when the judge call succeeds. The
        # placeholders keep the row valid if the call fails before resolution.
        provider="",
        model="",
        capability_tier="unknown",
        calibration_status="unverified",
        evaluator_kind="model",
        evaluator_label="Model evaluator",
        is_mock=False,
        semantic_content_hash=revision.semantic_content_hash,
        rubric_id=resolved.rubric_id,
        rubric_version=resolved.rubric_version,
        judge_prompt_version=JUDGE_PROMPT_VERSION,
        evaluation_schema_version=EVALUATION_SCHEMA_VERSION,
        graph_schema_version=revision_graph_schema_version(revision),
        graph_context_projection_schema_version=(
            revision.graph_context_projection_schema_version
        ),
        design_context_projection_schema_version=(
            revision.design_context_projection_schema_version
        ),
        excerpt_normalization_version=revision.excerpt_normalization_version,
        design_context_fingerprint=revision.design_context_fingerprint,
        check_kind_set_version=CHECK_KIND_SET_VERSION,
        status="running",
        created_at=now,
    )


def revision_graph_schema_version(revision: InterviewRevision) -> int:
    snapshot = RevisionSnapshot.model_validate_json(revision.snapshot_json)
    return snapshot.graph_document.schema_version


async def _run_evaluation(
    db: AsyncSession, evaluation_id: str, runner: JudgeRunner
) -> EvaluationRecord:
    evaluation = await db.get(EvaluationRecord, evaluation_id)
    if evaluation is None:
        raise EvaluationNotFoundError(evaluation_id)
    if evaluation.status == "completed":
        return evaluation
    revision = await db.get(InterviewRevision, evaluation.revision_id)
    if revision is None:
        raise RevisionNotFoundError(evaluation.revision_id)
    session = await _load_session(db, evaluation.session_id)
    profile = _profile_for(session)
    snapshot = RevisionSnapshot.model_validate_json(revision.snapshot_json)
    projection = build_projection(snapshot)
    findings = compute_static_findings(snapshot)

    # End the read transaction before the provider call (spec §8.4). The values
    # the judge needs are immutable copies, so a rollback cannot corrupt them.
    await db.rollback()
    try:
        run = await runner.evaluate(
            snapshot=snapshot,
            projection=projection,
            profile=profile,
            findings=findings,
            check_kind_set_version=CHECK_KIND_SET_VERSION,
        )
    except EvaluationNotConfiguredError as exc:
        await _fail_evaluation(
            db, evaluation_id, "evaluation.not_configured", str(exc)
        )
        raise
    except EvaluationProviderError as exc:
        await _fail_evaluation(
            db,
            evaluation_id,
            "evaluation.provider_failed",
            exc.public_message,
            category=exc.category.value,
        )
        raise
    except EvaluationValidationError as exc:
        await _fail_evaluation(
            db,
            evaluation_id,
            "evaluation.validation_failed",
            "The judge returned output that failed tier-1 validation.",
            rule_ids=list(exc.rule_ids),
        )
        raise

    evaluation = await db.get(EvaluationRecord, evaluation_id)
    if evaluation is None:
        raise EvaluationNotFoundError(evaluation_id)
    evaluation.provider = run.metadata.provider_id
    evaluation.model = run.metadata.model
    evaluation.capability_tier = run.metadata.capability_tier.value
    evaluation.evaluator_label = f"{run.metadata.provider_id}/{run.metadata.model}"
    evaluation.is_mock = False
    evaluation.evaluator_kind = "model"
    # Resolve the label from the checked-in registry for this exact
    # (provider, model, judge prompt, rubric) combination (spec §10.11).
    evaluation.calibration_status = resolve_calibration_status(
        provider=run.metadata.provider_id,
        model=run.metadata.model,
        judge_prompt_version=JUDGE_PROMPT_VERSION,
        rubric_id=profile.rubric_id,
        rubric_version=profile.rubric_version,
    )
    evaluation.judge_prompt_version = JUDGE_PROMPT_VERSION
    evaluation.evaluation_schema_version = EVALUATION_SCHEMA_VERSION
    evaluation.check_kind_set_version = CHECK_KIND_SET_VERSION

    criteria = [_stored_criterion(item, projection) for item in run.output.criteria]
    stats = run.evidence_stats
    result = {
        "schema_version": EVALUATION_SCHEMA_VERSION,
        "criteria": criteria,
        "static_findings": [item.model_dump(mode="json") for item in findings],
        "check_kind_set_version": CHECK_KIND_SET_VERSION,
        "evaluator": _evaluator_payload(evaluation),
        "judge_call_structure": run.call_structure.value,
        "judge_calls": run.calls,
        "evidence": {
            "total": stats.total,
            "retained": stats.retained,
            "removed": stats.removed,
            "normalization_rescued": stats.normalization_rescued,
            "repair_attempted": stats.repair_attempted,
            "transport_repair_attempted": run.metadata.repair_attempted,
        },
    }
    evaluation.status = "completed"
    evaluation.result_json = _dump(result)
    evaluation.completed_at = utcnow()
    await db.commit()
    return evaluation


async def _fail_evaluation(
    db: AsyncSession,
    evaluation_id: str,
    code: str,
    message: str,
    **extra: object,
) -> None:
    """Record a sanitized failure on the durable evaluation row (spec §9)."""

    evaluation = await db.get(EvaluationRecord, evaluation_id)
    if evaluation is None:
        return
    evaluation.status = "failed"
    evaluation.error_json = json.dumps(
        {"code": code, "message": message, **extra},
        sort_keys=True,
        separators=(",", ":"),
    )
    await db.commit()


def _stored_criterion(criterion: Any, projection: Any) -> dict[str, Any]:
    """Resolve every evidence item and retain the revision's display text.

    Items that fail anchoring are dropped here, before persistence, so the
    scorecard can never render an unanchored citation (spec §10.10).
    """

    evidence: list[dict[str, Any]] = []
    for item in criterion.evidence:
        check = check_evidence(projection, item)
        if not check.ok or check.display_text is None:
            continue
        evidence.append(
            {
                "reference": item.reference.model_dump(mode="json"),
                "excerpt": item.excerpt,
                "display_text": check.display_text,
            }
        )
    return {
        "criterion_id": criterion.criterion_id,
        "status": criterion.status.value,
        "rationale": criterion.rationale,
        "evidence": evidence,
        "strengths": list(criterion.strengths),
        "gaps": list(criterion.gaps),
        "improvements": list(criterion.improvements),
    }


# -- reads ---------------------------------------------------------------


async def list_revisions(
    db: AsyncSession, session_id: str
) -> list[RevisionSummary]:
    session = await _load_session(db, session_id)
    current_semantic = semantic_content_hash(await build_current_snapshot(db, session))
    rows = await db.scalars(
        select(InterviewRevision)
        .where(InterviewRevision.session_id == session_id)
        .order_by(InterviewRevision.revision_number)
    )
    summaries: list[RevisionSummary] = []
    for revision in rows.all():
        evaluation = await _latest_evaluation_for_revision(db, revision.revision_id)
        summaries.append(_revision_summary(revision, evaluation, current_semantic))
    return summaries


async def get_revision(
    db: AsyncSession, session_id: str, revision_id: str
) -> RevisionDetail:
    session = await _load_session(db, session_id)
    current_semantic = semantic_content_hash(await build_current_snapshot(db, session))
    revision = await _load_revision(db, session_id, revision_id)
    evaluation = await _latest_evaluation_for_revision(db, revision_id)
    summary = _revision_summary(revision, evaluation, current_semantic)
    return RevisionDetail(
        **summary.model_dump(),
        snapshot=RevisionSnapshot.model_validate_json(revision.snapshot_json),
    )


async def get_latest_scorecard(
    db: AsyncSession, session_id: str
) -> ScorecardResponse:
    await _load_session(db, session_id)
    evaluation = await db.scalar(
        select(EvaluationRecord)
        .where(EvaluationRecord.session_id == session_id)
        .order_by(EvaluationRecord.created_at.desc(), EvaluationRecord.evaluation_id.desc())
        .limit(1)
    )
    if evaluation is None:
        raise EvaluationNotFoundError(session_id)
    return await _scorecard(db, session_id, evaluation)


async def get_revision_scorecard(
    db: AsyncSession, session_id: str, revision_id: str
) -> ScorecardResponse:
    await _load_session(db, session_id)
    await _load_revision(db, session_id, revision_id)
    evaluation = await _latest_evaluation_for_revision(db, revision_id)
    if evaluation is None:
        raise EvaluationNotFoundError(session_id)
    return await _scorecard(db, session_id, evaluation)


async def _scorecard_for_evaluation(
    db: AsyncSession, session_id: str, evaluation_id: str
) -> ScorecardResponse:
    evaluation = await db.get(EvaluationRecord, evaluation_id)
    if evaluation is None:
        raise EvaluationNotFoundError(session_id)
    return await _scorecard(db, session_id, evaluation)


async def _scorecard(
    db: AsyncSession,
    session_id: str,
    evaluation: EvaluationRecord,
) -> ScorecardResponse:
    if evaluation.status != "completed" or not evaluation.result_json:
        raise EvaluationNotCompletedError(evaluation.evaluation_id, evaluation.status)
    session = await _load_session(db, session_id)
    revision = await _load_revision(db, session_id, evaluation.revision_id)
    profile = _profile_for(session)
    result = json.loads(evaluation.result_json)
    criteria = [
        _scorecard_criterion(item, profile) for item in result.get("criteria", [])
    ]
    findings = [
        StaticFinding.model_validate(item)
        for item in result.get("static_findings", [])
    ]
    current_semantic = semantic_content_hash(await build_current_snapshot(db, session))
    stale = evaluation.semantic_content_hash != current_semantic
    return ScorecardResponse(
        evaluation_id=evaluation.evaluation_id,
        revision_id=revision.revision_id,
        revision_number=revision.revision_number,
        evaluation_status=evaluation.status,
        stale=stale,
        current_revision=session.revision,
        evaluated_semantic_content_hash=evaluation.semantic_content_hash,
        current_semantic_content_hash=current_semantic,
        evaluator=_evaluator_info(evaluation),
        check_kind_set_version=evaluation.check_kind_set_version,
        criteria=criteria,
        dimensions=_dimension_summaries(criteria),
        static_findings=findings,
        reference_solution_unlocked=True,
        reference_solution=profile.reference_solution,
        created_at=evaluation.created_at,
        completed_at=evaluation.completed_at,
    )


def _scorecard_criterion(
    payload: dict[str, Any], profile: ProblemProfile
) -> ScorecardCriterion:
    criterion_id = payload["criterion_id"]
    dimension = next(
        (
            item.dimension
            for item in profile.rubric_criteria
            if item.id == criterion_id
        ),
        DIMENSIONS[0],
    )
    return ScorecardCriterion(
        criterion_id=criterion_id,
        dimension=dimension,
        status=payload["status"],
        rationale=payload["rationale"],
        evidence=[
            ScorecardEvidence.model_validate(item)
            for item in payload.get("evidence", [])
        ],
        strengths=list(payload.get("strengths", [])),
        gaps=list(payload.get("gaps", [])),
        improvements=list(payload.get("improvements", [])),
    )


def _dimension_summaries(
    criteria: list[ScorecardCriterion],
) -> list[DimensionSummary]:
    order = list(DIMENSIONS)
    for criterion in criteria:
        if criterion.dimension not in order:
            order.append(criterion.dimension)
    summaries: list[DimensionSummary] = []
    for dimension in order:
        items = [item for item in criteria if item.dimension == dimension]
        summaries.append(
            DimensionSummary(
                dimension=dimension,
                criteria_count=len(items),
                pass_count=sum(1 for item in items if item.status.value == "pass"),
                partial_count=sum(
                    1 for item in items if item.status.value == "partial"
                ),
                fail_count=sum(1 for item in items if item.status.value == "fail"),
            )
        )
    return summaries


def _revision_summary(
    revision: InterviewRevision,
    evaluation: EvaluationRecord | None,
    current_semantic: str,
) -> RevisionSummary:
    stale = bool(
        evaluation is not None
        and evaluation.status == "completed"
        and evaluation.semantic_content_hash != current_semantic
    )
    return RevisionSummary(
        revision_id=revision.revision_id,
        session_id=revision.session_id,
        revision_number=revision.revision_number,
        content_hash=revision.content_hash,
        semantic_content_hash=revision.semantic_content_hash,
        created_at=revision.created_at,
        evaluation_id=evaluation.evaluation_id if evaluation is not None else None,
        evaluation_status=evaluation.status if evaluation is not None else None,
        stale=stale,
    )


# -- evaluation recovery -------------------------------------------------


async def recover_interrupted_evaluations(db: AsyncSession) -> int:
    """Mark evaluations left running by a restart as ``interrupted`` (spec §9)."""

    result = await db.execute(
        update(EvaluationRecord)
        .where(EvaluationRecord.status.in_(("pending", "running")))
        .values(
            status="interrupted",
            error_json=json.dumps(
                {
                    "code": "evaluation.interrupted",
                    "message": "The process restarted before evaluation completed.",
                },
                sort_keys=True,
                separators=(",", ":"),
            ),
        )
    )
    await db.commit()
    return int(getattr(result, "rowcount", 0) or 0)


# -- loaders and helpers -------------------------------------------------


async def _load_session(db: AsyncSession, session_id: str) -> InterviewSession:
    session = await db.get(InterviewSession, session_id)
    if session is None:
        raise EvaluationSessionNotFoundError(session_id)
    return session


async def _load_revision(
    db: AsyncSession, session_id: str, revision_id: str
) -> InterviewRevision:
    revision = await db.get(InterviewRevision, revision_id)
    if revision is None or revision.session_id != session_id:
        raise RevisionNotFoundError(revision_id)
    return revision


async def _latest_evaluation_for_revision(
    db: AsyncSession, revision_id: str
) -> EvaluationRecord | None:
    return await db.scalar(
        select(EvaluationRecord)
        .where(EvaluationRecord.revision_id == revision_id)
        .order_by(EvaluationRecord.created_at.desc(), EvaluationRecord.evaluation_id.desc())
        .limit(1)
    )


def _profile_for(session: InterviewSession) -> ProblemProfile:
    try:
        return get_problem_for_pins(
            problem_id=session.problem_id,
            problem_version=session.problem_version,
            knowledge_profile_id=session.knowledge_profile_id,
            knowledge_profile_version=session.knowledge_profile_version,
            rubric_id=session.rubric_id,
            rubric_version=session.rubric_version,
        )
    except UnknownPinnedProblemError:
        raise EvaluationProfileMismatchError(session.problem_id) from None


def _interviewer_for(session: InterviewSession) -> InterviewerProfile:
    try:
        return get_interviewer_profile(
            session.interviewer_profile_id, session.interviewer_profile_version
        )
    except UnknownInterviewerProfileError:
        raise EvaluationProfileMismatchError(
            session.interviewer_profile_id
        ) from None


def _evaluator_info(evaluation: EvaluationRecord) -> EvaluatorInfo:
    verified = evaluation.calibration_status == "verified"
    return EvaluatorInfo(
        kind="model",
        label=evaluation.evaluator_label,
        provider=evaluation.provider,
        model=evaluation.model,
        capability_tier=evaluation.capability_tier,
        calibration_status="verified" if verified else "unverified",
        verified=verified,
        is_mock=False,
        notice=_VERIFIED_NOTICE if verified else _UNVERIFIED_NOTICE,
    )


def _evaluator_payload(evaluation: EvaluationRecord) -> dict[str, Any]:
    return _evaluator_info(evaluation).model_dump(mode="json")


# -- idempotency ---------------------------------------------------------


def _dump(value: Any) -> str:
    payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _request_hash(payload: object) -> str:
    return sha256_hex(canonical_json(payload))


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
        raise EvaluationIdempotencyConflictError(key)
    return record.status_code, record.response_json


def _add_idempotency(
    db: AsyncSession,
    key: str,
    operation: str,
    request_hash: str,
    status_code: int,
    response_json: str,
    created_at: datetime,
) -> None:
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


def _pending_evaluation_id(body: str) -> str | None:
    try:
        parsed = json.loads(body)
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    evaluation_id = parsed.get("evaluation_id")
    return evaluation_id if isinstance(evaluation_id, str) and evaluation_id else None


def _replay_scorecard(body: str) -> ScorecardResponse:
    return ScorecardResponse.model_validate_json(body)

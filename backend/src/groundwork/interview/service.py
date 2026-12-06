"""Phase 1 grounded clarification orchestration (spec §4, §10.2, §10.9).

The service is the application-controlled boundary around the clarification
operation. It enforces the question budget before any provider call, builds a
prompt from the pinned profile's answerable facts only, sends the candidate's
question as untrusted data, validates the model's output deterministically, and
persists the result with idempotent retry handling.

Database transactions stay short: the read that checks the budget is rolled back
before the provider call, and the write that persists the answer is a separate
transaction. A provider failure never discards saved work because nothing is
written until a valid answer exists.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable, Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from groundwork.catalog import UnknownProblemError, get_problem
from groundwork.catalog.profile import ProblemProfile
from groundwork.contracts import ClarificationAnswerResult, ClarificationExchange
from groundwork.contracts.hashing import canonical_json, sha256_hex
from groundwork.llm_gateway import (
    GatewayError,
    LLMGateway,
    ModelTarget,
    OperationName,
    OperationResult,
)
from groundwork.models import (
    ClarificationRecord,
    IdempotencyRecord,
    InterviewSession,
    ValidationRuleCount,
    utcnow,
)

from .errors import (
    ClarificationIdempotencyConflictError,
    ClarificationLimitReachedError,
    ClarificationProfileMismatchError,
    ClarificationProviderError,
    ClarificationSessionNotFoundError,
)
from .policy import CLARIFICATION_PROMPT_VERSION, ClarificationProfileView, build_profile_view
from .prompt import build_clarification_messages
from .schemas import ClarificationAnswerResponse, ClarificationHistoryResponse
from .validation import ClarificationDecision, decide_clarification

CLARIFICATION_OPERATION = OperationName.ANSWER_CLARIFICATION.value
PROMPT_TEMPLATE_VERSION = CLARIFICATION_PROMPT_VERSION
MAX_ANSWER_TOKENS = 512

TargetResolver = Callable[[], Awaitable[ModelTarget]]
ProfileGetter = Callable[[str], ProblemProfile]


class InterviewService:
    """Answers one grounded clarification question at a time."""

    def __init__(
        self,
        gateway: LLMGateway,
        resolve_target: TargetResolver,
        get_profile: ProfileGetter = get_problem,
    ) -> None:
        self._gateway = gateway
        self._resolve_target = resolve_target
        self._get_profile = get_profile

    async def answer_clarification(
        self,
        db: AsyncSession,
        session_id: str,
        question: str,
        idempotency_key: str | None = None,
    ) -> tuple[ClarificationAnswerResponse, int]:
        request_hash = _request_hash(session_id, question)
        replay = await _check_idempotency(
            db, idempotency_key, CLARIFICATION_OPERATION, request_hash
        )
        if replay is not None:
            return _replay_response(replay[1]), replay[0]

        session = await db.get(InterviewSession, session_id)
        if session is None:
            raise ClarificationSessionNotFoundError(session_id)
        view = self._profile_view(session)
        count = await _count_clarifications(db, session_id)
        if count >= view.max_questions:
            raise ClarificationLimitReachedError(view.max_questions)

        remaining_before = view.max_questions - count - 1
        # End the read transaction before waiting on the provider (spec §8.4).
        await db.rollback()

        messages = build_clarification_messages(
            view, question, remaining_before
        )
        target = await self._resolve_target()
        try:
            result = await self._gateway.answer_clarification(
                target,
                messages,
                temperature=0.0,
                max_tokens=MAX_ANSWER_TOKENS,
            )
        except GatewayError as exc:
            raise ClarificationProviderError(exc.category, exc.public_message) from None

        decision = decide_clarification(result.value, view)
        return await self._persist(
            db,
            session_id,
            question,
            decision,
            result,
            view,
            idempotency_key,
            request_hash,
        )

    async def history(
        self, db: AsyncSession, session_id: str
    ) -> ClarificationHistoryResponse:
        session = await db.get(InterviewSession, session_id)
        if session is None:
            raise ClarificationSessionNotFoundError(session_id)
        view = self._profile_view(session)
        records = await _load_records(db, session_id)
        entries = [
            _to_response(record, view.max_questions - record.sequence)
            for record in records
        ]
        return ClarificationHistoryResponse(
            clarifications=entries,
            max_questions=view.max_questions,
            remaining_questions=max(0, view.max_questions - len(records)),
        )

    async def load_exchanges(
        self, db: AsyncSession, session_id: str
    ) -> list[ClarificationExchange]:
        """Return the session's clarification history for a submitted snapshot."""

        return await load_clarification_exchanges(db, session_id)

    def _profile_view(self, session: InterviewSession) -> ClarificationProfileView:
        try:
            profile = self._get_profile(session.problem_id)
        except UnknownProblemError:
            raise ClarificationProfileMismatchError(session.problem_id) from None
        if profile.problem_version != session.problem_version:
            raise ClarificationProfileMismatchError(session.problem_id)
        return build_profile_view(profile)

    async def _persist(
        self,
        db: AsyncSession,
        session_id: str,
        question: str,
        decision: ClarificationDecision,
        result: OperationResult[ClarificationAnswerResult],
        view: ClarificationProfileView,
        idempotency_key: str | None,
        request_hash: str,
    ) -> tuple[ClarificationAnswerResponse, int]:
        session = await db.get(InterviewSession, session_id)
        if session is None:
            raise ClarificationSessionNotFoundError(session_id)
        count = await _count_clarifications(db, session_id)
        if count >= view.max_questions:
            raise ClarificationLimitReachedError(view.max_questions)

        now = utcnow()
        session.updated_at = now
        record = ClarificationRecord(
            id=uuid.uuid4().hex,
            session_id=session_id,
            sequence=count + 1,
            question=question,
            answer=decision.answer,
            supporting_fact_ids_json=_dump_ids(decision.supporting_fact_ids),
            grounded=decision.grounded,
            fallback_rule_ids_json=_dump_ids(
                _rule_ids(decision.violations)
            ),
            provider=result.metadata.provider_id,
            model=result.metadata.model,
            capability_tier=result.metadata.capability_tier.value,
            prompt_template_version=PROMPT_TEMPLATE_VERSION,
            normalization_applied=result.metadata.normalization_applied,
            repair_attempted=result.metadata.repair_attempted,
            created_at=now,
        )
        db.add(record)
        await _record_rule_counts(db, decision.violations)

        response = _to_response(record, view.max_questions - count - 1)
        _add_idempotency(
            db,
            idempotency_key,
            CLARIFICATION_OPERATION,
            request_hash,
            201,
            _response_json(response),
            now,
        )
        try:
            await db.commit()
        except IntegrityError as exc:
            status_code, body = await _replay_after_race(
                db, exc, idempotency_key, request_hash
            )
            return _replay_response(body), status_code
        return response, 201


async def load_clarification_exchanges(
    db: AsyncSession, session_id: str
) -> list[ClarificationExchange]:
    """Load a session's clarification history for a submitted revision.

    Exposed at module level so the submission/evaluation slice can assemble an
    immutable ``RevisionSnapshot`` without constructing the provider-backed
    interview service (spec §9).
    """

    records = await _load_records(db, session_id)
    return [
        ClarificationExchange(
            id=record.id,
            question=record.question,
            answer=record.answer,
            supporting_fact_ids=_load_ids(record.supporting_fact_ids_json),
        )
        for record in records
    ]


async def _count_clarifications(db: AsyncSession, session_id: str) -> int:
    count = await db.scalar(
        select(func.count())
        .select_from(ClarificationRecord)
        .where(ClarificationRecord.session_id == session_id)
    )
    return int(count or 0)


async def _load_records(
    db: AsyncSession, session_id: str
) -> list[ClarificationRecord]:
    result = await db.scalars(
        select(ClarificationRecord)
        .where(ClarificationRecord.session_id == session_id)
        .order_by(ClarificationRecord.sequence)
    )
    return list(result.all())


async def _record_rule_counts(
    db: AsyncSession, violations: Sequence[object]
) -> None:
    rule_ids = sorted({_violation_rule_id(item) for item in violations})
    for rule_id in rule_ids:
        statement = (
            sqlite_insert(ValidationRuleCount)
            .values(rule_id=rule_id, count=1, updated_at=utcnow())
            .on_conflict_do_update(
                index_elements=[ValidationRuleCount.rule_id],
                set_={
                    "count": ValidationRuleCount.count + 1,
                    "updated_at": utcnow(),
                },
            )
        )
        await db.execute(statement)


def _violation_rule_id(item: object) -> str:
    rule_id = getattr(item, "rule_id", None)
    if not isinstance(rule_id, str) or not rule_id:
        raise TypeError("validation violations must carry a string rule_id")
    return rule_id


def _rule_ids(violations: Sequence[object]) -> tuple[str, ...]:
    return tuple(sorted({_violation_rule_id(item) for item in violations}))


def _request_hash(session_id: str, question: str) -> str:
    return sha256_hex(canonical_json({"session_id": session_id, "question": question}))


def _response_json(response: ClarificationAnswerResponse) -> str:
    return json.dumps(
        response.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )


def _replay_response(body: str) -> ClarificationAnswerResponse:
    return ClarificationAnswerResponse.model_validate_json(body)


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
        raise ClarificationIdempotencyConflictError(key)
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
    request_hash: str,
) -> tuple[int, str]:
    await db.rollback()
    if not key:
        raise exc
    record = await db.get(IdempotencyRecord, key)
    if (
        record is None
        or record.operation != CLARIFICATION_OPERATION
        or record.request_hash != request_hash
    ):
        raise ClarificationIdempotencyConflictError(key)
    return record.status_code, record.response_json


def _to_response(
    record: ClarificationRecord, remaining_questions: int
) -> ClarificationAnswerResponse:
    return ClarificationAnswerResponse(
        id=record.id,
        session_id=record.session_id,
        sequence=record.sequence,
        question=record.question,
        answer=record.answer,
        supporting_fact_ids=_load_ids(record.supporting_fact_ids_json),
        grounded=record.grounded,
        provider=record.provider,
        model=record.model,
        capability_tier=record.capability_tier,
        created_at=record.created_at,
        remaining_questions=max(0, remaining_questions),
    )


def _dump_ids(values: Sequence[str]) -> str:
    return json.dumps(list(values), separators=(",", ":"))


def _load_ids(raw: str) -> list[str]:
    try:
        parsed = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, str)]

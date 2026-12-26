"""Application-controlled Deep Dive orchestration (spec §4, §5.6, §8.1, §9-§10.5).

The service owns the deterministic state machine, the question budgets, probe
and follow-up validation, idempotency, and persistence. The model returns one
structured probe or follow-up/close action; it never applies a transition.

Recovery rules that shape the code:

* A candidate turn is committed, with a pending idempotency marker, before any
  follow-up provider call. A provider failure leaves the answer saved and a retry
  with the same key resumes generation instead of duplicating the message.
* A probe is persisted only after it passes schema and reference validation. If
  the model output fails tier-1/tier-2 checks, the service makes at most one
  constrained repair attempt and then returns a recoverable error.
* The database transaction is ended before every provider call (spec §8.4).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable, Iterable, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from groundwork.catalog import (
    Concern,
    InterviewerProfile,
    ProblemProfile,
    UnknownInterviewerProfileError,
    UnknownProblemError,
    get_interviewer_profile,
    get_problem,
)
from groundwork.contracts import (
    ArtifactRef,
    ClarificationExchange,
    DeepDiveProbe,
    DeepDiveTurn,
    DesignContextProjection,
    FollowUpResult,
    GraphDocument,
    NodeRole,
    ProbeContextSnapshot,
    ProbeGenerationResult,
    ProbeStatus,
    ProbeVersionMetadata,
    SnapshotArtifacts,
    TurnOperation,
    TurnRole,
    design_context_fingerprint,
)
from groundwork.contracts.hashing import canonical_json, sha256_hex
from groundwork.contracts.version import (
    DEEP_DIVE_PROBE_SCHEMA_VERSION,
    DEEP_DIVE_TURN_SCHEMA_VERSION,
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    EXCERPT_NORMALIZATION_VERSION,
    GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
)
from groundwork.llm_gateway import (
    GatewayError,
    LLMGateway,
    ModelMessage,
    ModelTarget,
    OperationMetadata,
    OperationResult,
)
from groundwork.models import (
    ClarificationRecord,
    DeepDiveProbeRecord,
    DeepDiveTurnRecord,
    IdempotencyRecord,
    InterviewSession,
    increment_counter,
    normalization_counter_key,
    utcnow,
)

from .context import (
    build_session_projection,
    declared_quantities,
    eligible_concerns,
    expected_considerations,
    present_node_roles,
    stress_scenario_ids,
    validation_scenario,
)
from .errors import (
    DeepDiveIdempotencyConflictError,
    DeepDiveInvalidStateError,
    DeepDiveProbeNotFoundError,
    DeepDiveProfileMismatchError,
    DeepDiveProviderError,
    DeepDiveSessionNotFoundError,
    DeepDiveValidationError,
)
from .prompt import (
    FOLLOW_UP_PROMPT_VERSION,
    PROBE_PROMPT_VERSION,
    build_follow_up_messages,
    build_probe_messages,
    build_repair_messages,
)
from .schemas import DeepDiveStateResponse, ProbeDetailResponse, ProbeView, TurnView
from .validation import (
    RULE_CONCERN_NOT_ELIGIBLE,
    Quantity,
    RuleViolation,
    collect_allowed_quantities,
    validate_follow_up_result,
    validate_probe_result,
)

GENERATE_OPERATION = "deep_dive.generate_probe"
TURN_OPERATION = "deep_dive.submit_turn"
SKIP_OPERATION = "deep_dive.skip_probe"
FINISH_OPERATION = "deep_dive.finish"

MAX_PROBE_TOKENS = 1_024
MAX_FOLLOW_UP_TOKENS = 768
PENDING_STATUS = 0

TargetResolver = Callable[[], Awaitable[ModelTarget]]
ProfileGetter = Callable[[str], ProblemProfile]
InterviewerGetter = Callable[[str, str], InterviewerProfile]


class DeepDiveService:
    """Runs the bounded adaptive Deep Dive workflow for one session at a time."""

    def __init__(
        self,
        gateway: LLMGateway,
        resolve_target: TargetResolver,
        get_profile: ProfileGetter = get_problem,
        get_interviewer: InterviewerGetter = get_interviewer_profile,
    ) -> None:
        self._gateway = gateway
        self._resolve_target = resolve_target
        self._get_profile = get_profile
        self._get_interviewer = get_interviewer

    async def state(
        self, db: AsyncSession, session_id: str
    ) -> DeepDiveStateResponse:
        session = await self._session(db, session_id)
        interviewer = self._interviewer(session)
        probes = await self._load_probes(db, session_id)
        turns = await self._load_turns(db, session_id)
        return self._state(session, probes, turns, interviewer)

    async def generate_probe(
        self,
        db: AsyncSession,
        session_id: str,
        idempotency_key: str | None = None,
    ) -> tuple[DeepDiveStateResponse, int]:
        request_hash = _request_hash({"session_id": session_id, "action": "generate_probe"})
        replay = await _check_idempotency(
            db, idempotency_key, GENERATE_OPERATION, request_hash
        )
        if replay is not None:
            return _replay_state(replay[1]), replay[0]

        session = await self._session(db, session_id)
        profile, interviewer = self._profiles(session)
        probes = await self._load_probes(db, session_id)
        turns = await self._load_turns(db, session_id)

        if session.deep_dive_status in {"completed", "finished_early"}:
            raise DeepDiveInvalidStateError(
                "deep_dive.finished", "Deep Dives are already finished for this session"
            )
        if any(probe.status is ProbeStatus.ACTIVE for probe in probes):
            raise DeepDiveInvalidStateError(
                "deep_dive.probe_active",
                "a probe is active; submit a response, skip it, or finish first",
            )

        eligible = eligible_concerns(profile, probes)
        if len(probes) >= interviewer.max_primary_probes or not eligible:
            return await self._complete(
                db, session, probes, turns, interviewer, idempotency_key, request_hash
            )

        artifacts = _load_artifacts(session)
        graph = _load_graph(session)
        clarifications = await self._load_clarifications(db, session_id)
        projection = build_session_projection(
            artifacts=artifacts, graph=graph, clarifications=clarifications, turns=turns
        )
        allowed = collect_allowed_quantities(
            projection, declared=declared_quantities(profile)
        )
        expected = expected_considerations(profile)
        remaining_primary = interviewer.max_primary_probes - len(probes) - 1
        messages = build_probe_messages(
            profile=profile,
            interviewer=interviewer,
            projection=projection,
            eligible=eligible,
            explored_ids=[probe.concern_id for probe in probes],
            allowed_quantities=allowed,
            remaining_primary=remaining_primary,
        )
        target = await self._resolve_target()
        await db.rollback()

        result, violations = await self._generate_validated(
            db,
            target=target,
            messages=messages,
            profile=profile,
            projection=projection,
            eligible=eligible,
            allowed=allowed,
            expected=expected,
        )
        return await self._persist_probe(
            db,
            session_id=session_id,
            result=result,
            projection=projection,
            graph_schema_version=graph.schema_version,
            profile=profile,
            interviewer=interviewer,
            violations=violations,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )

    async def submit_turn(
        self,
        db: AsyncSession,
        session_id: str,
        probe_id: str,
        content: str,
        idempotency_key: str | None = None,
    ) -> tuple[DeepDiveStateResponse, int]:
        request_hash = _request_hash(
            {
                "session_id": session_id,
                "probe_id": probe_id,
                "content": content,
                "action": "submit_turn",
            }
        )
        replay = await _check_idempotency(
            db, idempotency_key, TURN_OPERATION, request_hash
        )
        pending_turn_id: str | None = None
        if replay is not None:
            status_code, body = replay
            if status_code != PENDING_STATUS:
                return _replay_state(body), status_code
            pending_turn_id = _pending_turn_id(body)

        session = await self._session(db, session_id)
        profile, interviewer = self._profiles(session)
        if session.deep_dive_status != "active":
            raise DeepDiveInvalidStateError(
                "deep_dive.not_active", "Deep Dives are not active for this session"
            )
        active = await self._active_probe(db, session_id, probe_id)

        if pending_turn_id is None:
            pending_turn_id = await self._persist_candidate_turn(
                db,
                session=session,
                active=active,
                content=content,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
            )

        # Re-read after the commit that saved the candidate turn.
        session = await self._session(db, session_id)
        profile, interviewer = self._profiles(session)
        if session.deep_dive_status != "active":
            raise DeepDiveInvalidStateError(
                "deep_dive.not_active", "Deep Dives are not active for this session"
            )
        active = await self._active_probe(db, session_id, probe_id)
        turns = await self._load_probe_turns(db, probe_id)
        all_turns = await self._load_turns(db, session_id)
        artifacts = _load_artifacts(session)
        graph = _load_graph(session)
        clarifications = await self._load_clarifications(db, session_id)
        projection = build_session_projection(
            artifacts=artifacts,
            graph=graph,
            clarifications=clarifications,
            turns=all_turns,
        )
        scenario = validation_scenario(profile, active.stress_scenario_id)
        allowed = collect_allowed_quantities(
            projection, declared=declared_quantities(profile), scenario=scenario
        )
        expected = expected_considerations(profile)
        present = present_node_roles(projection)
        remaining = interviewer.max_follow_ups_per_probe - active.follow_up_count

        violations: list[RuleViolation] = []
        result: OperationResult[FollowUpResult] | None = None
        if remaining > 0:
            messages = build_follow_up_messages(
                profile=profile,
                interviewer=interviewer,
                projection=projection,
                probe=active,
                turns=turns,
                allowed_quantities=allowed,
                remaining_follow_ups=remaining,
            )
            target = await self._resolve_target()
            await db.rollback()
            result, violations = await self._continue_validated(
                db,
                target=target,
                messages=messages,
                projection=projection,
                present=present,
                allowed=allowed,
                expected=expected,
            )
        else:
            await db.rollback()

        return await self._finalize_turn(
            db,
            session_id=session_id,
            probe_id=probe_id,
            result=result,
            projection=projection,
            profile=profile,
            interviewer=interviewer,
            violations=violations,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )

    async def skip_probe(
        self,
        db: AsyncSession,
        session_id: str,
        probe_id: str,
        idempotency_key: str | None = None,
    ) -> tuple[DeepDiveStateResponse, int]:
        request_hash = _request_hash(
            {"session_id": session_id, "probe_id": probe_id, "action": "skip"}
        )
        replay = await _check_idempotency(
            db, idempotency_key, SKIP_OPERATION, request_hash
        )
        if replay is not None:
            return _replay_state(replay[1]), replay[0]

        session = await self._session(db, session_id)
        profile, interviewer = self._profiles(session)
        if session.deep_dive_status != "active":
            raise DeepDiveInvalidStateError(
                "deep_dive.not_active", "Deep Dives are not active for this session"
            )
        active = await self._active_probe(db, session_id, probe_id)
        record = await db.get(DeepDiveProbeRecord, active.probe_id)
        if record is None:
            raise DeepDiveProbeNotFoundError(probe_id)

        now = utcnow()
        record.status = ProbeStatus.SKIPPED.value
        record.updated_at = now
        session.revision += 1
        session.updated_at = now
        await db.flush()

        probes = await self._load_probes(db, session_id)
        if (
            len(probes) >= interviewer.max_primary_probes
            or not eligible_concerns(profile, probes)
        ):
            session.deep_dive_status = "completed"
            await db.flush()

        turns = await self._load_turns(db, session_id)
        state = self._state(session, probes, turns, interviewer)
        _add_idempotency(
            db,
            idempotency_key,
            SKIP_OPERATION,
            request_hash,
            200,
            _state_json(state),
            now,
        )
        try:
            await db.commit()
        except IntegrityError as exc:
            status_code, body = await _replay_after_race(
                db, exc, idempotency_key, SKIP_OPERATION, request_hash
            )
            return _replay_state(body), status_code
        return state, 200

    async def finish(
        self,
        db: AsyncSession,
        session_id: str,
        idempotency_key: str | None = None,
    ) -> tuple[DeepDiveStateResponse, int]:
        request_hash = _request_hash({"session_id": session_id, "action": "finish"})
        replay = await _check_idempotency(
            db, idempotency_key, FINISH_OPERATION, request_hash
        )
        if replay is not None:
            return _replay_state(replay[1]), replay[0]

        session = await self._session(db, session_id)
        _, interviewer = self._profiles(session)
        now = utcnow()
        if session.deep_dive_status not in {"completed", "finished_early"}:
            session.deep_dive_status = "finished_early"
            session.revision += 1
            session.updated_at = now
            await db.flush()

        probes = await self._load_probes(db, session_id)
        turns = await self._load_turns(db, session_id)
        state = self._state(session, probes, turns, interviewer)
        _add_idempotency(
            db,
            idempotency_key,
            FINISH_OPERATION,
            request_hash,
            200,
            _state_json(state),
            now,
        )
        try:
            await db.commit()
        except IntegrityError as exc:
            status_code, body = await _replay_after_race(
                db, exc, idempotency_key, FINISH_OPERATION, request_hash
            )
            return _replay_state(body), status_code
        return state, 200

    async def probe_detail(
        self, db: AsyncSession, session_id: str, probe_id: str
    ) -> ProbeDetailResponse:
        session = await self._session(db, session_id)
        _, interviewer = self._profiles(session)
        probes = await self._load_probes(db, session_id)
        probe = next((item for item in probes if item.probe_id == probe_id), None)
        if probe is None:
            raise DeepDiveProbeNotFoundError(probe_id)
        turns = await self._load_probe_turns(db, probe_id)
        active = next((item for item in probes if item.status is ProbeStatus.ACTIVE), None)
        return ProbeDetailResponse(
            session_id=session_id,
            probe=_probe_view(
                probe,
                interviewer,
                is_active=active is not None and active.probe_id == probe_id,
            ),
            turns=[_turn_view(turn) for turn in turns],
        )

    async def load_history(
        self, db: AsyncSession, session_id: str
    ) -> tuple[list[DeepDiveProbe], list[DeepDiveTurn]]:
        """Return the persisted probes and turns for a submitted revision."""

        await self._session(db, session_id)
        return await self._load_probes(db, session_id), await self._load_turns(
            db, session_id
        )

    # -- generation and validation -------------------------------------

    async def _generate_validated(
        self,
        db: AsyncSession,
        *,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        profile: ProblemProfile,
        projection: DesignContextProjection,
        eligible: Sequence[Concern],
        allowed: Iterable[Quantity],
        expected: tuple[str, ...],
    ) -> tuple[OperationResult[ProbeGenerationResult], list[RuleViolation]]:
        try:
            first = await self._gateway.generate_deep_dive_probe(
                target, messages, temperature=0.0, max_tokens=MAX_PROBE_TOKENS
            )
        except GatewayError as exc:
            raise DeepDiveProviderError(exc.category, exc.public_message) from None
        await self._record_normalization(db, first.metadata)

        violations = validate_probe_result(
            first.value,
            projection=projection,
            eligible_concern_ids=[concern.id for concern in eligible],
            stress_scenario_ids=stress_scenario_ids(profile),
            present_roles=present_node_roles(projection),
            allowed_quantities=tuple(allowed),
            expected_considerations=expected,
        )
        if not violations:
            return first, []

        previous = json.dumps(first.value.model_dump(mode="json"), sort_keys=True)
        repair_messages = build_repair_messages(
            messages,
            previous,
            [f"{violation.rule_id}: {violation.message}" for violation in violations],
        )
        try:
            repaired = await self._gateway.generate_deep_dive_probe(
                target,
                repair_messages,
                temperature=0.0,
                max_tokens=MAX_PROBE_TOKENS,
                allow_repair=False,
                repair_continuation=first.repair_continuation,
            )
        except GatewayError as exc:
            await self._record_and_commit_counts(db, violations)
            raise DeepDiveProviderError(exc.category, exc.public_message) from None
        await self._record_normalization(db, repaired.metadata)

        repaired_violations = validate_probe_result(
            repaired.value,
            projection=projection,
            eligible_concern_ids=[concern.id for concern in eligible],
            stress_scenario_ids=stress_scenario_ids(profile),
            present_roles=present_node_roles(projection),
            allowed_quantities=tuple(allowed),
            expected_considerations=expected,
        )
        all_violations = [*violations, *repaired_violations]
        if repaired_violations:
            await self._record_and_commit_counts(db, all_violations)
            raise DeepDiveValidationError(
                repaired_violations, "generate_deep_dive_probe"
            )
        return repaired, all_violations

    async def _continue_validated(
        self,
        db: AsyncSession,
        *,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        projection: DesignContextProjection,
        present: Iterable[NodeRole],
        allowed: Iterable[Quantity],
        expected: tuple[str, ...],
    ) -> tuple[OperationResult[FollowUpResult], list[RuleViolation]]:
        try:
            first = await self._gateway.continue_deep_dive(
                target, messages, temperature=0.0, max_tokens=MAX_FOLLOW_UP_TOKENS
            )
        except GatewayError as exc:
            raise DeepDiveProviderError(exc.category, exc.public_message) from None
        await self._record_normalization(db, first.metadata)

        violations = validate_follow_up_result(
            first.value,
            projection=projection,
            present_roles=present,
            allowed_quantities=tuple(allowed),
            expected_considerations=expected,
        )
        if not violations:
            return first, []

        previous = json.dumps(first.value.model_dump(mode="json"), sort_keys=True)
        repair_messages = build_repair_messages(
            messages,
            previous,
            [f"{violation.rule_id}: {violation.message}" for violation in violations],
        )
        try:
            repaired = await self._gateway.continue_deep_dive(
                target,
                repair_messages,
                temperature=0.0,
                max_tokens=MAX_FOLLOW_UP_TOKENS,
                allow_repair=False,
                repair_continuation=first.repair_continuation,
            )
        except GatewayError as exc:
            await self._record_and_commit_counts(db, violations)
            raise DeepDiveProviderError(exc.category, exc.public_message) from None
        await self._record_normalization(db, repaired.metadata)

        repaired_violations = validate_follow_up_result(
            repaired.value,
            projection=projection,
            present_roles=present,
            allowed_quantities=tuple(allowed),
            expected_considerations=expected,
        )
        all_violations = [*violations, *repaired_violations]
        if repaired_violations:
            await self._record_and_commit_counts(db, all_violations)
            raise DeepDiveValidationError(repaired_violations, "continue_deep_dive")
        return repaired, all_violations

    # -- persistence ----------------------------------------------------

    async def _persist_candidate_turn(
        self,
        db: AsyncSession,
        *,
        session: InterviewSession,
        active: DeepDiveProbe,
        content: str,
        idempotency_key: str | None,
        request_hash: str,
    ) -> str:
        existing = await self._load_probe_turns(db, active.probe_id)
        sequence = max((turn.sequence for turn in existing), default=0) + 1
        now = utcnow()
        turn = DeepDiveTurn(
            schema_version=DEEP_DIVE_TURN_SCHEMA_VERSION,
            turn_id=uuid.uuid4().hex,
            probe_id=active.probe_id,
            session_id=session.id,
            sequence=sequence,
            role=TurnRole.CANDIDATE,
            content=content,
            created_at=now,
            operation=TurnOperation.CANDIDATE_RESPONSE,
        )
        self._insert_turn(db, turn)
        session.revision += 1
        session.updated_at = now
        _add_idempotency(
            db,
            idempotency_key,
            TURN_OPERATION,
            request_hash,
            PENDING_STATUS,
            json.dumps(
                {"turn_id": turn.turn_id, "probe_id": active.probe_id},
                sort_keys=True,
                separators=(",", ":"),
            ),
            now,
        )
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            return await self._resume_pending_turn(
                db, idempotency_key, request_hash
            )
        return turn.turn_id

    async def _resume_pending_turn(
        self,
        db: AsyncSession,
        idempotency_key: str | None,
        request_hash: str,
    ) -> str:
        if not idempotency_key:
            raise DeepDiveInvalidStateError(
                "deep_dive.turn_conflict", "a concurrent turn submission was rejected"
            )
        record = await db.get(IdempotencyRecord, idempotency_key)
        if (
            record is None
            or record.operation != TURN_OPERATION
            or record.request_hash != request_hash
        ):
            raise DeepDiveInvalidStateError(
                "deep_dive.turn_conflict", "a concurrent turn submission was rejected"
            )
        if record.status_code != PENDING_STATUS:
            raise DeepDiveIdempotencyConflictError(idempotency_key)
        turn_id = _pending_turn_id(record.response_json)
        if turn_id is None:
            raise DeepDiveInvalidStateError(
                "deep_dive.turn_conflict", "the pending candidate turn is unreadable"
            )
        return turn_id

    async def _persist_probe(
        self,
        db: AsyncSession,
        *,
        session_id: str,
        result: OperationResult[ProbeGenerationResult],
        projection: DesignContextProjection,
        graph_schema_version: int,
        profile: ProblemProfile,
        interviewer: InterviewerProfile,
        violations: list[RuleViolation],
        idempotency_key: str | None,
        request_hash: str,
    ) -> tuple[DeepDiveStateResponse, int]:
        session = await self._session(db, session_id)
        if session.deep_dive_status in {"completed", "finished_early"}:
            raise DeepDiveInvalidStateError(
                "deep_dive.finished", "Deep Dives are already finished for this session"
            )
        probes = await self._load_probes(db, session_id)
        if any(probe.status is ProbeStatus.ACTIVE for probe in probes):
            raise DeepDiveInvalidStateError(
                "deep_dive.probe_active",
                "a probe is already active for this session",
            )
        if len(probes) >= interviewer.max_primary_probes:
            raise DeepDiveInvalidStateError(
                "deep_dive.budget_exhausted", "the primary probe budget is exhausted"
            )
        eligible = eligible_concerns(profile, probes)
        concern = next(
            (item for item in eligible if item.id == result.value.concern_id), None
        )
        if concern is None:
            raise DeepDiveValidationError(
                [
                    RuleViolation(
                        RULE_CONCERN_NOT_ELIGIBLE,
                        "the selected concern is no longer eligible",
                    )
                ],
                "generate_deep_dive_probe",
            )

        now = utcnow()
        order = max((probe.order for probe in probes), default=0) + 1
        probe_id = uuid.uuid4().hex
        snapshot = ProbeContextSnapshot(
            design_context_schema_version=projection.schema_version,
            design_context=projection,
            fingerprint=design_context_fingerprint(projection),
        )
        versions = ProbeVersionMetadata(
            problem_id=profile.problem_id,
            problem_version=profile.problem_version,
            knowledge_profile_id=profile.knowledge_profile_id,
            knowledge_profile_version=profile.knowledge_profile_version,
            interviewer_profile_id=interviewer.profile_id,
            interviewer_profile_version=interviewer.version,
            prompt_template_version=PROBE_PROMPT_VERSION,
            provider=result.metadata.provider_id,
            model=result.metadata.model,
            gateway_capability_tier=result.metadata.capability_tier.value,
            graph_schema_version=graph_schema_version,
            graph_context_projection_schema_version=(
                GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION
            ),
            design_context_projection_schema_version=(
                DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION
            ),
            excerpt_normalization_version=EXCERPT_NORMALIZATION_VERSION,
        )
        category = result.value.category or concern.category
        probe = DeepDiveProbe(
            schema_version=DEEP_DIVE_PROBE_SCHEMA_VERSION,
            probe_id=probe_id,
            session_id=session_id,
            order=order,
            concern_id=result.value.concern_id,
            topic=category,
            category=category,
            title=result.value.title,
            question_text=result.value.question_text,
            rationale=result.value.rationale,
            references=list(result.value.references),
            stress_scenario_id=result.value.stress_scenario_id,
            context_snapshot=snapshot,
            versions=versions,
            status=ProbeStatus.ACTIVE,
            follow_up_count=0,
            created_at=now,
            updated_at=now,
        )
        self._insert_probe(db, probe)
        turn = DeepDiveTurn(
            schema_version=DEEP_DIVE_TURN_SCHEMA_VERSION,
            turn_id=uuid.uuid4().hex,
            probe_id=probe_id,
            session_id=session_id,
            sequence=1,
            role=TurnRole.INTERVIEWER,
            content=result.value.question_text,
            created_at=now,
            operation=TurnOperation.PRIMARY_PROBE,
            artifact_refs=list(result.value.references),
            provider=result.metadata.provider_id,
            model=result.metadata.model,
            prompt_template_version=PROBE_PROMPT_VERSION,
        )
        self._insert_turn(db, turn)
        session.deep_dive_status = "active"
        session.revision += 1
        session.updated_at = now
        await db.flush()

        await self._record_rule_counts(db, violations)
        probes = await self._load_probes(db, session_id)
        turns = await self._load_turns(db, session_id)
        state = self._state(session, probes, turns, interviewer)
        _add_idempotency(
            db,
            idempotency_key,
            GENERATE_OPERATION,
            request_hash,
            201,
            _state_json(state),
            now,
        )
        try:
            await db.commit()
        except IntegrityError as exc:
            status_code, body = await _replay_after_race(
                db, exc, idempotency_key, GENERATE_OPERATION, request_hash
            )
            return _replay_state(body), status_code
        return state, 201

    async def _finalize_turn(
        self,
        db: AsyncSession,
        *,
        session_id: str,
        probe_id: str,
        result: OperationResult[FollowUpResult] | None,
        projection: DesignContextProjection,
        profile: ProblemProfile,
        interviewer: InterviewerProfile,
        violations: list[RuleViolation],
        idempotency_key: str | None,
        request_hash: str,
    ) -> tuple[DeepDiveStateResponse, int]:
        session = await self._session(db, session_id)
        if session.deep_dive_status != "active":
            raise DeepDiveInvalidStateError(
                "deep_dive.not_active", "Deep Dives are not active for this session"
            )
        active = await self._active_probe(db, session_id, probe_id)
        record = await db.get(DeepDiveProbeRecord, probe_id)
        if record is None:
            raise DeepDiveProbeNotFoundError(probe_id)

        now = utcnow()
        closed = result is None or result.value.close_probe
        if closed:
            record.status = ProbeStatus.COMPLETED.value
            record.updated_at = now
        else:
            assert result is not None
            question_text = (result.value.question_text or "").strip()
            turns = await self._load_probe_turns(db, probe_id)
            sequence = max((turn.sequence for turn in turns), default=0) + 1
            turn = DeepDiveTurn(
                schema_version=DEEP_DIVE_TURN_SCHEMA_VERSION,
                turn_id=uuid.uuid4().hex,
                probe_id=probe_id,
                session_id=session_id,
                sequence=sequence,
                role=TurnRole.INTERVIEWER,
                content=question_text,
                created_at=now,
                operation=TurnOperation.FOLLOW_UP,
                artifact_refs=list(result.value.references),
                provider=result.metadata.provider_id,
                model=result.metadata.model,
                prompt_template_version=FOLLOW_UP_PROMPT_VERSION,
            )
            self._insert_turn(db, turn)
            record.follow_up_count = active.follow_up_count + 1
            record.updated_at = now

        session.revision += 1
        session.updated_at = now
        await db.flush()

        if closed:
            probes = await self._load_probes(db, session_id)
            if (
                len(probes) >= interviewer.max_primary_probes
                or not eligible_concerns(profile, probes)
            ):
                session.deep_dive_status = "completed"
                await db.flush()

        await self._record_rule_counts(db, violations)
        probes = await self._load_probes(db, session_id)
        turns = await self._load_turns(db, session_id)
        state = self._state(session, probes, turns, interviewer)
        await _finalize_idempotency(
            db,
            idempotency_key,
            TURN_OPERATION,
            request_hash,
            201,
            _state_json(state),
            now,
        )
        try:
            await db.commit()
        except IntegrityError as exc:
            status_code, body = await _replay_after_race(
                db, exc, idempotency_key, TURN_OPERATION, request_hash
            )
            return _replay_state(body), status_code
        return state, 201

    async def _complete(
        self,
        db: AsyncSession,
        session: InterviewSession,
        probes: list[DeepDiveProbe],
        turns: list[DeepDiveTurn],
        interviewer: InterviewerProfile,
        idempotency_key: str | None,
        request_hash: str,
    ) -> tuple[DeepDiveStateResponse, int]:
        now = utcnow()
        if session.deep_dive_status != "completed":
            session.deep_dive_status = "completed"
            session.revision += 1
            session.updated_at = now
            await db.flush()
        state = self._state(session, probes, turns, interviewer)
        _add_idempotency(
            db,
            idempotency_key,
            GENERATE_OPERATION,
            request_hash,
            200,
            _state_json(state),
            now,
        )
        try:
            await db.commit()
        except IntegrityError as exc:
            status_code, body = await _replay_after_race(
                db, exc, idempotency_key, GENERATE_OPERATION, request_hash
            )
            return _replay_state(body), status_code
        return state, 200

    # -- loaders and conversion ----------------------------------------

    async def _session(
        self, db: AsyncSession, session_id: str
    ) -> InterviewSession:
        session = await db.get(InterviewSession, session_id)
        if session is None:
            raise DeepDiveSessionNotFoundError(session_id)
        return session

    def _profiles(
        self, session: InterviewSession
    ) -> tuple[ProblemProfile, InterviewerProfile]:
        try:
            profile = self._get_profile(session.problem_id)
        except UnknownProblemError:
            raise DeepDiveProfileMismatchError(session.problem_id) from None
        if (
            profile.problem_version != session.problem_version
            or profile.knowledge_profile_version
            != session.knowledge_profile_version
        ):
            raise DeepDiveProfileMismatchError(session.problem_id)
        try:
            interviewer = self._get_interviewer(
                session.interviewer_profile_id, session.interviewer_profile_version
            )
        except UnknownInterviewerProfileError:
            raise DeepDiveProfileMismatchError(
                session.interviewer_profile_id
            ) from None
        return profile, interviewer

    def _interviewer(self, session: InterviewSession) -> InterviewerProfile:
        _, interviewer = self._profiles(session)
        return interviewer

    async def _active_probe(
        self, db: AsyncSession, session_id: str, probe_id: str
    ) -> DeepDiveProbe:
        probes = await self._load_probes(db, session_id)
        active = next(
            (probe for probe in probes if probe.status is ProbeStatus.ACTIVE), None
        )
        if active is None or active.probe_id != probe_id:
            raise DeepDiveInvalidStateError(
                "deep_dive.probe_not_active",
                "the requested probe is not the active probe",
            )
        return active

    async def _load_probes(
        self, db: AsyncSession, session_id: str
    ) -> list[DeepDiveProbe]:
        return await load_persisted_probes(db, session_id)

    async def _load_turns(
        self, db: AsyncSession, session_id: str
    ) -> list[DeepDiveTurn]:
        return await load_persisted_turns(db, session_id)

    async def _load_probe_turns(
        self, db: AsyncSession, probe_id: str
    ) -> list[DeepDiveTurn]:
        records = await db.scalars(
            select(DeepDiveTurnRecord)
            .where(DeepDiveTurnRecord.probe_id == probe_id)
            .order_by(DeepDiveTurnRecord.sequence)
        )
        return [_turn_from_record(record) for record in records.all()]

    async def _load_clarifications(
        self, db: AsyncSession, session_id: str
    ) -> list[ClarificationExchange]:
        records = await db.scalars(
            select(ClarificationRecord)
            .where(ClarificationRecord.session_id == session_id)
            .order_by(ClarificationRecord.sequence)
        )
        return [
            ClarificationExchange(
                id=record.id,
                question=record.question,
                answer=record.answer,
                supporting_fact_ids=_load_string_list(record.supporting_fact_ids_json),
            )
            for record in records.all()
        ]

    def _insert_probe(self, db: AsyncSession, probe: DeepDiveProbe) -> None:
        db.add(
            DeepDiveProbeRecord(
                probe_id=probe.probe_id,
                session_id=probe.session_id,
                probe_order=probe.order,
                concern_id=probe.concern_id,
                topic=probe.topic,
                category=probe.category,
                title=probe.title,
                question_text=probe.question_text,
                rationale=probe.rationale,
                references_json=_dump_models(probe.references),
                stress_scenario_id=probe.stress_scenario_id,
                context_snapshot_json=_dump_model(probe.context_snapshot),
                versions_json=_dump_model(probe.versions),
                status=probe.status.value,
                follow_up_count=probe.follow_up_count,
                created_at=probe.created_at,
                updated_at=probe.updated_at,
            )
        )

    def _insert_turn(self, db: AsyncSession, turn: DeepDiveTurn) -> None:
        db.add(
            DeepDiveTurnRecord(
                turn_id=turn.turn_id,
                probe_id=turn.probe_id,
                session_id=turn.session_id,
                sequence=turn.sequence,
                role=turn.role.value,
                content=turn.content,
                operation=turn.operation.value,
                artifact_refs_json=_dump_models(turn.artifact_refs),
                provider=turn.provider,
                model=turn.model,
                prompt_template_version=turn.prompt_template_version,
                created_at=turn.created_at,
            )
        )

    def _state(
        self,
        session: InterviewSession,
        probes: list[DeepDiveProbe],
        turns: list[DeepDiveTurn],
        interviewer: InterviewerProfile,
    ) -> DeepDiveStateResponse:
        active = next(
            (probe for probe in probes if probe.status is ProbeStatus.ACTIVE), None
        )
        return DeepDiveStateResponse(
            session_id=session.id,
            status=session.deep_dive_status,
            revision=session.revision,
            interviewer_profile_id=interviewer.profile_id,
            interviewer_profile_version=interviewer.version,
            max_primary_probes=interviewer.max_primary_probes,
            max_follow_ups_per_probe=interviewer.max_follow_ups_per_probe,
            primary_probes_used=len(probes),
            remaining_primary_probes=max(
                0, interviewer.max_primary_probes - len(probes)
            ),
            active_probe_id=active.probe_id if active is not None else None,
            probes=[
                _probe_view(
                    probe,
                    interviewer,
                    is_active=active is not None
                    and active.probe_id == probe.probe_id,
                )
                for probe in probes
            ],
            turns=[_turn_view(turn) for turn in turns],
        )

    async def _record_and_commit_counts(
        self, db: AsyncSession, violations: Sequence[RuleViolation]
    ) -> None:
        await self._record_rule_counts(db, violations)
        await db.commit()

    async def _record_rule_counts(
        self, db: AsyncSession, violations: Sequence[RuleViolation]
    ) -> None:
        rule_ids = sorted({violation.rule_id for violation in violations})
        for rule_id in rule_ids:
            await increment_counter(db, rule_id)

    async def _record_normalization(
        self, db: AsyncSession, metadata: OperationMetadata
    ) -> None:
        if metadata.normalization_applied:
            await increment_counter(
                db, normalization_counter_key(metadata.operation.value)
            )


async def load_persisted_probes(
    db: AsyncSession, session_id: str
) -> list[DeepDiveProbe]:
    """Load a session's persisted probes for a submitted revision.

    Exposed as a module-level helper so the submission/evaluation slice can
    assemble an immutable ``RevisionSnapshot`` without constructing a provider
    service (spec §9, §10.7).
    """

    records = await db.scalars(
        select(DeepDiveProbeRecord)
        .where(DeepDiveProbeRecord.session_id == session_id)
        .order_by(DeepDiveProbeRecord.probe_order)
    )
    return [_probe_from_record(record) for record in records.all()]


async def load_persisted_turns(
    db: AsyncSession, session_id: str
) -> list[DeepDiveTurn]:
    """Load a session's persisted turns in stable probe/sequence order."""

    records = await db.scalars(
        select(DeepDiveTurnRecord)
        .where(DeepDiveTurnRecord.session_id == session_id)
        .order_by(DeepDiveTurnRecord.created_at, DeepDiveTurnRecord.sequence)
    )
    probe_order = {
        record.probe_id: record.probe_order
        for record in (
            await db.scalars(
                select(DeepDiveProbeRecord).where(
                    DeepDiveProbeRecord.session_id == session_id
                )
            )
        ).all()
    }
    turns = [_turn_from_record(record) for record in records.all()]
    turns.sort(
        key=lambda turn: (
            probe_order.get(turn.probe_id, 0),
            turn.sequence,
            turn.turn_id,
        )
    )
    return turns


def _probe_from_record(record: DeepDiveProbeRecord) -> DeepDiveProbe:
    return DeepDiveProbe(
        schema_version=DEEP_DIVE_PROBE_SCHEMA_VERSION,
        probe_id=record.probe_id,
        session_id=record.session_id,
        order=record.probe_order,
        concern_id=record.concern_id,
        topic=record.topic,
        category=record.category,
        title=record.title,
        question_text=record.question_text,
        rationale=record.rationale,
        references=_load_models(record.references_json),
        stress_scenario_id=record.stress_scenario_id,
        context_snapshot=ProbeContextSnapshot.model_validate_json(
            record.context_snapshot_json
        ),
        versions=ProbeVersionMetadata.model_validate_json(record.versions_json),
        status=ProbeStatus(record.status),
        follow_up_count=record.follow_up_count,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _turn_from_record(record: DeepDiveTurnRecord) -> DeepDiveTurn:
    return DeepDiveTurn(
        schema_version=DEEP_DIVE_TURN_SCHEMA_VERSION,
        turn_id=record.turn_id,
        probe_id=record.probe_id,
        session_id=record.session_id,
        sequence=record.sequence,
        role=TurnRole(record.role),
        content=record.content,
        created_at=record.created_at,
        operation=TurnOperation(record.operation),
        artifact_refs=_load_models(record.artifact_refs_json),
        provider=record.provider,
        model=record.model,
        prompt_template_version=record.prompt_template_version,
    )


def _probe_view(
    probe: DeepDiveProbe, interviewer: InterviewerProfile, *, is_active: bool
) -> ProbeView:
    return ProbeView(
        probe_id=probe.probe_id,
        order=probe.order,
        concern_id=probe.concern_id,
        topic=probe.topic,
        category=probe.category,
        title=probe.title,
        question_text=probe.question_text,
        references=list(probe.references),
        stress_scenario_id=probe.stress_scenario_id,
        is_hypothetical=probe.stress_scenario_id is not None,
        status=probe.status,
        follow_up_count=probe.follow_up_count,
        remaining_follow_ups=max(
            0, interviewer.max_follow_ups_per_probe - probe.follow_up_count
        )
        if is_active
        else 0,
        created_at=probe.created_at,
        updated_at=probe.updated_at,
    )


def _turn_view(turn: DeepDiveTurn) -> TurnView:
    return TurnView(
        turn_id=turn.turn_id,
        probe_id=turn.probe_id,
        sequence=turn.sequence,
        role=turn.role,
        content=turn.content,
        operation=turn.operation,
        artifact_refs=list(turn.artifact_refs),
        created_at=turn.created_at,
    )


def _load_artifacts(session: InterviewSession) -> SnapshotArtifacts:
    return SnapshotArtifacts.model_validate_json(session.artifacts_json)


def _load_graph(session: InterviewSession) -> GraphDocument:
    return GraphDocument.model_validate_json(session.graph_document_json)


def _dump_model(model: Any) -> str:
    return json.dumps(
        model.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )


def _dump_models(models: Iterable[Any]) -> str:
    return json.dumps(
        [model.model_dump(mode="json") for model in models],
        sort_keys=True,
        separators=(",", ":"),
    )


def _load_models(raw: str) -> list[ArtifactRef]:
    try:
        parsed = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(parsed, list):
        return []
    return [ArtifactRef.model_validate(item) for item in parsed]


def _load_string_list(raw: str) -> list[str]:
    try:
        parsed = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, str)]


def _request_hash(payload: object) -> str:
    return sha256_hex(canonical_json(payload))


def _state_json(state: DeepDiveStateResponse) -> str:
    return json.dumps(
        state.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )


def _replay_state(body: str) -> DeepDiveStateResponse:
    return DeepDiveStateResponse.model_validate_json(body)


def _pending_turn_id(body: str) -> str | None:
    try:
        parsed = json.loads(body)
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    turn_id = parsed.get("turn_id")
    return turn_id if isinstance(turn_id, str) and turn_id else None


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
        raise DeepDiveIdempotencyConflictError(key)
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


async def _finalize_idempotency(
    db: AsyncSession,
    key: str | None,
    operation: str,
    request_hash: str,
    status_code: int,
    response_json: str,
    created_at: datetime,
) -> None:
    """Update the pending record committed with a candidate turn, or add one."""

    if not key:
        return
    record = await db.get(IdempotencyRecord, key)
    if record is None:
        _add_idempotency(
            db,
            key,
            operation,
            request_hash,
            status_code,
            response_json,
            created_at,
        )
        return
    if record.operation != operation or record.request_hash != request_hash:
        raise DeepDiveIdempotencyConflictError(key)
    record.status_code = status_code
    record.response_json = response_json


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
        raise DeepDiveIdempotencyConflictError(key)
    return record.status_code, record.response_json

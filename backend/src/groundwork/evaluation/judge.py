"""Real headless judge runtime (spec §4, §10.6-§10.10).

The runner builds the frozen ``JudgeInput`` from the immutable revision, sends
it through the gateway's ``evaluate_revision`` operation, then applies the tier-1
checks the gateway cannot do because they depend on the revision: the criterion
set must match the rubric, and every evidence item must resolve against the
revision's ``DesignContextProjection`` under the versioned excerpt normalization.

Failure behavior follows spec §10.9-§10.10:

* Malformed structured output gets the gateway's single constrained repair.
* A tier-1 criterion failure gets one constrained domain repair, then a
  recoverable error; the model is never asked to repair indefinitely.
* Evidence that still fails anchoring after repair is removed, and the removal
  and normalization-rescue counts are returned so the weakening is recorded, not
  silent. Criterion failures fail closed instead.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from groundwork.catalog.profile import ProblemProfile
from groundwork.catalog.profile import RubricCriterion as ProfileRubricCriterion
from groundwork.contracts import (
    CriterionResult,
    DesignContextProjection,
    JudgeInput,
    JudgeOutput,
    JudgeProblemContext,
    RevisionSnapshot,
    Rubric,
    RubricCriterion,
    StaticFinding,
    build_design_context_projection,
    check_evidence,
)
from groundwork.evaluation.errors import (
    EvaluationProviderError,
    EvaluationValidationError,
)
from groundwork.evaluation.prompt import (
    MAX_JUDGE_TOKENS,
    build_judge_messages,
    build_judge_repair_messages,
)
from groundwork.llm_gateway import (
    GatewayError,
    LLMGateway,
    ModelMessage,
    ModelTarget,
    OperationMetadata,
    OperationResult,
)

EVALUATION_SCHEMA_VERSION = 1

_CRITERION_UNKNOWN = "criterion.unknown"
_CRITERION_DUPLICATE = "criterion.duplicate"
_CRITERION_MISSING = "criterion.missing"
_EVIDENCE_REJECTED = "evidence.rejected"

TargetResolver = Callable[[], Awaitable[ModelTarget]]


@dataclass(frozen=True)
class EvidenceStats:
    """What happened to the judge's evidence items during tier-1 anchoring.

    ``removed`` is the count of items that still failed anchoring after the
    single repair and were dropped before persistence. ``normalization_rescued``
    is the count accepted only because of the versioned normalization. Both are
    recorded so evidence weakening is observable (spec §10.10, §10.11).
    """

    total: int
    retained: int
    removed: int
    normalization_rescued: int
    repair_attempted: bool


@dataclass(frozen=True)
class JudgeRun:
    output: JudgeOutput
    metadata: OperationMetadata
    evidence_stats: EvidenceStats


@dataclass(frozen=True)
class _Validation:
    criterion_violations: list[str]
    evidence_violations: list[str]
    total_evidence: int
    retained_evidence: int
    normalization_rescued: int

    @property
    def has_failures(self) -> bool:
        return bool(self.criterion_violations or self.evidence_violations)


def build_projection(snapshot: RevisionSnapshot) -> DesignContextProjection:
    """Build the revision's projection exactly as the judge reads it."""

    artifacts = snapshot.artifacts
    return build_design_context_projection(
        graph=snapshot.graph_document,
        functional_requirements=artifacts.functional_requirements,
        non_functional_requirements=artifacts.non_functional_requirements,
        assumptions=artifacts.assumptions,
        estimates=artifacts.estimates,
        entities=artifacts.entities,
        api_operations=artifacts.api_operations,
        data_flow=artifacts.data_flow,
        clarifications=snapshot.clarifications,
        deep_dive_turns=snapshot.deep_dive_turns,
    )


def build_judge_input(
    snapshot: RevisionSnapshot,
    projection: DesignContextProjection,
    profile: ProblemProfile,
    findings: list[StaticFinding],
    check_kind_set_version: str,
) -> JudgeInput:
    """Assemble the frozen judge input, mapping the profile rubric for the model.

    The rubric criterion's free-text ``guidance`` carries the problem-specific
    evidence expectation and the pass/partial/fail definitions authored in the
    catalog profile, so the judge sees the full rubric without a contract change.
    """

    _ = snapshot  # The projection already derives every candidate field.
    rubric = Rubric(
        rubric_id=profile.rubric_id,
        version=profile.rubric_version,
        criteria=[
            RubricCriterion(
                criterion_id=criterion.id,
                dimension=criterion.dimension,
                title=criterion.id,
                guidance=_rubric_guidance(criterion),
            )
            for criterion in profile.rubric_criteria
        ],
    )
    return JudgeInput(
        problem=JudgeProblemContext(
            problem_id=profile.problem_id,
            problem_version=profile.problem_version,
            public_prompt=profile.public_prompt,
            difficulty=profile.difficulty.value,
        ),
        design_context=projection,
        rubric=rubric,
        static_findings=findings,
        check_kind_set_version=check_kind_set_version,
    )


def _rubric_guidance(criterion: ProfileRubricCriterion) -> str:
    return (
        f"{criterion.description}\n"
        f"Evidence expected: {criterion.evidence_expected}\n"
        f"Pass: {criterion.pass_looks_like}\n"
        f"Partial: {criterion.partial_looks_like}\n"
        f"Fail: {criterion.fail_looks_like}"
    )


class JudgeRunner:
    """Runs one real evaluation through the gateway over a resolved target."""

    def __init__(
        self,
        gateway: LLMGateway,
        resolve_target: TargetResolver,
    ) -> None:
        self._gateway = gateway
        self._resolve_target = resolve_target

    async def evaluate(
        self,
        *,
        snapshot: RevisionSnapshot,
        projection: DesignContextProjection,
        profile: ProblemProfile,
        findings: list[StaticFinding],
        check_kind_set_version: str,
    ) -> JudgeRun:
        judge_input = build_judge_input(
            snapshot, projection, profile, findings, check_kind_set_version
        )
        messages = build_judge_messages(judge_input)
        rubric_ids = [criterion.criterion_id for criterion in judge_input.rubric.criteria]

        target = await self._resolve_target()
        first = await self._call(target, messages, allow_repair=True)
        validation = _validate(first.value, projection, rubric_ids)

        repair_attempted = False
        chosen = first
        if validation.has_failures:
            repair_attempted = True
            repair_messages = build_judge_repair_messages(
                messages,
                first.value,
                [*validation.criterion_violations, *validation.evidence_violations],
            )
            chosen = await self._call(target, repair_messages, allow_repair=False)
            validation = _validate(chosen.value, projection, rubric_ids)

        if validation.criterion_violations:
            raise EvaluationValidationError(validation.criterion_violations)

        stats = EvidenceStats(
            total=validation.total_evidence,
            retained=validation.retained_evidence,
            removed=validation.total_evidence - validation.retained_evidence,
            normalization_rescued=validation.normalization_rescued,
            repair_attempted=repair_attempted,
        )
        return JudgeRun(
            output=chosen.value, metadata=chosen.metadata, evidence_stats=stats
        )

    async def _call(
        self,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        *,
        allow_repair: bool,
    ) -> OperationResult[JudgeOutput]:
        try:
            return await self._gateway.evaluate_revision(
                target,
                messages,
                temperature=0.0,
                max_tokens=MAX_JUDGE_TOKENS,
                allow_repair=allow_repair,
            )
        except GatewayError as exc:
            raise EvaluationProviderError(exc.category, exc.public_message) from None


def _validate(
    output: JudgeOutput,
    projection: DesignContextProjection,
    rubric_ids: list[str],
) -> _Validation:
    rubric_set = set(rubric_ids)
    seen: set[str] = set()
    criterion_violations: list[str] = []
    evidence_violations: list[str] = []
    total_evidence = 0
    retained_evidence = 0
    normalization_rescued = 0

    for criterion in output.criteria:
        if criterion.criterion_id not in rubric_set:
            criterion_violations.append(
                f"{_CRITERION_UNKNOWN}: {criterion.criterion_id}"
            )
        elif criterion.criterion_id in seen:
            criterion_violations.append(
                f"{_CRITERION_DUPLICATE}: {criterion.criterion_id}"
            )
        seen.add(criterion.criterion_id)
        checked = _check_criterion_evidence(criterion, projection)
        total_evidence += checked.total
        retained_evidence += checked.retained
        normalization_rescued += checked.rescued
        evidence_violations.extend(checked.violations)

    for rubric_id in rubric_ids:
        if rubric_id not in seen:
            criterion_violations.append(f"{_CRITERION_MISSING}: {rubric_id}")

    return _Validation(
        criterion_violations=criterion_violations,
        evidence_violations=evidence_violations,
        total_evidence=total_evidence,
        retained_evidence=retained_evidence,
        normalization_rescued=normalization_rescued,
    )


@dataclass(frozen=True)
class _CriterionEvidenceCheck:
    total: int
    retained: int
    rescued: int
    violations: list[str]


def _check_criterion_evidence(
    criterion: CriterionResult,
    projection: DesignContextProjection,
) -> _CriterionEvidenceCheck:
    retained = 0
    rescued = 0
    violations: list[str] = []
    for item in criterion.evidence:
        check = check_evidence(projection, item)
        if check.ok and check.display_text is not None:
            retained += 1
            if check.normalization_rescued:
                rescued += 1
            continue
        reason = check.reason or "unanchored"
        violations.append(f"{_EVIDENCE_REJECTED}: {criterion.criterion_id}: {reason}")
    return _CriterionEvidenceCheck(
        total=len(criterion.evidence),
        retained=retained,
        rescued=rescued,
        violations=violations,
    )

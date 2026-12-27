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
from dataclasses import dataclass, replace
from enum import StrEnum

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
    ProviderRegistry,
    RepairContinuation,
)

EVALUATION_SCHEMA_VERSION = 1

#: Per-attempt provider timeout for the judge call. High-reasoning calls with
#: the model's larger output budget can take longer than the gateway's 60 s
#: default; the judge is a batch operation, so it allows a wider bound.
JUDGE_TIMEOUT_SECONDS = 300.0

_CRITERION_UNKNOWN = "criterion.unknown"
_CRITERION_DUPLICATE = "criterion.duplicate"
_CRITERION_MISSING = "criterion.missing"
_EVIDENCE_REJECTED = "evidence.rejected"

TargetResolver = Callable[[], Awaitable[ModelTarget]]


class JudgeCallStructure(StrEnum):
    """How the judge splits one evaluation into provider calls (ADR 0006).

    ``ONE_CALL`` sends the whole rubric in a single structured request.
    ``PER_DIMENSION`` sends one request per top-level rubric dimension and
    merges the validated criterion results. Both shapes go through the same
    ``evaluate_revision`` gateway operation and the same tier-1 validation.
    """

    ONE_CALL = "one_call"
    PER_DIMENSION = "per_dimension"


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
    #: Logical ``evaluate_revision`` invocations, including domain repairs.
    calls: int = 1
    call_structure: JudgeCallStructure = JudgeCallStructure.ONE_CALL


@dataclass(frozen=True)
class JudgeGenerationSettings:
    """The model-aware completion budget and reasoning effort for one call.

    Reasoning models spend completion tokens on their thinking chain, so the
    judge must not run them under the 4,096-token budget that is enough for a
    non-reasoning model. Both values are derived from the selected model's
    registry capability data, with explicit overrides for calibration.
    """

    max_output_tokens: int
    reasoning_effort: str | None


def judge_generation_settings(
    target: ModelTarget,
    registry: ProviderRegistry,
    *,
    max_output_tokens: int | None = None,
    reasoning_effort: str | None = None,
) -> JudgeGenerationSettings:
    """Derive the judge call shape for ``target`` from registry capabilities.

    An explicit override wins. Otherwise the model's recorded capability data
    supplies the budget and effort, and a model with no capability data keeps
    ``MAX_JUDGE_TOKENS`` and no effort. A resolved target that already carries
    an effort (the calibration runner pins one) also wins over the registry.
    """

    provider = registry.find(target.provider_id)
    derived_budget = provider.max_output_tokens(target.model) if provider else None
    derived_effort = provider.reasoning_effort(target.model) if provider else None
    return JudgeGenerationSettings(
        max_output_tokens=max_output_tokens or derived_budget or MAX_JUDGE_TOKENS,
        reasoning_effort=reasoning_effort or target.reasoning_effort or derived_effort,
    )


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
        *,
        call_structure: JudgeCallStructure = JudgeCallStructure.ONE_CALL,
        max_output_tokens: int | None = None,
        reasoning_effort: str | None = None,
    ) -> None:
        if max_output_tokens is not None and max_output_tokens < 1:
            raise ValueError("max_output_tokens must be positive")
        self._gateway = gateway
        self._resolve_target = resolve_target
        self._call_structure = call_structure
        self._max_output_tokens = max_output_tokens
        self._reasoning_effort = reasoning_effort

    @property
    def call_structure(self) -> JudgeCallStructure:
        return self._call_structure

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
        target = await self._resolve_target()
        settings = judge_generation_settings(
            target,
            self._gateway.registry,
            max_output_tokens=self._max_output_tokens,
            reasoning_effort=self._reasoning_effort,
        )
        if target.reasoning_effort != settings.reasoning_effort:
            target = target.model_copy(
                update={"reasoning_effort": settings.reasoning_effort}
            )
        if self._call_structure is JudgeCallStructure.PER_DIMENSION:
            return await self._evaluate_per_dimension(
                judge_input, projection, target, settings
            )
        return await self._evaluate_one_call(
            judge_input, projection, target, settings
        )

    async def _evaluate_one_call(
        self,
        judge_input: JudgeInput,
        projection: DesignContextProjection,
        target: ModelTarget,
        settings: JudgeGenerationSettings,
    ) -> JudgeRun:
        messages = build_judge_messages(judge_input)
        rubric_ids = [criterion.criterion_id for criterion in judge_input.rubric.criteria]

        first = await self._call(
            target, messages, settings=settings, allow_repair=True
        )
        calls = 1
        validation = _validate(first.value, projection, rubric_ids)

        repair_attempted = False
        chosen = first
        if validation.has_failures:
            repair_attempted = True
            calls += 1
            repair_messages = build_judge_repair_messages(
                messages,
                first.value,
                [*validation.criterion_violations, *validation.evidence_violations],
            )
            chosen = await self._call(
                target,
                repair_messages,
                settings=settings,
                allow_repair=False,
                repair_attempted=True,
                repair_continuation=first.repair_continuation,
            )
            validation = _validate(chosen.value, projection, rubric_ids)

        if validation.criterion_violations:
            raise EvaluationValidationError(
                validation.criterion_violations,
                repair_attempted=(
                    repair_attempted
                    or first.metadata.repair_attempted
                    or chosen.metadata.repair_attempted
                ),
            )

        stats = EvidenceStats(
            total=validation.total_evidence,
            retained=validation.retained_evidence,
            removed=validation.total_evidence - validation.retained_evidence,
            normalization_rescued=validation.normalization_rescued,
            repair_attempted=repair_attempted,
        )
        transport_repair = (
            first.metadata.repair_attempted or chosen.metadata.repair_attempted
        )
        return JudgeRun(
            output=chosen.value,
            metadata=replace(chosen.metadata, repair_attempted=transport_repair),
            evidence_stats=stats,
            calls=calls,
            call_structure=JudgeCallStructure.ONE_CALL,
        )

    async def _evaluate_per_dimension(
        self,
        judge_input: JudgeInput,
        projection: DesignContextProjection,
        target: ModelTarget,
        settings: JudgeGenerationSettings,
    ) -> JudgeRun:
        results: dict[str, CriterionResult] = {}
        total_calls = 0
        repair_attempted = False
        gateway_repair = False
        total_evidence = 0
        retained_evidence = 0
        normalization_rescued = 0
        last_metadata: OperationMetadata | None = None

        for _dimension, criteria in _criteria_by_dimension(judge_input):
            scoped = judge_input.model_copy(
                update={
                    "rubric": judge_input.rubric.model_copy(
                        update={"criteria": criteria}
                    )
                }
            )
            messages = build_judge_messages(scoped)
            rubric_ids = [criterion.criterion_id for criterion in criteria]

            first = await self._call(
                target,
                messages,
                settings=settings,
                allow_repair=True,
                repair_attempted=repair_attempted or gateway_repair,
            )
            total_calls += 1
            validation = _validate(first.value, projection, rubric_ids)
            chosen = first
            if validation.has_failures:
                repair_attempted = True
                total_calls += 1
                repair_messages = build_judge_repair_messages(
                    messages,
                    first.value,
                    [
                        *validation.criterion_violations,
                        *validation.evidence_violations,
                    ],
                )
                chosen = await self._call(
                    target,
                    repair_messages,
                    settings=settings,
                    allow_repair=False,
                    repair_attempted=True,
                    repair_continuation=first.repair_continuation,
                )
                validation = _validate(chosen.value, projection, rubric_ids)

            if validation.criterion_violations:
                raise EvaluationValidationError(
                    validation.criterion_violations,
                    repair_attempted=(
                        repair_attempted
                        or first.metadata.repair_attempted
                        or chosen.metadata.repair_attempted
                    ),
                )

            for criterion in chosen.value.criteria:
                results[criterion.criterion_id] = criterion
            total_evidence += validation.total_evidence
            retained_evidence += validation.retained_evidence
            normalization_rescued += validation.normalization_rescued
            gateway_repair = (
                gateway_repair
                or first.metadata.repair_attempted
                or chosen.metadata.repair_attempted
            )
            last_metadata = chosen.metadata

        if last_metadata is None:  # pragma: no cover - the rubric is never empty
            raise EvaluationValidationError(
                ["criterion.missing"],
                repair_attempted=repair_attempted or gateway_repair,
            )

        rubric_order = [
            criterion.criterion_id for criterion in judge_input.rubric.criteria
        ]
        missing = [criterion_id for criterion_id in rubric_order if criterion_id not in results]
        if missing:
            raise EvaluationValidationError(
                [f"{_CRITERION_MISSING}: {criterion_id}" for criterion_id in missing],
                repair_attempted=repair_attempted or gateway_repair,
            )

        merged = JudgeOutput(
            criteria=[results[criterion_id] for criterion_id in rubric_order]
        )
        stats = EvidenceStats(
            total=total_evidence,
            retained=retained_evidence,
            removed=total_evidence - retained_evidence,
            normalization_rescued=normalization_rescued,
            repair_attempted=repair_attempted,
        )
        return JudgeRun(
            output=merged,
            metadata=replace(last_metadata, repair_attempted=gateway_repair),
            evidence_stats=stats,
            calls=total_calls,
            call_structure=JudgeCallStructure.PER_DIMENSION,
        )

    async def _call(
        self,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        *,
        settings: JudgeGenerationSettings,
        allow_repair: bool,
        repair_attempted: bool = False,
        repair_continuation: RepairContinuation | None = None,
    ) -> OperationResult[JudgeOutput]:
        try:
            return await self._gateway.evaluate_revision(
                target,
                messages,
                temperature=0.0,
                max_tokens=settings.max_output_tokens,
                allow_repair=allow_repair,
                repair_continuation=repair_continuation,
                timeout_seconds=JUDGE_TIMEOUT_SECONDS,
            )
        except GatewayError as exc:
            raise EvaluationProviderError(
                exc.category,
                exc.public_message,
                repair_attempted=repair_attempted or exc.repair_attempted,
            ) from None


def _criteria_by_dimension(
    judge_input: JudgeInput,
) -> list[tuple[str, list[RubricCriterion]]]:
    """Group rubric criteria by their top-level dimension, in rubric order."""

    groups: dict[str, list[RubricCriterion]] = {}
    for criterion in judge_input.rubric.criteria:
        groups.setdefault(criterion.dimension, []).append(criterion)
    return list(groups.items())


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

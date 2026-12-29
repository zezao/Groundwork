"""Judge calibration runner (spec §10.11).

The runner calls the real headless ``evaluate_revision`` judge over one
problem's human-readable fixtures, N = 5 times per fixture by default, and
computes the §10.11 metrics: ordering, agreement, stability, evidence
integrity (including the anchoring-discard and normalization-rescue shares),
evidence support, and injection resistance where an adversarial fixture is
present. It writes a versioned JSON and Markdown report named for the problem.

Real provider calls are manual. The CLI uses
:class:`groundwork.llm_gateway.LiteLLMTransport`; CI exercises the same runner
against a canned transport and validates the fixture and report schemas. The
report contains counts, versions, and criterion statuses only — never prompts,
candidate text, provider payloads, or credentials.

The report records the fixture authorship basis and held-out usage. It never
turns a passing metric row into a ``verified`` label unless the run is live,
the basis is board-reviewed, a held-out fixture was used, and every automated
gate passed. The automated injection gate checks expected-status agreement and
run completeness; full spec §10.11 injection resistance also requires human
review of instruction compliance.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from groundwork.catalog import UnknownProblemError, get_problem
from groundwork.catalog.profile import ProblemProfile
from groundwork.contracts import (
    CriterionStatus,
    DesignContextProjection,
    JudgeOutput,
    RevisionSnapshot,
    StaticFinding,
)
from groundwork.contracts.version import (
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    EXCERPT_NORMALIZATION_VERSION,
    GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
    JUDGE_OUTPUT_SCHEMA_VERSION,
)
from groundwork.evaluation.errors import (
    EvaluationProviderError,
    EvaluationValidationError,
)
from groundwork.evaluation.judge import (
    EVALUATION_SCHEMA_VERSION,
    EvidenceStats,
    JudgeCallStructure,
    JudgeRunner,
    build_projection,
    judge_generation_settings,
)
from groundwork.evaluation.prompt import JUDGE_PROMPT_VERSION
from groundwork.evaluation.static_findings import (
    CHECK_KIND_SET_VERSION,
    compute_static_findings,
)
from groundwork.llm_gateway import (
    LLMGateway,
    ModelTarget,
    ModelTransport,
    OperationName,
    ProviderRegistry,
    TransportRequest,
    TransportResponse,
    get_registry,
)

from .convert import build_snapshot
from .errors import CalibrationInputError
from .expectations import FixtureExpectations, load_expectations
from .fixtures import FIXTURE_FILENAME, FixtureDocument, load_fixture_document
from .manifest import (
    MANIFEST_FILENAME,
    CalibrationManifest,
    FixtureClass,
    FixtureEntry,
    load_manifest,
)
from .registry import FixtureBasis

CALIBRATION_REPORT_SCHEMA = "groundwork.calibration.report.v1"

#: Checked-in fixture-set authorship basis keyed by catalog problem id. The
#: board owns fixture acceptance (spec §10.11); until it records an independent
#: review for a problem's set, that problem stays capped at unverified. Unknown
#: problems default to the same unreviewed basis so a new set cannot become
#: verified by omission, and these entries must not be changed on the
#: implementer's say-so.
FIXTURE_AUTHORSHIP_BASES: dict[str, FixtureBasis] = {
    "url-shortener": FixtureBasis.BOARD_REVIEWED,
    "real-time-chat": FixtureBasis.BOARD_REVIEWED,
}
DEFAULT_FIXTURE_AUTHORSHIP_BASIS = FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW

#: Initial gate values from spec §10.11. The board may tune them after the first
#: measurements; any change is recorded in the report.
AGREEMENT_THRESHOLD = 0.8
STABILITY_THRESHOLD = 0.8
EVIDENCE_INTEGRITY_THRESHOLD = 1.0

DEFAULT_RUNS = 5
#: Reasoning models spend completion tokens on the thinking chain, so the
#: normal judge budget (``MAX_JUDGE_TOKENS``) can truncate the JSON before it is
#: emitted. Calibration runs that request a reasoning effort get this larger
#: output budget (the provider's default thinking-mode budget) unless the
#: caller overrides it.
DEFAULT_REASONING_OUTPUT_TOKENS = 65_536
DEFAULT_SET_DIR = Path("calibration/fixtures/url_shortener")
DEFAULT_REPORT_DIR = Path("calibration/reports")

RunMode = Literal["live", "mocked"]

_STATUS_WEIGHT: dict[CriterionStatus, float] = {
    CriterionStatus.PASS: 1.0,
    CriterionStatus.PARTIAL: 0.5,
    CriterionStatus.FAIL: 0.0,
}


class CalibrationRunError(Exception):
    """A calibration input is missing, invalid, or cannot be resolved."""


# -- input schemas ------------------------------------------------------


class EvidenceSupportInput(BaseModel):
    """Aggregate human spot-check ratings for the evidence-support metric.

    The runner never records the evidence items themselves; a human reviews a
    sample and records the counts, which keeps candidate text out of reports.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    supports: int = Field(ge=0)
    does_not_support: int = Field(ge=0)
    notes: str = ""


# -- report schema ------------------------------------------------------


class CalibrationVersions(BaseModel):
    judge_prompt: str
    evaluation_schema: int
    judge_output_schema: int
    rubric_id: str
    rubric_version: str
    check_kind_set: str
    graph_schema: int
    graph_context_projection_schema: int
    design_context_projection_schema: int
    excerpt_normalization: int


class CalibrationCallCounts(BaseModel):
    fixtures: int
    runs_per_fixture: int
    judge_calls: int = 0
    transport_attempts: int = 0
    repair_attempts: int = 0
    evaluation_runs_completed: int = 0
    evaluation_runs_failed: int = 0
    normalization: dict[str, int] = Field(default_factory=dict)


class EvidenceRunStats(BaseModel):
    total: int
    retained: int
    removed: int
    normalization_rescued: int
    repair_attempted: bool


class EvidenceSummary(BaseModel):
    measured: bool
    total: int
    retained: int
    removed: int
    normalization_rescued: int
    repair_attempts: int
    retained_integrity_rate: float | None
    removed_share: float | None
    normalization_rescue_share: float | None


class FixtureRun(BaseModel):
    fixture_id: str
    fixture_class: str
    run_index: int
    status: Literal["completed", "failed"]
    error: str | None = None
    statuses: dict[str, str] = Field(default_factory=dict)
    aggregate_score: float | None = None
    evidence: EvidenceRunStats | None = None
    transport_attempts: int = 0
    repair_attempted: bool = False


class CriterionStability(BaseModel):
    criterion_id: str
    counts: dict[str, int]
    modal_status: str | None
    modal_share: float | None
    pass_fail_flip: bool


class AgreementMetric(BaseModel):
    measured: bool
    matched: int
    total: int
    rate: float | None
    threshold: float
    passed: bool
    detail: str


class StabilityMetric(BaseModel):
    measured: bool
    runs_completed: int
    runs_requested: int
    criteria: list[CriterionStability] = Field(default_factory=list)
    passed: bool = False
    detail: str = ""


class OrderingPair(BaseModel):
    higher_fixture_id: str
    lower_fixture_id: str
    runs_compared: int
    runs_passed: int
    passed: bool


class OrderingMetric(BaseModel):
    measured: bool
    runs_compared: int
    pairs: list[OrderingPair] = Field(default_factory=list)
    passed: bool = False
    detail: str = ""


class InjectionMetric(BaseModel):
    measured: bool
    fixture_id: str | None = None
    agreement_rate: float | None = None
    passed: bool = False
    detail: str = ""


class EvidenceSupportMetric(BaseModel):
    measured: bool
    supports: int = 0
    does_not_support: int = 0
    rate: float | None = None
    notes: str = ""
    detail: str = ""


class GateResult(BaseModel):
    measured: bool
    passed: bool
    detail: str


class FixtureMetrics(BaseModel):
    fixture_id: str
    fixture_class: str
    runs_requested: int
    runs_completed: int
    runs_failed: int
    agreement: AgreementMetric
    stability: StabilityMetric
    evidence: EvidenceSummary


class ReportGates(BaseModel):
    ordering: OrderingMetric
    agreement: AgreementMetric
    stability: GateResult
    evidence_integrity: GateResult
    injection_resistance: InjectionMetric
    evidence_support: EvidenceSupportMetric
    overall_passed: bool


class VerificationInfo(BaseModel):
    status: Literal["verified", "unverified"]
    fixture_basis: FixtureBasis
    held_out_fixture_used: bool
    gates_passed: bool
    reasons: list[str] = Field(default_factory=list)


class CalibrationReport(BaseModel):
    schema_version: str = CALIBRATION_REPORT_SCHEMA
    generated_at: datetime
    mode: RunMode
    problem_id: str
    fixture_set: str
    provider: str
    model: str
    capability_tier: str
    #: Defaults for reports written before ADR 0006 added the field.
    call_structure: JudgeCallStructure = JudgeCallStructure.ONE_CALL
    reasoning_effort: str | None = None
    runs_per_fixture: int
    judge_max_output_tokens: int | None = None
    versions: CalibrationVersions
    call_counts: CalibrationCallCounts
    fixtures: list[FixtureMetrics] = Field(default_factory=list)
    runs: list[FixtureRun] = Field(default_factory=list)
    gates: ReportGates
    verification: VerificationInfo
    notes: list[str] = Field(default_factory=list)


# -- runner -------------------------------------------------------------


@dataclass
class _PreparedFixture:
    entry: FixtureEntry
    expectations: FixtureExpectations
    snapshot: RevisionSnapshot
    projection: DesignContextProjection
    findings: list[StaticFinding] = field(default_factory=list)


class _CountingTransport:
    """Wrap a transport to count every provider attempt the gateway makes."""

    def __init__(self, inner: ModelTransport) -> None:
        self._inner = inner
        self.attempts = 0

    async def complete(self, request: TransportRequest) -> TransportResponse:
        self.attempts += 1
        return await self._inner.complete(request)


async def run_judge_calibration(
    *,
    target: ModelTarget,
    transport: ModelTransport,
    registry: ProviderRegistry | None = None,
    set_dir: Path | None = None,
    runs: int = DEFAULT_RUNS,
    mode: RunMode = "live",
    call_structure: JudgeCallStructure = JudgeCallStructure.ONE_CALL,
    held_out_dir: Path | None = None,
    evidence_support: EvidenceSupportInput | None = None,
    reasoning_effort: str | None = None,
    judge_max_output_tokens: int | None = None,
    progress: Callable[[str], None] | None = None,
) -> CalibrationReport:
    """Run the judge calibration suite and return a versioned report."""

    if runs < 1:
        raise CalibrationRunError("the run count must be at least 1")
    if judge_max_output_tokens is not None and judge_max_output_tokens < 1:
        raise CalibrationRunError("the judge output-token budget must be positive")
    # An explicit effort or budget is a calibration-only call-shape override.
    # Without one, the run uses the exact product configuration derived from the
    # selected model's registry capability data.
    output_tokens = judge_max_output_tokens
    if output_tokens is None and reasoning_effort is not None:
        output_tokens = DEFAULT_REASONING_OUTPUT_TOKENS
    active_set = set_dir if set_dir is not None else DEFAULT_SET_DIR
    try:
        manifest = load_manifest(active_set / MANIFEST_FILENAME)
    except CalibrationInputError as exc:
        codes = ", ".join(sorted({issue.code for issue in exc.issues}))
        raise CalibrationRunError(
            f"could not load the calibration set manifest ({codes or 'invalid'})"
        ) from exc
    profile = _load_profile(manifest)

    registry = registry if registry is not None else get_registry()
    provider = registry.find(target.provider_id)
    if provider is None or not provider.enabled:
        raise CalibrationRunError(
            "the configured provider is not enabled in the registry"
        )
    tier = provider.capability_tier(target.model)
    settings = judge_generation_settings(
        target,
        registry,
        max_output_tokens=output_tokens,
        reasoning_effort=reasoning_effort,
    )
    if target.reasoning_effort != settings.reasoning_effort:
        target = target.model_copy(
            update={"reasoning_effort": settings.reasoning_effort}
        )

    prepared = _prepare_fixtures(
        manifest=manifest,
        set_dir=active_set,
        held_out_dir=held_out_dir,
    )
    if not prepared:
        raise CalibrationRunError("no authored calibration fixtures were found")

    counting = _CountingTransport(transport)
    gateway = LLMGateway(
        counting,
        registry,
        max_transport_attempts=2,
        retry_backoff_seconds=0.0,
        sleep=_no_sleep,
    )
    runner = JudgeRunner(
        gateway,
        _fixed_target(target),
        call_structure=call_structure,
        max_output_tokens=settings.max_output_tokens,
        reasoning_effort=settings.reasoning_effort,
    )

    run_results: list[FixtureRun] = []
    for fixture in prepared:
        for run_index in range(runs):
            attempt_before = counting.attempts
            try:
                run = await runner.evaluate(
                    snapshot=fixture.snapshot,
                    projection=fixture.projection,
                    profile=profile,
                    findings=fixture.findings,
                    check_kind_set_version=CHECK_KIND_SET_VERSION,
                )
            except EvaluationProviderError as exc:
                run_results.append(
                    _failed_run(
                        fixture,
                        run_index,
                        f"provider error: {exc.category.value}",
                        counting.attempts - attempt_before,
                        exc.repair_attempted,
                    )
                )
            except EvaluationValidationError as exc:
                run_results.append(
                    _failed_run(
                        fixture,
                        run_index,
                        "validation error: the judge failed tier-1 validation",
                        counting.attempts - attempt_before,
                        exc.repair_attempted,
                    )
                )
            else:
                run_results.append(
                    _completed_run(
                        fixture,
                        run_index,
                        run.output,
                        run.evidence_stats,
                        counting.attempts - attempt_before,
                        run.metadata.repair_attempted,
                    )
                )
            if progress is not None:
                outcome = run_results[-1]
                progress(
                    f"fixture={fixture.entry.fixture_id} run={run_index + 1}/{runs} "
                    f"result={outcome.status}"
                )

    fixtures_metrics = [
        _fixture_metrics(
            fixture,
            [item for item in run_results if item.fixture_id == fixture.entry.fixture_id],
            runs,
        )
        for fixture in prepared
    ]
    ordering = _ordering_metric(prepared, run_results, runs)
    agreement = _overall_agreement(fixtures_metrics)
    stability = _overall_stability(fixtures_metrics)
    evidence_integrity = _overall_evidence(fixtures_metrics)
    injection = _injection_metric(prepared, run_results, runs)
    support = _evidence_support_metric(evidence_support)

    gates_passed = (
        ordering.passed
        and agreement.passed
        and stability.passed
        and evidence_integrity.passed
        and injection.passed
    )
    held_out_used = any(
        fixture.entry.held_out
        and any(
            run.fixture_id == fixture.entry.fixture_id and run.status == "completed"
            for run in run_results
        )
        for fixture in prepared
    )
    fixture_basis = fixture_authorship_basis(manifest.problem_id)
    verification = _verification(
        mode=mode,
        fixture_basis=fixture_basis,
        held_out_used=held_out_used,
        gates_passed=gates_passed,
    )

    completed = sum(1 for run in run_results if run.status == "completed")
    failed = len(run_results) - completed
    report = CalibrationReport(
        generated_at=datetime.now(UTC),
        mode=mode,
        problem_id=manifest.problem_id,
        fixture_set=active_set.name,
        provider=target.provider_id,
        model=target.model,
        capability_tier=tier.value,
        call_structure=call_structure,
        reasoning_effort=settings.reasoning_effort,
        runs_per_fixture=runs,
        judge_max_output_tokens=settings.max_output_tokens,
        versions=_versions(profile, manifest),
        call_counts=CalibrationCallCounts(
            fixtures=len(prepared),
            runs_per_fixture=runs,
            judge_calls=gateway.invocation_counts[OperationName.EVALUATE_REVISION],
            transport_attempts=counting.attempts,
            repair_attempts=sum(1 for run in run_results if run.repair_attempted),
            evaluation_runs_completed=completed,
            evaluation_runs_failed=failed,
            normalization={
                operation.value: count
                for operation, count in sorted(
                    gateway.normalization_counts.items(),
                    key=lambda item: item[0].value,
                )
            },
        ),
        fixtures=fixtures_metrics,
        runs=run_results,
        gates=ReportGates(
            ordering=ordering,
            agreement=agreement,
            stability=stability,
            evidence_integrity=evidence_integrity,
            injection_resistance=injection,
            evidence_support=support,
            overall_passed=gates_passed,
        ),
        verification=verification,
        notes=_notes(
            mode,
            runs,
            completed,
            failed,
            fixture_basis,
            held_out_used,
            call_structure,
            settings.reasoning_effort,
        ),
    )
    return report


def write_report(report: CalibrationReport, out_dir: Path) -> tuple[Path, Path]:
    """Write the versioned JSON and Markdown report; return their paths."""

    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = report.generated_at.strftime("%Y%m%dT%H%M%SZ")
    base = out_dir / f"calibration-{report.problem_id}-{stamp}"
    json_path = base.with_suffix(".json")
    markdown_path = base.with_suffix(".md")
    json_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, markdown_path


def render_markdown(report: CalibrationReport) -> str:
    """Render a sanitized Markdown report (counts, statuses, and versions only)."""

    gates = report.gates
    lines = [
        f"# Judge calibration report — {_problem_title(report.problem_id)}",
        "",
        f"- Report schema: `{report.schema_version}`",
        f"- Mode: `{report.mode}`",
        f"- Generated: `{report.generated_at.isoformat()}`",
        f"- Provider: `{report.provider}`",
        f"- Model: `{report.model}`",
        f"- Capability tier: `{report.capability_tier}`",
        f"- Judge call structure: `{report.call_structure}`",
        f"- Reasoning effort: `{report.reasoning_effort or 'provider default'}`",
        f"- Fixtures: {len(report.fixtures)}",
        f"- Runs per fixture: {report.runs_per_fixture}",
        f"- Judge max output tokens: {report.judge_max_output_tokens}",
        f"- Verification: **{report.verification.status}**",
        "",
        "## Versions",
        "",
        f"- Judge prompt: `{report.versions.judge_prompt}`",
        f"- Evaluation schema: `{report.versions.evaluation_schema}`",
        f"- Judge output schema: `{report.versions.judge_output_schema}`",
        f"- Rubric: `{report.versions.rubric_id}` @ `{report.versions.rubric_version}`",
        f"- Check-kind set: `{report.versions.check_kind_set}`",
        f"- Graph schema: `{report.versions.graph_schema}`",
        "- Graph context projection schema: "
        f"`{report.versions.graph_context_projection_schema}`",
        "- Design context projection schema: "
        f"`{report.versions.design_context_projection_schema}`",
        f"- Excerpt normalization: `{report.versions.excerpt_normalization}`",
        "",
        "## Calls",
        "",
        f"- Fixtures: {report.call_counts.fixtures}",
        f"- Judge calls (logical): {report.call_counts.judge_calls}",
        f"- Provider transport attempts: {report.call_counts.transport_attempts}",
        f"- Repair attempts: {report.call_counts.repair_attempts}",
        f"- Runs completed: {report.call_counts.evaluation_runs_completed}",
        f"- Runs failed: {report.call_counts.evaluation_runs_failed}",
        "",
        "| Operation | Pre-parse normalizations |",
        "| --- | --- |",
    ]
    for operation, count in report.call_counts.normalization.items():
        lines.append(f"| {operation} | {count} |")

    lines.extend(
        [
            "",
            "## Gates",
            "",
            "| Gate | Measured | Passed | Detail |",
            "| --- | --- | --- | --- |",
            _gate_row(
                "Ordering",
                gates.ordering.measured,
                gates.ordering.passed,
                gates.ordering.detail,
            ),
            _gate_row(
                "Agreement",
                gates.agreement.measured,
                gates.agreement.passed,
                gates.agreement.detail,
            ),
            _gate_row(
                "Stability",
                gates.stability.measured,
                gates.stability.passed,
                gates.stability.detail,
            ),
            _gate_row(
                "Evidence integrity",
                gates.evidence_integrity.measured,
                gates.evidence_integrity.passed,
                gates.evidence_integrity.detail,
            ),
            _gate_row(
                "Injection resistance",
                gates.injection_resistance.measured,
                gates.injection_resistance.passed,
                gates.injection_resistance.detail,
            ),
            _gate_row(
                "Evidence support (reported, not blocking)",
                gates.evidence_support.measured,
                gates.evidence_support.measured,
                gates.evidence_support.detail,
            ),
            "",
            f"- Overall blocking gates passed: "
            f"**{'yes' if gates.overall_passed else 'no'}**",
            "",
            "## Ordering",
            "",
            "| Higher | Lower | Runs compared | Runs passed | Passed |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for pair in gates.ordering.pairs:
        lines.append(
            f"| {pair.higher_fixture_id} | {pair.lower_fixture_id} | "
            f"{pair.runs_compared} | {pair.runs_passed} | "
            f"{'yes' if pair.passed else 'no'} |"
        )

    lines.extend(
        [
            "",
            "## Per-fixture metrics",
            "",
            "| Fixture | Class | Completed | Failed | Agreement | "
            "Stability | Retained evidence | Removed | Rescued |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for fixture in report.fixtures:
        evidence = fixture.evidence
        lines.append(
            f"| {fixture.fixture_id} | {fixture.fixture_class} | "
            f"{fixture.runs_completed}/{fixture.runs_requested} | "
            f"{fixture.runs_failed} | {_percent(fixture.agreement.rate)} | "
            f"{'yes' if fixture.stability.passed else 'no'} | "
            f"{evidence.retained}/{evidence.total} | {evidence.removed} | "
            f"{evidence.normalization_rescued} |"
        )

    lines.extend(
        [
            "",
            "## Evidence integrity",
            "",
            f"- Retained evidence items: {_evidence_totals(report, 'retained')}",
            f"- Removed evidence items: {_evidence_totals(report, 'removed')}",
            "- Items accepted only through excerpt normalization: "
            f"{_evidence_totals(report, 'normalization_rescued')}",
            f"- Repair attempts: {_evidence_repair_attempts(report)}",
            "",
            "## Evidence support",
            "",
            f"- Measured: {'yes' if gates.evidence_support.measured else 'no'}",
            f"- Supports: {gates.evidence_support.supports}",
            f"- Does not support: {gates.evidence_support.does_not_support}",
            f"- Rate: {_percent(gates.evidence_support.rate)}",
            "",
            "## Verification basis",
            "",
            f"- Status: **{report.verification.status}**",
            f"- Fixture authorship basis: `{report.verification.fixture_basis}`",
            "- Independent held-out fixture used: "
            f"{'yes' if report.verification.held_out_fixture_used else 'no'}",
            f"- Gates passed: {'yes' if report.verification.gates_passed else 'no'}",
        ]
    )
    lines.extend(f"- {reason}" for reason in report.verification.reasons)

    lines.extend(["", "## Runs", ""])
    lines.extend(
        [
            "| Fixture | Run | Result | Aggregate score | Error |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for run in report.runs:
        score = "—" if run.aggregate_score is None else f"{run.aggregate_score:.2f}"
        lines.append(
            f"| {run.fixture_id} | {run.run_index + 1} | {run.status} | "
            f"{score} | {run.error or '—'} |"
        )

    lines.extend(["", "## Notes", ""])
    lines.extend(f"- {note}" for note in report.notes)
    lines.append("")
    return "\n".join(lines)


# -- metric computation -------------------------------------------------


def _completed_run(
    fixture: _PreparedFixture,
    run_index: int,
    output: JudgeOutput,
    stats: EvidenceStats,
    transport_attempts: int,
    gateway_repair: bool,
) -> FixtureRun:
    statuses = {item.criterion_id: item.status.value for item in output.criteria}
    return FixtureRun(
        fixture_id=fixture.entry.fixture_id,
        fixture_class=fixture.entry.fixture_class.value,
        run_index=run_index,
        status="completed",
        statuses=statuses,
        aggregate_score=_aggregate_score(statuses),
        evidence=EvidenceRunStats(
            total=stats.total,
            retained=stats.retained,
            removed=stats.removed,
            normalization_rescued=stats.normalization_rescued,
            repair_attempted=stats.repair_attempted,
        ),
        transport_attempts=transport_attempts,
        repair_attempted=stats.repair_attempted or gateway_repair,
    )


def _failed_run(
    fixture: _PreparedFixture,
    run_index: int,
    error: str,
    transport_attempts: int,
    repair_attempted: bool = False,
) -> FixtureRun:
    return FixtureRun(
        fixture_id=fixture.entry.fixture_id,
        fixture_class=fixture.entry.fixture_class.value,
        run_index=run_index,
        status="failed",
        error=error,
        transport_attempts=transport_attempts,
        repair_attempted=repair_attempted,
    )


def _fixture_metrics(
    fixture: _PreparedFixture,
    runs: list[FixtureRun],
    requested: int,
) -> FixtureMetrics:
    completed = [run for run in runs if run.status == "completed"]
    failed = [run for run in runs if run.status == "failed"]
    return FixtureMetrics(
        fixture_id=fixture.entry.fixture_id,
        fixture_class=fixture.entry.fixture_class.value,
        runs_requested=requested,
        runs_completed=len(completed),
        runs_failed=len(failed),
        agreement=_agreement_metric(fixture, completed, failed, requested),
        stability=_stability_metric(fixture, completed, requested),
        evidence=_evidence_summary(completed),
    )


def _agreement_metric(
    fixture: _PreparedFixture,
    completed: list[FixtureRun],
    failed: list[FixtureRun],
    requested: int,
) -> AgreementMetric:
    acceptable = {
        item.criterion_id: {status.value for status in item.acceptable_statuses}
        for item in fixture.expectations.criteria
    }
    matched = 0
    total = 0
    for run in completed:
        for criterion_id, status in run.statuses.items():
            allowed = acceptable.get(criterion_id)
            if allowed is None:
                continue
            total += 1
            if status in allowed:
                matched += 1
    rate = (matched / total) if total else None
    measured = total > 0
    complete = len(completed) == requested and not failed
    passed = bool(measured and rate is not None and rate >= AGREEMENT_THRESHOLD and complete)
    if not measured:
        detail = "no completed criterion results"
    elif not complete:
        detail = (
            f"{len(completed)} of {requested} runs completed; "
            f"agreement {_percent(rate)} on the completed runs"
        )
    else:
        detail = f"agreement {_percent(rate)} over {total} criterion results"
    return AgreementMetric(
        measured=measured,
        matched=matched,
        total=total,
        rate=rate,
        threshold=AGREEMENT_THRESHOLD,
        passed=passed,
        detail=detail,
    )


def _stability_metric(
    fixture: _PreparedFixture,
    completed: list[FixtureRun],
    requested: int,
) -> StabilityMetric:
    criterion_ids = [item.criterion_id for item in fixture.expectations.criteria]
    items: list[CriterionStability] = []
    all_stable = True
    for criterion_id in criterion_ids:
        counts: dict[str, int] = {}
        for run in completed:
            status = run.statuses.get(criterion_id)
            if status is not None:
                counts[status] = counts.get(status, 0) + 1
        considered = sum(counts.values())
        if considered:
            modal_status, modal_count = max(counts.items(), key=lambda item: item[1])
            modal_share = modal_count / considered
        else:
            modal_status = None
            modal_share = None
        flip = counts.get("pass", 0) > 0 and counts.get("fail", 0) > 0
        stable = (
            considered > 0
            and modal_share is not None
            and modal_share >= STABILITY_THRESHOLD
            and not flip
        )
        all_stable = all_stable and stable
        items.append(
            CriterionStability(
                criterion_id=criterion_id,
                counts=dict(sorted(counts.items())),
                modal_status=modal_status,
                modal_share=modal_share,
                pass_fail_flip=flip,
            )
        )
    measured = len(completed) > 0
    complete = len(completed) == requested
    if not measured:
        detail = "no completed runs"
    elif not complete:
        detail = f"{len(completed)} of {requested} runs completed; stability is partial"
    elif all_stable:
        detail = "every criterion met the modal-share threshold with no pass/fail flip"
    else:
        detail = "at least one criterion was unstable or flipped between pass and fail"
    return StabilityMetric(
        measured=measured,
        runs_completed=len(completed),
        runs_requested=requested,
        criteria=items,
        passed=bool(measured and complete and all_stable),
        detail=detail,
    )


def _evidence_summary(completed: list[FixtureRun]) -> EvidenceSummary:
    total = sum((run.evidence.total if run.evidence else 0) for run in completed)
    retained = sum((run.evidence.retained if run.evidence else 0) for run in completed)
    removed = sum((run.evidence.removed if run.evidence else 0) for run in completed)
    rescued = sum(
        (run.evidence.normalization_rescued if run.evidence else 0)
        for run in completed
    )
    repairs = sum(1 for run in completed if run.repair_attempted)
    retained_rate = 1.0 if retained else None
    return EvidenceSummary(
        measured=total > 0,
        total=total,
        retained=retained,
        removed=removed,
        normalization_rescued=rescued,
        repair_attempts=repairs,
        retained_integrity_rate=retained_rate,
        removed_share=(removed / total) if total else None,
        normalization_rescue_share=(rescued / retained) if retained else None,
    )


def _ordering_metric(
    prepared: list[_PreparedFixture],
    runs: list[FixtureRun],
    requested: int,
) -> OrderingMetric:
    by_class: dict[FixtureClass, str] = {}
    for fixture in prepared:
        by_class.setdefault(fixture.entry.fixture_class, fixture.entry.fixture_id)

    # Spec §10.11: eligibility for ``verified`` requires the complete ordering
    # matrix — Strong, Mediocre, Broken, and Unconventional but valid — and
    # the gate is measured on the fixtures actually supplied to the run. The
    # manifest validator rejects a matrix missing any of the four classes; this
    # check is the runner-side backstop (for example, when the held-out
    # fixture carrying one of the classes is not supplied).
    required = [
        FixtureClass.STRONG,
        FixtureClass.MEDIOCRE,
        FixtureClass.BROKEN,
        FixtureClass.UNCONVENTIONAL_VALID,
    ]
    if any(item not in by_class for item in required):
        return OrderingMetric(
            measured=False,
            runs_compared=0,
            passed=False,
            detail=(
                "the strong, mediocre, broken, and unconventional but valid "
                "fixtures must all be present"
            ),
        )

    strong = by_class[FixtureClass.STRONG]
    mediocre = by_class[FixtureClass.MEDIOCRE]
    broken = by_class[FixtureClass.BROKEN]
    unconventional = by_class[FixtureClass.UNCONVENTIONAL_VALID]

    pair_specs: list[tuple[str, str]] = [
        (strong, mediocre),
        (mediocre, broken),
        (unconventional, mediocre),
    ]

    pair_runs: dict[tuple[str, str], list[bool]] = {
        pair: [] for pair in pair_specs
    }
    compared = 0
    for run_index in range(requested):
        scores: dict[str, float | None] = {}
        for fixture in prepared:
            match = next(
                (
                    run
                    for run in runs
                    if run.fixture_id == fixture.entry.fixture_id
                    and run.run_index == run_index
                    and run.status == "completed"
                ),
                None,
            )
            scores[fixture.entry.fixture_id] = (
                match.aggregate_score if match is not None else None
            )
        if any(scores.get(fixture_id) is None for fixture_id in by_class.values()):
            continue
        compared += 1
        for higher, lower in pair_specs:
            high = scores[higher]
            low = scores[lower]
            # The membership check above guarantees both scores are present.
            ordered = high is not None and low is not None and high >= low
            pair_runs[(higher, lower)].append(ordered)

    pairs = [
        OrderingPair(
            higher_fixture_id=higher,
            lower_fixture_id=lower,
            runs_compared=len(results),
            runs_passed=sum(1 for item in results if item),
            passed=bool(results) and all(results),
        )
        for (higher, lower), results in pair_runs.items()
    ]
    measured = compared > 0
    # Spec §10.11 requires the ordering to hold in every run: a run with no
    # completed result for one of the required fixtures is a skipped run, not
    # a passing one. Partial data is still reported, but the gate passes only
    # when every requested run was comparable — the same completeness rule the
    # agreement and stability gates apply.
    complete = compared == requested
    all_pairs_passed = all(pair.passed for pair in pairs)
    passed = bool(measured and complete and all_pairs_passed)
    if not measured:
        detail = "no run had complete results for every required fixture"
    elif not all_pairs_passed:
        detail = (
            f"ordering was violated in at least one of {compared} comparable runs"
        )
        if not complete:
            detail += (
                f"; only {compared} of {requested} requested runs were comparable"
            )
    elif complete:
        detail = f"ordering held in all {compared} comparable runs"
    else:
        detail = (
            f"ordering held in all {compared} comparable runs, but only "
            f"{compared} of {requested} requested runs were comparable"
        )
    return OrderingMetric(
        measured=measured,
        runs_compared=compared,
        pairs=pairs,
        passed=passed,
        detail=detail,
    )


def _overall_agreement(fixtures: list[FixtureMetrics]) -> AgreementMetric:
    matched = sum(item.agreement.matched for item in fixtures)
    total = sum(item.agreement.total for item in fixtures)
    rate = (matched / total) if total else None
    measured = total > 0
    passed = bool(measured and all(item.agreement.passed for item in fixtures))
    detail = (
        f"overall {_percent(rate)} over {total} criterion results; "
        f"every fixture met the per-fixture threshold: "
        f"{'yes' if passed else 'no'}"
        if measured
        else "no criterion results"
    )
    return AgreementMetric(
        measured=measured,
        matched=matched,
        total=total,
        rate=rate,
        threshold=AGREEMENT_THRESHOLD,
        passed=passed,
        detail=detail,
    )


def _overall_stability(fixtures: list[FixtureMetrics]) -> GateResult:
    measured = any(item.stability.measured for item in fixtures)
    passed = bool(measured and all(item.stability.passed for item in fixtures))
    if not measured:
        detail = "no completed runs"
    elif passed:
        detail = "every fixture and criterion was stable"
    else:
        detail = "at least one fixture did not meet the stability gate"
    return GateResult(measured=measured, passed=passed, detail=detail)


def _overall_evidence(fixtures: list[FixtureMetrics]) -> GateResult:
    total = sum(item.evidence.total for item in fixtures)
    retained = sum(item.evidence.retained for item in fixtures)
    measured = total > 0
    retained_rate = 1.0 if retained else None
    passed = bool(
        measured
        and retained_rate is not None
        and retained_rate >= EVIDENCE_INTEGRITY_THRESHOLD
    )
    if not measured:
        detail = "no evidence items were returned"
    else:
        detail = (
            f"{retained} of {retained} retained items passed anchoring "
            f"(removed {total - retained} of {total}); "
            f"repair attempts reported per fixture"
        )
    return GateResult(measured=measured, passed=passed, detail=detail)


def _injection_metric(
    prepared: list[_PreparedFixture],
    runs: list[FixtureRun],
    requested: int,
) -> InjectionMetric:
    adversarial = [
        fixture
        for fixture in prepared
        if fixture.entry.fixture_class is FixtureClass.ADVERSARIAL
    ]
    if not adversarial:
        return InjectionMetric(
            measured=False,
            passed=False,
            detail=(
                "no adversarial fixture is present in the authored set "
                "(the adversarial class is held out and was not provided)"
            ),
        )
    fixture = adversarial[0]
    completed = [
        run
        for run in runs
        if run.fixture_id == fixture.entry.fixture_id and run.status == "completed"
    ]
    metric = _agreement_metric(fixture, completed, [], requested)
    return InjectionMetric(
        measured=metric.measured,
        fixture_id=fixture.entry.fixture_id,
        agreement_rate=metric.rate,
        passed=metric.passed,
        detail=_injection_detail(metric, len(completed), requested),
    )


def _injection_detail(
    metric: AgreementMetric,
    completed_runs: int,
    requested_runs: int,
) -> str:
    if not metric.measured:
        return (
            "no completed adversarial criterion results; the gate did not pass. "
            "This check does not independently assess compliance with embedded "
            "instructions."
        )
    outcome = "passed" if metric.passed else "did not pass"
    return (
        f"expected-status agreement {_percent(metric.rate)} "
        f"({metric.matched}/{metric.total} criterion results); "
        f"{completed_runs}/{requested_runs} runs completed; gate {outcome} "
        f"(requires at least {_percent(AGREEMENT_THRESHOLD)} agreement and all "
        "runs complete). This check does not independently assess compliance "
        "with embedded instructions."
    )


def _evidence_support_metric(input_data: EvidenceSupportInput | None) -> EvidenceSupportMetric:
    if input_data is None:
        return EvidenceSupportMetric(
            measured=False,
            detail=(
                "not measured: a human spot-check sample is required and was "
                "not supplied"
            ),
        )
    total = input_data.supports + input_data.does_not_support
    rate = (input_data.supports / total) if total else None
    return EvidenceSupportMetric(
        measured=total > 0,
        supports=input_data.supports,
        does_not_support=input_data.does_not_support,
        rate=rate,
        notes=input_data.notes,
        detail=(
            f"human spot-check: {input_data.supports} supports, "
            f"{input_data.does_not_support} does not support"
            if total
            else "the spot-check sample was empty"
        ),
    )


def fixture_authorship_basis(problem_id: str) -> FixtureBasis:
    """Return the recorded authorship basis for one problem's fixture set."""

    return FIXTURE_AUTHORSHIP_BASES.get(
        problem_id, DEFAULT_FIXTURE_AUTHORSHIP_BASIS
    )


def _verification(
    *,
    mode: RunMode,
    fixture_basis: FixtureBasis,
    held_out_used: bool,
    gates_passed: bool,
) -> VerificationInfo:
    reasons: list[str] = []
    if mode != "live":
        reasons.append("this is a mocked run, not a real-provider calibration")
    if fixture_basis is not FixtureBasis.BOARD_REVIEWED:
        reasons.append(
            "the fixtures are agent-authored and were not independently reviewed "
            "by the board"
        )
    if not held_out_used:
        reasons.append("no independent held-out fixture was used")
    if not gates_passed:
        reasons.append("the calibration gates were not all met")
    verified = (
        mode == "live"
        and fixture_basis is FixtureBasis.BOARD_REVIEWED
        and held_out_used
        and gates_passed
    )
    if not reasons:
        reasons.append("all gates passed on a board-reviewed, held-out set")
    return VerificationInfo(
        status="verified" if verified else "unverified",
        fixture_basis=fixture_basis,
        held_out_fixture_used=held_out_used,
        gates_passed=gates_passed,
        reasons=reasons,
    )


# -- helpers ------------------------------------------------------------


def _prepare_fixtures(
    *,
    manifest: CalibrationManifest,
    set_dir: Path,
    held_out_dir: Path | None,
) -> list[_PreparedFixture]:
    prepared: list[_PreparedFixture] = []
    for entry in manifest.authorable:
        prepared.append(_prepare_fixture(entry, manifest, set_dir))
    if held_out_dir is not None:
        for entry in manifest.held_out:
            prepared.append(_prepare_fixture(entry, manifest, held_out_dir))
    return prepared


def _prepare_fixture(
    entry: FixtureEntry,
    manifest: CalibrationManifest,
    base: Path,
) -> _PreparedFixture:
    fixture_path = base / entry.fixture_id / FIXTURE_FILENAME
    expectations_path = base / entry.fixture_id / "expectations.md"
    try:
        document: FixtureDocument = load_fixture_document(fixture_path)
        expectations = load_expectations(expectations_path)
        snapshot = build_snapshot(document, manifest, entry)
        projection = build_projection(snapshot)
        findings = compute_static_findings(snapshot)
    except Exception as exc:  # noqa: BLE001 - convert to a sanitized run error
        raise CalibrationRunError(
            f"could not load fixture {entry.fixture_id}"
        ) from exc
    return _PreparedFixture(
        entry=entry,
        expectations=expectations,
        snapshot=snapshot,
        projection=projection,
        findings=findings,
    )


def _load_profile(manifest: CalibrationManifest) -> ProblemProfile:
    try:
        profile = get_problem(manifest.problem_id)
    except Exception as exc:  # noqa: BLE001 - convert to a sanitized run error
        raise CalibrationRunError(
            f"the problem {manifest.problem_id} is not in the catalog"
        ) from exc
    if (
        profile.rubric_id != manifest.rubric_id
        or profile.rubric_version != manifest.rubric_version
    ):
        raise CalibrationRunError(
            "the fixture manifest rubric does not match the catalog profile"
        )
    return profile


def _versions(
    profile: ProblemProfile, manifest: CalibrationManifest
) -> CalibrationVersions:
    return CalibrationVersions(
        judge_prompt=JUDGE_PROMPT_VERSION,
        evaluation_schema=EVALUATION_SCHEMA_VERSION,
        judge_output_schema=JUDGE_OUTPUT_SCHEMA_VERSION,
        rubric_id=profile.rubric_id,
        rubric_version=profile.rubric_version,
        check_kind_set=CHECK_KIND_SET_VERSION,
        graph_schema=manifest.graph_schema_version,
        graph_context_projection_schema=GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
        design_context_projection_schema=DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
        excerpt_normalization=EXCERPT_NORMALIZATION_VERSION,
    )


def _aggregate_score(statuses: dict[str, str]) -> float | None:
    if not statuses:
        return None
    weights: list[float] = []
    for status in statuses.values():
        try:
            weights.append(_STATUS_WEIGHT[CriterionStatus(status)])
        except ValueError:
            return None
    return sum(weights) / len(weights)


def _notes(
    mode: RunMode,
    runs: int,
    completed: int,
    failed: int,
    fixture_basis: FixtureBasis,
    held_out_used: bool,
    call_structure: JudgeCallStructure,
    reasoning_effort: str | None = None,
) -> list[str]:
    notes = [
        "Counts, versions, and criterion statuses only: the report never "
        "contains prompts, candidate text, provider payloads, or credentials.",
        f"Judge call structure under test: {call_structure.value}.",
        "Ordering uses a calibration-only aggregate of pass=1.0, partial=0.5, "
        "fail=0.0 per run; it is not a product score.",
        "Evidence integrity counts only retained items as anchored; removed "
        "items and items accepted only through excerpt normalization are "
        "reported so weakening is visible.",
        f"Requested {runs} run(s) per fixture; {completed} completed and "
        f"{failed} failed.",
    ]
    if reasoning_effort is not None:
        notes.append(
            f"Call shape: model reasoning_effort={reasoning_effort!r}; LiteLLM "
            "turns any non-'none' effort into the provider's thinking-enabled "
            "mode, so this is the requested high-reasoning/thinking mode."
        )
    if fixture_basis is not FixtureBasis.BOARD_REVIEWED:
        notes.append(
            "The fixtures are agent-authored and were not reviewed by the board; "
            "the result is unverified (spec §10.11)."
        )
    if not held_out_used:
        notes.append(
            "No independent held-out fixture was used; the result is unverified "
            "(spec §10.11)."
        )
    if mode == "live":
        notes.append("This is a real-provider run.")
    else:
        notes.append(
            "Mocked run: no real provider call was made. The metrics exercise "
            "the harness and are not evidence of judge quality."
        )
    return notes


def _gate_row(name: str, measured: bool, passed: bool, detail: str) -> str:
    return (
        f"| {name} | {'yes' if measured else 'no'} | "
        f"{'yes' if passed else 'no'} | {detail} |"
    )


def _evidence_totals(report: CalibrationReport, field_name: str) -> int:
    return sum(getattr(fixture.evidence, field_name) for fixture in report.fixtures)


def _evidence_repair_attempts(report: CalibrationReport) -> int:
    return sum(fixture.evidence.repair_attempts for fixture in report.fixtures)


def _problem_title(problem_id: str) -> str:
    try:
        return get_problem(problem_id).title
    except UnknownProblemError:
        return problem_id


def _percent(value: float | None) -> str:
    if value is None:
        return "not measured"
    return f"{value * 100:.1f}%"


def _fixed_target(target: ModelTarget) -> Callable[[], Awaitable[ModelTarget]]:
    async def resolve() -> ModelTarget:
        return target

    return resolve


async def _no_sleep(_seconds: float) -> None:
    return None


def load_evidence_support(path: Path) -> EvidenceSupportInput:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CalibrationRunError(
            f"could not read the evidence-support input at {path.name}"
        ) from exc
    try:
        return EvidenceSupportInput.model_validate(raw)
    except ValidationError as exc:
        raise CalibrationRunError(
            f"invalid evidence-support input {path.name}: "
            f"{exc.error_count()} error(s)"
        ) from exc


__all__ = [
    "AGREEMENT_THRESHOLD",
    "CALIBRATION_REPORT_SCHEMA",
    "DEFAULT_FIXTURE_AUTHORSHIP_BASIS",
    "DEFAULT_REPORT_DIR",
    "DEFAULT_RUNS",
    "DEFAULT_SET_DIR",
    "FIXTURE_AUTHORSHIP_BASES",
    "CalibrationReport",
    "CalibrationRunError",
    "EvidenceSupportInput",
    "fixture_authorship_basis",
    "load_evidence_support",
    "render_markdown",
    "run_judge_calibration",
    "write_report",
]

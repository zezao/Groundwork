"""Small URL Shortener interviewer conformance runner (spec §10.11, §16.1).

The runner drives the real gateway (or an injected transport in CI) over the
walkthrough-derived ``us_strong`` fixture. Each scenario generates one primary
probe and one follow-up, then applies the deterministic tier-1/tier-2 validator
and records counts only. A checked-in labeled accept/reject set measures tier-2
false positives and false negatives separately.

Real provider calls are never made in CI: the CLI uses
:class:`groundwork.llm_gateway.LiteLLMTransport`, while tests inject a canned
transport. The report contains provider/model/tier, prompt and rule-set
versions, call counts, per-rule tier-2 rejection counts, per-operation
normalization counts, and the tier-2 rejection rate. Tier-1 structural
rejections are reported in a separate bucket so they never inflate the tier-2
rate. The report never contains prompts, candidate text, provider payloads, or
credentials.

Command (real provider, manual):

    make conformance
    # or
    uv run calibration conformance --out calibration/reports

The command fails with a clear, non-secret message when no provider key is
configured.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from groundwork.catalog import (
    Concern,
    InterviewerProfile,
    ProblemProfile,
    get_interviewer_profile,
    get_problem,
)
from groundwork.contracts import (
    DeepDiveProbe,
    DeepDiveTurn,
    DesignContextProjection,
    ProbeContextSnapshot,
    ProbeGenerationResult,
    ProbeVersionMetadata,
    TurnOperation,
    TurnRole,
    design_context_fingerprint,
)
from groundwork.contracts.version import (
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    EXCERPT_NORMALIZATION_VERSION,
    GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
)
from groundwork.deep_dives.context import (
    declared_quantities,
    expected_considerations,
    present_node_roles,
    stress_scenario_ids,
)
from groundwork.deep_dives.prompt import (
    FOLLOW_UP_PROMPT_VERSION,
    PROBE_PROMPT_VERSION,
    build_follow_up_messages,
    build_probe_messages,
)
from groundwork.deep_dives.validation import (
    LINT_RULES,
    RULE_SET_VERSION,
    ProbeValidationContext,
    Quantity,
    RuleViolation,
    collect_allowed_quantities,
    validate_answer_text,
    validate_follow_up_result,
    validate_interviewer_text,
    validate_probe_result,
)
from groundwork.llm_gateway import (
    GatewayError,
    LLMGateway,
    ModelTarget,
    ModelTransport,
    ProviderRegistry,
    get_registry,
    resolve_generation_settings,
)

from .convert import build_document_projection
from .fixtures import FIXTURE_FILENAME, FixtureDocument, load_fixture_document

CONFORMANCE_REPORT_SCHEMA = "groundwork.conformance.report.v1"

_TIER1_PREFIX = "tier1."
_TIER2_PREFIX = "tier2."

_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_DATA = _REPO_ROOT / "calibration" / "conformance" / "url_shortener"
DEFAULT_SCENARIOS_PATH = _DEFAULT_DATA / "scenarios.json"
DEFAULT_LABELED_PATH = _DEFAULT_DATA / "labeled.json"
DEFAULT_FIXTURE_ROOT = _REPO_ROOT / "calibration" / "fixtures" / "url_shortener"

CaseKind = Literal["probe", "answer"]
CaseExpectation = Literal["accept", "reject"]
RunMode = Literal["live", "mocked"]


class ConformanceInputError(Exception):
    """A conformance input file is missing or does not match its schema."""


# -- input schemas ------------------------------------------------------


class LabeledCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    kind: CaseKind
    text: str = Field(min_length=1)
    expected: CaseExpectation
    expected_rule_ids: list[str] = Field(default_factory=list)
    source: str = ""


class LabeledSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int
    problem_id: str
    description: str | None = None
    cases: list[LabeledCase]


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    candidate_answer: str = Field(min_length=1)
    source: str = ""


class ScenarioSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int
    problem_id: str
    fixture_id: str
    description: str | None = None
    cases: list[Scenario]


# -- report schema ------------------------------------------------------


class RuleMetadata(BaseModel):
    rule_id: str
    version: str
    enabled: bool


class VersionInfo(BaseModel):
    probe_prompt: str
    follow_up_prompt: str
    rule_set: str
    design_context_projection_schema: int
    graph_schema: int
    rules: list[RuleMetadata]


class CallCounts(BaseModel):
    answer_clarification: int = 0
    generate_deep_dive_probe: int = 0
    continue_deep_dive: int = 0
    evaluate_revision: int = 0
    transport_attempts: int = 0


class TierAccounting(BaseModel):
    generated: int
    rejected: int
    rejection_rate: float | None
    per_rule: dict[str, int] = Field(default_factory=dict)


class LabeledCaseResult(BaseModel):
    case_id: str
    kind: CaseKind
    expected: CaseExpectation
    predicted: CaseExpectation
    rule_ids: list[str]
    expected_rule_ids: list[str] = Field(default_factory=list)
    #: Informational: when the case labels expected rule IDs and the validator
    #: rejects for a different rule, this is False. FP/FN rates stay
    #: decision-level (accept/reject); this exposes a rule-level mismatch.
    rule_matched: bool | None = None
    source: str = ""


class LabeledAccounting(BaseModel):
    total: int
    expected_accept: int
    expected_reject: int
    true_positive: int
    false_positive: int
    false_negative: int
    true_negative: int
    false_positive_rate: float
    false_negative_rate: float
    rule_mismatches: int = 0
    cases: list[LabeledCaseResult] = Field(default_factory=list)


class NormalizationAccounting(BaseModel):
    per_operation: dict[str, int] = Field(default_factory=dict)


class ScenarioResult(BaseModel):
    case_id: str
    source: str = ""
    probe_rule_ids: list[str] = Field(default_factory=list)
    probe_rejected: bool = False
    follow_up_rule_ids: list[str] = Field(default_factory=list)
    follow_up_rejected: bool = False
    error: str | None = None


class ConformanceReport(BaseModel):
    schema_version: str = CONFORMANCE_REPORT_SCHEMA
    generated_at: datetime
    mode: RunMode
    problem_id: str
    fixture_id: str
    provider: str
    model: str
    capability_tier: str
    #: Effective reasoning effort the interviewer calls carried. ``None`` means
    #: no effort was sent and the provider default applies.
    reasoning_effort: str | None = None
    #: Effective completion budget the interviewer calls carried, resolved from
    #: the same model-level policy as every product operation.
    max_output_tokens: int | None = None
    versions: VersionInfo
    call_counts: CallCounts
    tier2: TierAccounting
    tier1: TierAccounting
    labeled: LabeledAccounting
    normalization: NormalizationAccounting
    scenarios: list[ScenarioResult] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


# -- runner -------------------------------------------------------------


async def run_conformance(
    *,
    target: ModelTarget,
    transport: ModelTransport,
    registry: ProviderRegistry | None = None,
    scenarios_path: Path | None = None,
    labeled_path: Path | None = None,
    fixture_root: Path | None = None,
    mode: RunMode = "live",
    reasoning_effort: str | None = None,
    progress: Callable[[str], None] | None = None,
) -> ConformanceReport:
    """Run the small conformance suite and return a versioned report."""

    scenarios = _load_input(ScenarioSet, scenarios_path or DEFAULT_SCENARIOS_PATH)
    labeled = _load_input(LabeledSet, labeled_path or DEFAULT_LABELED_PATH)
    if scenarios.problem_id != labeled.problem_id:
        raise ConformanceInputError(
            "scenarios and labeled set name different problems"
        )

    profile = get_problem(scenarios.problem_id)
    interviewer = get_interviewer_profile(
        profile.interviewer_profile_id, profile.interviewer_profile_version
    )
    document = _load_fixture(fixture_root, scenarios.fixture_id)
    projection = build_document_projection(document)
    allowed = collect_allowed_quantities(
        projection, declared=declared_quantities(profile)
    )
    expected = expected_considerations(profile)
    present = present_node_roles(projection)
    eligible: Sequence[Concern] = profile.concerns

    registry = registry if registry is not None else get_registry()
    provider = registry.find(target.provider_id)
    if provider is None or not provider.enabled:
        raise ConformanceInputError(
            "the configured provider is not enabled in the registry"
        )
    tier = provider.capability_tier(target.model)
    if reasoning_effort is not None:
        target = target.model_copy(update={"reasoning_effort": reasoning_effort})
    settings = resolve_generation_settings(target, registry)

    gateway = LLMGateway(
        transport,
        registry,
        max_transport_attempts=1,
        retry_backoff_seconds=0.0,
        sleep=_no_sleep,
    )

    tier1_per_rule: dict[str, int] = {}
    tier2_per_rule: dict[str, int] = {}
    generated = 0
    tier1_rejected = 0
    tier2_generated = 0
    tier2_rejected = 0
    calls = CallCounts()
    transport_attempts = 0
    scenario_results: list[ScenarioResult] = []

    for scenario in scenarios.cases:
        result = ScenarioResult(case_id=scenario.id, source=scenario.source)
        try:
            probe_messages = build_probe_messages(
                profile=profile,
                interviewer=interviewer,
                projection=projection,
                eligible=eligible,
                explored_ids=(),
                allowed_quantities=allowed,
                remaining_primary=max(0, interviewer.max_primary_probes - 1),
            )
            probe_result = await gateway.generate_deep_dive_probe(
                target, probe_messages, temperature=0.0
            )
            calls.generate_deep_dive_probe += 1
            transport_attempts += probe_result.metadata.transport_attempts
            probe_violations = validate_probe_result(
                probe_result.value,
                projection=projection,
                eligible_concern_ids=[concern.id for concern in eligible],
                stress_scenario_ids=stress_scenario_ids(profile),
                present_roles=present,
                allowed_quantities=allowed,
                expected_considerations=expected,
            )
            generated += 1
            result.probe_rule_ids = _rule_ids(probe_violations)
            result.probe_rejected = bool(probe_violations)
            tier1_hit, tier2_decision, tier2_hit = _account_violations(
                probe_violations, tier1_per_rule, tier2_per_rule
            )
            tier1_rejected += int(tier1_hit)
            tier2_generated += int(tier2_decision)
            tier2_rejected += int(tier2_hit)
            if progress is not None:
                progress(
                    f"scenario={scenario.id} probe="
                    f"{'reject' if probe_violations else 'accept'}"
                )

            probe = _follow_up_probe(
                probe_result.value,
                projection=projection,
                profile=profile,
                interviewer=interviewer,
                target=target,
                tier=tier.value,
                graph_schema_version=document.graph_document.schema_version,
            )
            turn = _candidate_turn(scenario.candidate_answer)
            follow_up_messages = build_follow_up_messages(
                profile=profile,
                interviewer=interviewer,
                projection=projection,
                probe=probe,
                turns=(turn,),
                allowed_quantities=allowed,
                remaining_follow_ups=max(0, interviewer.max_follow_ups_per_probe - 1),
            )
            follow_up_result = await gateway.continue_deep_dive(
                target, follow_up_messages, temperature=0.0
            )
            calls.continue_deep_dive += 1
            transport_attempts += follow_up_result.metadata.transport_attempts
            follow_up_violations = validate_follow_up_result(
                follow_up_result.value,
                projection=projection,
                present_roles=present,
                allowed_quantities=allowed,
                expected_considerations=expected,
            )
            generated += 1
            result.follow_up_rule_ids = _rule_ids(follow_up_violations)
            result.follow_up_rejected = bool(follow_up_violations)
            tier1_hit, tier2_decision, tier2_hit = _account_violations(
                follow_up_violations, tier1_per_rule, tier2_per_rule
            )
            tier1_rejected += int(tier1_hit)
            tier2_generated += int(tier2_decision)
            tier2_rejected += int(tier2_hit)
            if progress is not None:
                progress(
                    f"scenario={scenario.id} follow_up="
                    f"{'reject' if follow_up_violations else 'accept'}"
                )
        except GatewayError as exc:
            result.error = exc.public_message
        except Exception:  # noqa: BLE001 - a conformance run must not abort on one case
            result.error = "an unexpected local error occurred"
        scenario_results.append(result)

    calls.transport_attempts = transport_attempts
    labeled_accounting = _evaluate_labeled(
        labeled,
        projection=projection,
        allowed=allowed,
        expected=expected,
    )

    report = ConformanceReport(
        generated_at=datetime.now(UTC),
        mode=mode,
        problem_id=scenarios.problem_id,
        fixture_id=scenarios.fixture_id,
        provider=target.provider_id,
        model=target.model,
        capability_tier=tier.value,
        reasoning_effort=settings.reasoning_effort,
        max_output_tokens=settings.max_output_tokens,
        versions=_version_info(document),
        call_counts=calls,
        tier2=TierAccounting(
            generated=tier2_generated,
            rejected=tier2_rejected,
            rejection_rate=(
                (tier2_rejected / tier2_generated) if tier2_generated else None
            ),
            per_rule=dict(sorted(tier2_per_rule.items())),
        ),
        tier1=TierAccounting(
            generated=generated,
            rejected=tier1_rejected,
            rejection_rate=(tier1_rejected / generated) if generated else 0.0,
            per_rule=dict(sorted(tier1_per_rule.items())),
        ),
        labeled=labeled_accounting,
        normalization=NormalizationAccounting(
            per_operation={
                operation.value: count
                for operation, count in sorted(
                    gateway.normalization_counts.items(), key=lambda item: item[0].value
                )
            }
        ),
        scenarios=scenario_results,
        notes=_notes(
            mode,
            generated,
            tier2_generated,
            reasoning_effort=settings.reasoning_effort,
            max_output_tokens=settings.max_output_tokens,
        ),
    )
    return report


def write_report(
    report: ConformanceReport, out_dir: Path
) -> tuple[Path, Path]:
    """Write the versioned JSON and Markdown report; return their paths."""

    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = report.generated_at.strftime("%Y%m%dT%H%M%SZ")
    base = out_dir / f"conformance-url-shortener-{stamp}"
    json_path = base.with_suffix(".json")
    markdown_path = base.with_suffix(".md")
    json_path.write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, markdown_path


def render_markdown(report: ConformanceReport) -> str:
    """Render a sanitized Markdown report (counts and versions only)."""

    if report.tier2.rejection_rate is None:
        tier2_rate_line = (
            "- **Tier-2 rejection rate: not measured "
            "(no tier-1-passing outputs)**"
        )
    else:
        tier2_rate_line = (
            f"- **Tier-2 rejection rate: "
            f"{_percent(report.tier2.rejection_rate)}**"
        )
    lines = [
        "# Interviewer conformance report — URL Shortener",
        "",
        f"- Report schema: `{report.schema_version}`",
        f"- Mode: `{report.mode}`",
        f"- Generated: `{report.generated_at.isoformat()}`",
        f"- Provider: `{report.provider}`",
        f"- Model: `{report.model}`",
        f"- Capability tier: `{report.capability_tier}`",
        f"- Reasoning effort: `{report.reasoning_effort or 'provider default'}`",
        f"- Max output tokens: {report.max_output_tokens}",
        f"- Fixture: `{report.fixture_id}`",
        "",
        "## Versions",
        "",
        f"- Probe prompt: `{report.versions.probe_prompt}`",
        f"- Follow-up prompt: `{report.versions.follow_up_prompt}`",
        f"- Tier-2 rule set: `{report.versions.rule_set}`",
        "- Design context projection schema: "
        f"`{report.versions.design_context_projection_schema}`",
        f"- Graph schema: `{report.versions.graph_schema}`",
        "",
        "## Calls",
        "",
        f"- answer_clarification: {report.call_counts.answer_clarification}",
        f"- generate_deep_dive_probe: {report.call_counts.generate_deep_dive_probe}",
        f"- continue_deep_dive: {report.call_counts.continue_deep_dive}",
        f"- evaluate_revision: {report.call_counts.evaluate_revision}",
        f"- provider transport attempts: {report.call_counts.transport_attempts}",
        "",
        "## Tier-2 rejection",
        "",
        f"- Tier-2 decisions (passed tier-1): {report.tier2.generated}",
        f"- Tier-2 rejected outputs: {report.tier2.rejected}",
        tier2_rate_line,
        "",
        "| Tier-2 rule ID | Rejections |",
        "| --- | --- |",
    ]
    if report.tier2.per_rule:
        lines.extend(
            f"| {rule_id} | {count} |"
            for rule_id, count in report.tier2.per_rule.items()
        )
    else:
        lines.append("| (none) | 0 |")

    lines.extend(
        [
            "",
            "## Tier-1 structural rejection (separate from tier-2)",
            "",
            f"- Generated candidate-facing outputs: {report.tier1.generated}",
            f"- Tier-1 rejected outputs: {report.tier1.rejected}",
            f"- Tier-1 rejection rate: {_percent(report.tier1.rejection_rate)}",
            "",
            "| Tier-1 rule ID | Rejections |",
            "| --- | --- |",
        ]
    )
    if report.tier1.per_rule:
        lines.extend(
            f"| {rule_id} | {count} |"
            for rule_id, count in report.tier1.per_rule.items()
        )
    else:
        lines.append("| (none) | 0 |")

    lines.extend(
        [
            "",
            "## Tier-2 false positives and false negatives",
            "",
            "| Expected | Predicted reject | Predicted accept |",
            "| --- | --- | --- |",
            f"| Reject | {report.labeled.true_positive} (TP) | "
            f"{report.labeled.false_negative} (FN) |",
            f"| Accept | {report.labeled.false_positive} (FP) | "
            f"{report.labeled.true_negative} (TN) |",
            "",
            f"- False-positive rate: "
            f"{_percent(report.labeled.false_positive_rate)}",
            f"- False-negative rate: "
            f"{_percent(report.labeled.false_negative_rate)}",
            f"- Rule-label mismatches (informational): "
            f"{report.labeled.rule_mismatches}",
            "",
            "| Labeled case | Kind | Expected | Predicted | Rules |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for case in report.labeled.cases:
        rules = ", ".join(case.rule_ids) if case.rule_ids else "—"
        lines.append(
            f"| {case.case_id} | {case.kind} | {case.expected} | "
            f"{case.predicted} | {rules} |"
        )

    lines.extend(
        [
            "",
            "## Pre-parse normalization",
            "",
            "| Operation | Normalizations applied |",
            "| --- | --- |",
        ]
    )
    for operation, count in report.normalization.per_operation.items():
        lines.append(f"| {operation} | {count} |")

    lines.extend(
        [
            "",
            "## Scenarios",
            "",
            "| Scenario | Probe | Follow-up | Error |",
            "| --- | --- | --- | --- |",
        ]
    )
    for scenario in report.scenarios:
        probe_state = _case_state(scenario.probe_rule_ids, scenario.probe_rejected)
        follow_up_state = _case_state(
            scenario.follow_up_rule_ids, scenario.follow_up_rejected
        )
        error = scenario.error or "—"
        lines.append(
            f"| {scenario.case_id} | {probe_state} | {follow_up_state} | {error} |"
        )

    lines.extend(["", "## Notes", ""])
    lines.extend(f"- {note}" for note in report.notes)
    lines.append("")
    return "\n".join(lines)


def _evaluate_labeled(
    labeled: LabeledSet,
    *,
    projection: DesignContextProjection,
    allowed: Sequence[Quantity],
    expected: Sequence[str],
) -> LabeledAccounting:
    results: list[LabeledCaseResult] = []
    true_positive = false_positive = false_negative = true_negative = 0
    expected_accept = expected_reject = 0
    rule_mismatches = 0
    for case in labeled.cases:
        violations = _validate_labeled(case, projection, allowed, expected)
        predicted: CaseExpectation = "reject" if violations else "accept"
        rule_ids = _rule_ids(violations)
        rule_matched: bool | None = None
        if case.expected_rule_ids and predicted == "reject":
            rule_matched = bool(set(rule_ids) & set(case.expected_rule_ids))
            if not rule_matched:
                rule_mismatches += 1
        if case.expected == "accept":
            expected_accept += 1
            if predicted == "reject":
                false_positive += 1
            else:
                true_negative += 1
        else:
            expected_reject += 1
            if predicted == "reject":
                true_positive += 1
            else:
                false_negative += 1
        results.append(
            LabeledCaseResult(
                case_id=case.id,
                kind=case.kind,
                expected=case.expected,
                predicted=predicted,
                rule_ids=rule_ids,
                expected_rule_ids=case.expected_rule_ids,
                rule_matched=rule_matched,
                source=case.source,
            )
        )
    fp_denominator = false_positive + true_negative
    fn_denominator = false_negative + true_positive
    return LabeledAccounting(
        total=len(labeled.cases),
        expected_accept=expected_accept,
        expected_reject=expected_reject,
        true_positive=true_positive,
        false_positive=false_positive,
        false_negative=false_negative,
        true_negative=true_negative,
        false_positive_rate=(false_positive / fp_denominator) if fp_denominator else 0.0,
        false_negative_rate=(false_negative / fn_denominator) if fn_denominator else 0.0,
        rule_mismatches=rule_mismatches,
        cases=results,
    )


def _validate_labeled(
    case: LabeledCase,
    projection: DesignContextProjection,
    allowed: Sequence[Quantity],
    expected: Sequence[str],
) -> list[RuleViolation]:
    if case.kind == "answer":
        return validate_answer_text(
            case.text,
            allowed_quantities=allowed,
            expected_considerations=expected,
        )
    return validate_interviewer_text(
        case.text,
        ProbeValidationContext(
            projection=projection,
            allowed_quantities=tuple(allowed),
            expected_considerations=tuple(expected),
        ),
    )


def _version_info(document: FixtureDocument) -> VersionInfo:
    rules = sorted(
        (
            RuleMetadata(
                rule_id=config.rule_id,
                version=config.version,
                enabled=config.enabled,
            )
            for config in LINT_RULES.values()
        ),
        key=lambda item: item.rule_id,
    )
    return VersionInfo(
        probe_prompt=PROBE_PROMPT_VERSION,
        follow_up_prompt=FOLLOW_UP_PROMPT_VERSION,
        rule_set=RULE_SET_VERSION,
        design_context_projection_schema=DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
        graph_schema=document.graph_document.schema_version,
        rules=rules,
    )


def _notes(
    mode: RunMode,
    generated: int,
    tier2_generated: int,
    *,
    reasoning_effort: str | None = None,
    max_output_tokens: int | None = None,
) -> list[str]:
    notes = [
        "Counts only: the report never contains prompts, candidate text, "
        "provider payloads, or credentials.",
        "Tier-2 accounting counts only outputs that passed tier-1 structural "
        "validation; tier-1 failures are reported separately and never inflate "
        "the tier-2 rate.",
        "False-positive and false-negative rates are decision-level (accept or "
        "reject) on the small checked-in labeled set, not a statistical sample; "
        "rule-label mismatches are reported separately as informational.",
    ]
    if mode == "live":
        notes.append(
            "This is a real-provider run; the tier-2 rejection rate above is the "
            "first real-provider measurement for this rule set."
        )
    else:
        notes.append(
            "Mocked run: no real provider call was made. Use the live command "
            "for the first real-provider rejection rate."
        )
    if generated == 0:
        notes.append("No candidate-facing outputs were generated.")
    elif tier2_generated == 0:
        notes.append(
            "Tier-2 rejection rate is not measured: no candidate-facing output "
            "passed tier-1 structural validation."
        )
    if reasoning_effort is None:
        notes.append(
            "Call shape: no reasoning_effort was sent, so the provider default "
            f"applies. Effective max_tokens={max_output_tokens}."
        )
    else:
        notes.append(
            f"Call shape: reasoning_effort={reasoning_effort!r} and "
            f"max_tokens={max_output_tokens} were sent on every interviewer call."
        )
    return notes


def _follow_up_probe(
    result: ProbeGenerationResult,
    *,
    projection: DesignContextProjection,
    profile: ProblemProfile,
    interviewer: InterviewerProfile,
    target: ModelTarget,
    tier: str,
    graph_schema_version: int,
) -> DeepDiveProbe:
    now = datetime.now(UTC)
    category = result.category or "conformance"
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
        provider=target.provider_id,
        model=target.model,
        gateway_capability_tier=tier,
        graph_schema_version=graph_schema_version,
        graph_context_projection_schema_version=GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
        design_context_projection_schema_version=(
            DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION
        ),
        excerpt_normalization_version=EXCERPT_NORMALIZATION_VERSION,
    )
    return DeepDiveProbe(
        probe_id="conformance-probe",
        session_id="conformance-session",
        order=1,
        concern_id=result.concern_id,
        topic=category,
        category=category,
        title=result.title,
        question_text=result.question_text,
        references=list(result.references),
        stress_scenario_id=result.stress_scenario_id,
        context_snapshot=snapshot,
        versions=versions,
        created_at=now,
        updated_at=now,
    )


def _candidate_turn(content: str) -> DeepDiveTurn:
    return DeepDiveTurn(
        turn_id="conformance-candidate-turn",
        probe_id="conformance-probe",
        session_id="conformance-session",
        sequence=2,
        role=TurnRole.CANDIDATE,
        content=content,
        created_at=datetime.now(UTC),
        operation=TurnOperation.CANDIDATE_RESPONSE,
    )


def _account_violations(
    violations: Iterable[RuleViolation],
    tier1_totals: dict[str, int],
    tier2_totals: dict[str, int],
) -> tuple[bool, bool, bool]:
    """Count tier-1 and tier-2 rules separately.

    Returns ``(tier1_rejected, tier2_decision, tier2_rejected)``. An output that
    fails tier-1 is not a tier-2 decision: tier-2 rejection rates must have
    tier-1-passing outputs as their denominator (spec §10.10, §10.11).
    """

    tier1 = [item for item in violations if item.rule_id.startswith(_TIER1_PREFIX)]
    tier2 = [item for item in violations if item.rule_id.startswith(_TIER2_PREFIX)]
    _count_rules(tier1_totals, tier1)
    if tier1:
        return True, False, False
    _count_rules(tier2_totals, tier2)
    return False, True, bool(tier2)


def _count_rules(totals: dict[str, int], violations: Iterable[RuleViolation]) -> None:
    for rule_id in sorted({violation.rule_id for violation in violations}):
        totals[rule_id] = totals.get(rule_id, 0) + 1


def _rule_ids(violations: Iterable[RuleViolation]) -> list[str]:
    return sorted({violation.rule_id for violation in violations})


def _case_state(rule_ids: Sequence[str], rejected: bool) -> str:
    if not rejected:
        return "accept"
    return "reject: " + ", ".join(rule_ids)


def _percent(value: float | None) -> str:
    if value is None:
        return "not measured"
    return f"{value * 100:.1f}%"


def _load_input[ModelT: BaseModel](model: type[ModelT], path: Path) -> ModelT:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ConformanceInputError(
            f"could not read conformance input at {path.name}"
        ) from None
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        raise ConformanceInputError(
            f"invalid conformance input {path.name}: {exc.error_count()} error(s)"
        ) from None


def _load_fixture(fixture_root: Path | None, fixture_id: str) -> FixtureDocument:
    root = fixture_root if fixture_root is not None else DEFAULT_FIXTURE_ROOT
    path = root / fixture_id / FIXTURE_FILENAME
    try:
        return load_fixture_document(path)
    except Exception:  # noqa: BLE001 - convert to a sanitized input error
        raise ConformanceInputError(
            f"could not load conformance fixture {fixture_id}"
        ) from None


async def _no_sleep(_seconds: float) -> None:
    return None

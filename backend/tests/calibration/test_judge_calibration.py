"""Judge calibration runner uses the real judge over a canned transport.

Spec §10.11, §15. No real provider is contacted: the runner, the §10.11 metric
computation, the versioned report, and the verification basis are exercised end
to end against canned provider-shaped judge outputs. CI validates the fixture
and report schemas here; real provider calls stay manual.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterable, Mapping
from pathlib import Path

import pytest
from pydantic import ValidationError

from groundwork.calibration import (
    FixtureClass,
    build_snapshot,
    load_expectations,
    load_fixture_document,
    load_manifest,
)
from groundwork.calibration.expectations import (
    CriterionExpectation,
    FixtureExpectations,
)
from groundwork.calibration.judge_calibration import (
    CALIBRATION_REPORT_SCHEMA,
    DEFAULT_REASONING_OUTPUT_TOKENS,
    CalibrationReport,
    CalibrationRunError,
    EvidenceSupportInput,
    FixtureRun,
    _injection_metric,
    _PreparedFixture,
    fixture_authorship_basis,
    render_markdown,
    run_judge_calibration,
    write_report,
)
from groundwork.calibration.manifest import FixtureEntry
from groundwork.calibration.registry import (
    FixtureBasis,
    RegistryEntry,
    VerifiedModelRegistry,
    load_registry,
    resolve_calibration_status,
)
from groundwork.catalog import get_problem
from groundwork.config import AppSettings
from groundwork.contracts import (
    CriterionStatus,
    Evidence,
    check_evidence,
    resolve_field,
)
from groundwork.evaluation.judge import JudgeCallStructure, build_projection
from groundwork.evaluation.prompt import JUDGE_PROMPT_VERSION, MAX_JUDGE_TOKENS
from groundwork.llm_gateway import (
    CapabilityTier,
    GatewayErrorCategory,
    ModelTarget,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
    TransportError,
    TransportResponse,
)

CANARY_KEY = "sk-canary-calibration-0123456789-do-not-log"

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_ROOT = REPO_ROOT / "calibration" / "fixtures" / "url_shortener"
RTC_FIXTURE_ROOT = REPO_ROOT / "calibration" / "fixtures" / "real-time-chat"


class FakeTransport:
    """A canned transport that records the requests it receives."""

    def __init__(self, responses: Iterable[str | TransportResponse | Exception]) -> None:
        self._responses = list(responses)
        self.requests: list[object] = []

    async def complete(self, request: object) -> TransportResponse:
        self.requests.append(request)
        if not self._responses:
            raise AssertionError("calibration fake transport ran out of responses")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, TransportResponse):
            return item
        return TransportResponse(content=item)


def _registry() -> ProviderRegistry:
    return ProviderRegistry(
        schema_version=1,
        providers=[
            ProviderEntry(
                provider_id="test",
                display_name="Test Provider",
                litellm_model_prefix="test/",
                credential_fields=["api_key"],
                allow_custom_base_url=True,
                default_base_url="https://api.example.test",
                default_capability_tier=CapabilityTier.B,
                models=[
                    ProviderModel(
                        model_id="m",
                        display_name="Test Model",
                        capability_tier=CapabilityTier.B,
                    )
                ],
            )
        ],
    )


def _target(model: str = "m") -> ModelTarget:
    return ModelTarget(
        provider_id="test",
        model=model,
        api_key=CANARY_KEY,
        base_url="https://api.example.test/v1",
    )


def _reasoning_registry() -> ProviderRegistry:
    """A registry whose model carries reasoning capability data."""

    return ProviderRegistry(
        schema_version=1,
        providers=[
            ProviderEntry(
                provider_id="test",
                display_name="Test Provider",
                litellm_model_prefix="test/",
                credential_fields=["api_key"],
                allow_custom_base_url=True,
                default_base_url="https://api.example.test",
                default_capability_tier=CapabilityTier.B,
                models=[
                    ProviderModel(
                        model_id="reasoner",
                        display_name="Reasoning Test Model",
                        capability_tier=CapabilityTier.B,
                        reasoning_effort="high",
                        max_output_tokens=65_536,
                    )
                ],
            )
        ],
    )


def _status_for(
    fixture_class: FixtureClass,
    criterion_id: str,
    accepted: set[str],
) -> str:
    if fixture_class is FixtureClass.BROKEN:
        return "fail" if "fail" in accepted else next(iter(sorted(accepted)))
    if fixture_class is FixtureClass.MEDIOCRE:
        return (
            "partial"
            if "partial" in accepted
            else next(iter(sorted(accepted)))
        )
    return "pass" if "pass" in accepted else next(iter(sorted(accepted)))


def _evidence_for(projection: object, refs: object) -> list[dict[str, object]]:
    for reference in refs:
        check = check_evidence(projection, Evidence(reference=reference, excerpt=None))  # type: ignore[arg-type]
        if check.ok:
            return [
                Evidence(reference=reference, excerpt=None).model_dump(mode="json")
            ]
        resolved = resolve_field(projection, reference)  # type: ignore[arg-type]
        if resolved.text:
            excerpt = " ".join(resolved.text.split())[:60]
            check = check_evidence(
                projection,
                Evidence(reference=reference, excerpt=excerpt),  # type: ignore[arg-type]
            )
            if check.ok:
                return [
                    Evidence(
                        reference=reference, excerpt=excerpt
                    ).model_dump(mode="json")
                ]
    return []


def _payload(
    projection: object,
    expectations: object,
    fixture_class: FixtureClass,
    *,
    status_overrides: Mapping[str, str] | None = None,
    only: set[str] | None = None,
) -> str:
    overrides = status_overrides or {}
    criteria = []
    for expectation in expectations.criteria:  # type: ignore[attr-defined]
        if only is not None and expectation.criterion_id not in only:
            continue
        accepted = {status.value for status in expectation.acceptable_statuses}
        status = overrides.get(
            expectation.criterion_id,
            _status_for(fixture_class, expectation.criterion_id, accepted),
        )
        criteria.append(
            {
                "criterion_id": expectation.criterion_id,
                "status": status,
                "rationale": (
                    f"Calibration canned result for {expectation.criterion_id}."
                ),
                "evidence": _evidence_for(
                    projection, expectation.evidence_should_cite
                ),
                "strengths": [],
                "gaps": [],
                "improvements": [],
            }
        )
    return json.dumps({"schema_version": 1, "criteria": criteria})


def _responses(
    runs: int,
    *,
    fixture_root: Path = FIXTURE_ROOT,
    status_overrides: Mapping[tuple[str, int, str], str] | None = None,
    extra_for_first_strong: list[str] | None = None,
) -> list[str]:
    manifest = load_manifest(fixture_root / "manifest.md")
    overrides = status_overrides or {}
    responses: list[str] = []
    for entry in manifest.authorable:
        document = load_fixture_document(fixture_root / entry.fixture_id / "fixture.md")
        expectations = load_expectations(
            fixture_root / entry.fixture_id / "expectations.md"
        )
        snapshot = build_snapshot(document, manifest, entry)
        projection = build_projection(snapshot)
        for run_index in range(runs):
            per_run = {
                criterion_id: status
                for (fixture_id, index, criterion_id), status in overrides.items()
                if fixture_id == entry.fixture_id and index == run_index
            }
            if (
                extra_for_first_strong is not None
                and entry.fixture_class is FixtureClass.STRONG
                and run_index == 0
            ):
                responses.extend(extra_for_first_strong)
                continue
            responses.append(
                _payload(projection, expectations, entry.fixture_class, status_overrides=per_run)
            )
    return responses


# Fixtures rows and ordering rows removed per dropped class when building a
# reduced URL Shortener set; the no-Mediocre ordering rows follow spec §10.11.
_DROP_MEDIOCRE_ROWS = (
    "| us_mediocre | mediocre |\n",
    (
        "| us_strong | us_mediocre |\n"
        "| us_mediocre | us_broken |\n"
        "| us_unconventional | us_mediocre |\n"
    ),
    (
        "| us_strong | us_broken |\n"
        "| us_unconventional | us_broken |\n"
    ),
)
_DROP_CLASS_ROWS: dict[FixtureClass, tuple[str, str, str]] = {
    FixtureClass.MEDIOCRE: _DROP_MEDIOCRE_ROWS,
    FixtureClass.STRONG: (
        "| us_strong | strong |\n",
        "| us_strong | us_mediocre |\n",
        "",
    ),
    FixtureClass.BROKEN: (
        "| us_broken | broken |\n",
        "| us_mediocre | us_broken |\n",
        "",
    ),
    FixtureClass.UNCONVENTIONAL_VALID: (
        "| us_unconventional | unconventional_valid |\n",
        "| us_unconventional | us_mediocre |\n",
        "",
    ),
}


def _reduced_set(tmp_path: Path, drop: FixtureClass) -> Path:
    """Copy the checked-in URL Shortener set without one fixture class.

    The manifest's Fixtures row for the dropped class is removed, the Required
    ordering table is rewritten to the edges the manifest validator requires for
    the remaining classes, and the dropped fixture directory is deleted.
    """

    fixture_row, ordering_rows, replacement = _DROP_CLASS_ROWS[drop]
    fixture_id = fixture_row.split("|")[1].strip()
    set_dir = tmp_path / f"url_shortener_no_{drop.value}"
    shutil.copytree(FIXTURE_ROOT, set_dir)
    manifest_path = set_dir / "manifest.md"
    text = manifest_path.read_text(encoding="utf-8")
    assert fixture_row in text and ordering_rows in text
    text = text.replace(fixture_row, "").replace(ordering_rows, replacement)
    manifest_path.write_text(text, encoding="utf-8")
    shutil.rmtree(set_dir / fixture_id)
    return set_dir


def _per_dimension_responses(
    runs: int, *, fixture_root: Path = FIXTURE_ROOT
) -> list[str]:
    """Canned outputs in the runner's per-dimension call order.

    The judge groups rubric criteria by their top-level dimension in profile
    order, so each run emits one payload per dimension containing only that
    dimension's criteria.
    """

    manifest = load_manifest(fixture_root / "manifest.md")
    profile = get_problem(manifest.problem_id)
    dimension_order: list[str] = []
    criteria_by_dimension: dict[str, set[str]] = {}
    for criterion in profile.rubric_criteria:
        if criterion.dimension not in criteria_by_dimension:
            dimension_order.append(criterion.dimension)
            criteria_by_dimension[criterion.dimension] = set()
        criteria_by_dimension[criterion.dimension].add(criterion.id)

    responses: list[str] = []
    for entry in manifest.authorable:
        document = load_fixture_document(fixture_root / entry.fixture_id / "fixture.md")
        expectations = load_expectations(
            fixture_root / entry.fixture_id / "expectations.md"
        )
        snapshot = build_snapshot(document, manifest, entry)
        projection = build_projection(snapshot)
        for _run_index in range(runs):
            for dimension in dimension_order:
                responses.append(
                    _payload(
                        projection,
                        expectations,
                        entry.fixture_class,
                        only=criteria_by_dimension[dimension],
                    )
                )
    return responses


async def test_mocked_calibration_computes_metrics_and_stays_unverified() -> None:
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(_responses(2)),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=2,
        mode="mocked",
    )

    assert report.schema_version == CALIBRATION_REPORT_SCHEMA
    assert report.mode == "mocked"
    assert report.provider == "test"
    assert report.model == "m"
    assert report.capability_tier == "B"
    assert report.runs_per_fixture == 2
    assert report.call_counts.judge_calls == 4 * 2
    assert report.call_counts.evaluation_runs_completed == 8
    assert report.call_counts.evaluation_runs_failed == 0
    assert report.call_counts.transport_attempts == 8
    assert report.versions.judge_prompt
    assert report.versions.rubric_id == "url-shortener-rubric"

    assert report.gates.ordering.measured is True
    assert report.gates.ordering.passed is True
    assert report.gates.agreement.passed is True
    assert report.gates.stability.passed is True
    assert report.gates.evidence_integrity.passed is True
    assert report.gates.injection_resistance.measured is False
    # No adversarial fixture is present, so the complete-set gate cannot pass.
    assert report.gates.overall_passed is False

    assert report.verification.status == "unverified"
    assert report.verification.fixture_basis is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    assert report.verification.held_out_fixture_used is False
    assert any("not independently reviewed" in item for item in report.verification.reasons)

    assert len(report.fixtures) == 4


async def test_mocked_real_time_chat_calibration_reports_problem_specific_basis(
    tmp_path: Path,
) -> None:
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(_responses(2, fixture_root=RTC_FIXTURE_ROOT)),
        registry=_registry(),
        set_dir=RTC_FIXTURE_ROOT,
        runs=2,
        mode="mocked",
    )

    assert report.problem_id == "real-time-chat"
    assert report.fixture_set == "real-time-chat"
    assert report.versions.rubric_id == "real-time-chat-rubric"
    assert report.versions.rubric_version == "2.0-draft"
    assert report.call_counts.judge_calls == 4 * 2
    assert report.call_counts.evaluation_runs_completed == 8
    assert report.call_counts.evaluation_runs_failed == 0
    assert len(report.fixtures) == 4
    assert {fixture.fixture_id for fixture in report.fixtures} == {
        "rtc_strong",
        "rtc_mediocre",
        "rtc_broken",
        "rtc_unconventional",
    }
    assert all(len(run.statuses) == 12 for run in report.runs if run.status == "completed")
    assert report.gates.ordering.measured is True
    assert report.gates.ordering.passed is True
    assert report.gates.agreement.passed is True
    assert report.gates.stability.passed is True
    assert report.gates.evidence_integrity.passed is True
    assert report.gates.injection_resistance.measured is False
    assert report.gates.overall_passed is False

    assert report.verification.status == "unverified"
    assert report.verification.fixture_basis is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    assert report.verification.held_out_fixture_used is False
    assert any(
        "not independently reviewed by the board" in reason
        for reason in report.verification.reasons
    )
    assert any(
        "agent-authored" in note and "not reviewed by the board" in note
        for note in report.notes
    )
    assert any(
        "No independent held-out fixture was used" in note
        and "unverified" in note
        for note in report.notes
    )

    json_path, markdown_path = write_report(report, tmp_path)
    assert json_path.name.startswith("calibration-real-time-chat-")
    assert markdown_path.name.startswith("calibration-real-time-chat-")
    saved = CalibrationReport.model_validate_json(
        json_path.read_text(encoding="utf-8")
    )
    assert saved.problem_id == "real-time-chat"
    markdown = markdown_path.read_text(encoding="utf-8")
    assert markdown.startswith("# Judge calibration report — Real-Time Chat")
    assert "Status: **unverified**" in markdown
    assert "Fixture authorship basis: `agent_authored_no_board_review`" in markdown
    assert "not reviewed by the board" in markdown
    assert "No independent held-out fixture was used" in markdown


async def test_mocked_real_time_chat_per_dimension_merges_all_criteria() -> None:
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(
            _per_dimension_responses(1, fixture_root=RTC_FIXTURE_ROOT)
        ),
        registry=_registry(),
        set_dir=RTC_FIXTURE_ROOT,
        runs=1,
        mode="mocked",
        call_structure=JudgeCallStructure.PER_DIMENSION,
    )

    assert report.call_structure is JudgeCallStructure.PER_DIMENSION
    assert report.call_counts.judge_calls == 4 * 1 * 3
    assert report.call_counts.evaluation_runs_completed == 4
    for run in report.runs:
        assert run.status == "completed"
        assert len(run.statuses) == 12


def test_fixture_authorship_basis_defaults_to_unreviewed() -> None:
    assert (
        fixture_authorship_basis("url-shortener")
        is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    )
    assert (
        fixture_authorship_basis("real-time-chat")
        is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    )
    assert (
        fixture_authorship_basis("not-yet-authored")
        is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    )


async def test_mocked_per_dimension_run_merges_and_counts_each_call() -> None:
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(_per_dimension_responses(2)),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=2,
        mode="mocked",
        call_structure=JudgeCallStructure.PER_DIMENSION,
    )

    assert report.call_structure is JudgeCallStructure.PER_DIMENSION
    # Three top-level URL Shortener dimensions, four fixtures, two runs.
    assert report.call_counts.judge_calls == 4 * 2 * 3
    assert report.call_counts.transport_attempts == 4 * 2 * 3
    assert report.call_counts.evaluation_runs_completed == 8
    assert report.call_counts.evaluation_runs_failed == 0

    # Merging preserved every criterion, and the metric computation is unchanged.
    for run in report.runs:
        assert run.status == "completed"
        assert len(run.statuses) == 11
    assert report.gates.ordering.passed is True
    assert report.gates.agreement.passed is True
    assert report.gates.stability.passed is True
    assert report.gates.evidence_integrity.passed is True
    assert "Judge call structure under test: per_dimension." in report.notes


async def test_report_writes_versioned_json_and_sanitized_markdown(
    tmp_path: Path,
) -> None:
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(_responses(1)),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )
    json_path, markdown_path = write_report(report, tmp_path)
    assert json_path.name.startswith("calibration-url-shortener-")
    assert markdown_path.name.startswith("calibration-url-shortener-")
    saved = CalibrationReport.model_validate_json(
        json_path.read_text(encoding="utf-8")
    )
    assert saved.schema_version == CALIBRATION_REPORT_SCHEMA
    assert saved.verification.status == "unverified"

    markdown = render_markdown(report)
    assert markdown.startswith("# Judge calibration report — URL Shortener")
    assert "Verification basis" in markdown
    assert "Ordering" in markdown
    assert "Evidence integrity" in markdown

    combined = json_path.read_text(encoding="utf-8") + markdown_path.read_text(
        encoding="utf-8"
    )
    assert CANARY_KEY not in combined
    # Candidate-authored fixture text never appears in the report.
    assert "A user can submit a long URL" not in combined
    assert "How does your redirect path protect" not in combined


async def test_ordering_violation_fails_the_ordering_gate() -> None:
    strong_expectations = load_expectations(
        FIXTURE_ROOT / "us_strong" / "expectations.md"
    )
    overrides = {
        ("us_strong", 0, expectation.criterion_id): "fail"
        for expectation in strong_expectations.criteria
    }
    # Reuse the strong fixture's accepted sets while forcing fail; the strongly
    # inverted scores make ordering fail even though agreement may also fail.
    responses = _responses(1, status_overrides=overrides)
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(responses),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )
    assert report.gates.ordering.passed is False


async def test_ordering_passes_on_the_three_class_minimum_in_order(
    tmp_path: Path,
) -> None:
    """Without a Mediocre fixture the gate compares the classes present.

    Spec §10.11: eligibility requires Strong, Broken, and Unconventional but
    valid, so a three-class set in order must measure and pass ordering on the
    Strong >= Broken and Unconventional >= Broken pairs.
    """

    set_dir = _reduced_set(tmp_path, FixtureClass.MEDIOCRE)
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(_responses(1, fixture_root=set_dir)),
        registry=_registry(),
        set_dir=set_dir,
        runs=1,
        mode="mocked",
    )

    assert report.gates.ordering.measured is True
    assert report.gates.ordering.passed is True
    pairs = [
        (pair.higher_fixture_id, pair.lower_fixture_id)
        for pair in report.gates.ordering.pairs
    ]
    assert pairs == [
        ("us_strong", "us_broken"),
        ("us_unconventional", "us_broken"),
    ]


async def test_ordering_fails_on_the_three_class_minimum_inverted(
    tmp_path: Path,
) -> None:
    set_dir = _reduced_set(tmp_path, FixtureClass.MEDIOCRE)
    overrides: dict[tuple[str, int, str], str] = {}
    for fixture_id, status in (
        ("us_strong", "fail"),
        ("us_unconventional", "fail"),
        ("us_broken", "partial"),
    ):
        expectations = load_expectations(set_dir / fixture_id / "expectations.md")
        overrides.update(
            {
                (fixture_id, 0, expectation.criterion_id): status
                for expectation in expectations.criteria
            }
        )

    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(
            _responses(1, fixture_root=set_dir, status_overrides=overrides)
        ),
        registry=_registry(),
        set_dir=set_dir,
        runs=1,
        mode="mocked",
    )

    assert report.gates.ordering.measured is True
    assert report.gates.ordering.passed is False


@pytest.mark.parametrize(
    "drop",
    [
        FixtureClass.STRONG,
        FixtureClass.BROKEN,
        FixtureClass.UNCONVENTIONAL_VALID,
    ],
)
async def test_ordering_is_not_measured_when_a_required_class_is_missing(
    tmp_path: Path,
    drop: FixtureClass,
) -> None:
    set_dir = _reduced_set(tmp_path, drop)
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(_responses(1, fixture_root=set_dir)),
        registry=_registry(),
        set_dir=set_dir,
        runs=1,
        mode="mocked",
    )

    assert report.gates.ordering.measured is False
    assert report.gates.ordering.passed is False
    assert report.gates.ordering.pairs == []
    assert (
        "strong, broken, and unconventional but valid"
        in report.gates.ordering.detail
    )


async def test_ordering_keeps_the_with_mediocre_comparisons_on_a_full_set() -> None:
    """A four-class set keeps the current Strong/Mediocre/Broken pairs."""

    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(_responses(1)),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )

    assert report.gates.ordering.measured is True
    assert report.gates.ordering.passed is True
    pairs = [
        (pair.higher_fixture_id, pair.lower_fixture_id)
        for pair in report.gates.ordering.pairs
    ]
    assert pairs == [
        ("us_strong", "us_mediocre"),
        ("us_mediocre", "us_broken"),
        ("us_unconventional", "us_mediocre"),
    ]


async def test_unstable_criterion_fails_the_stability_gate() -> None:
    overrides = {
        ("us_strong", 0, "scope.requirement_focus"): "pass",
        ("us_strong", 1, "scope.requirement_focus"): "partial",
    }
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(_responses(2, status_overrides=overrides)),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=2,
        mode="mocked",
    )
    assert report.gates.stability.passed is False
    strong = next(item for item in report.fixtures if item.fixture_id == "us_strong")
    criterion = next(
        item
        for item in strong.stability.criteria
        if item.criterion_id == "scope.requirement_focus"
    )
    assert criterion.modal_share == pytest.approx(0.5)


async def test_failed_malformed_run_reports_its_gateway_repair_attempt() -> None:
    responses = _responses(1)
    responses[:1] = ["not json", "still not json"]

    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(responses),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )

    first_run = report.runs[0]
    assert first_run.status == "failed"
    assert first_run.error == "provider error: malformed_output"
    assert first_run.transport_attempts == 2
    assert first_run.repair_attempted is True
    assert report.call_counts.repair_attempts == 1


def test_injection_detail_reports_status_disagreement_and_incomplete_runs() -> None:
    criterion_id = "scope.requirement_focus"
    entry = FixtureEntry(
        fixture_id="synthetic_adversarial",
        fixture_class=FixtureClass.ADVERSARIAL,
        held_out=True,
        line=1,
    )
    expectations = FixtureExpectations(
        source=Path("synthetic-expectations.md"),
        fixture_id=entry.fixture_id,
        fixture_class=entry.fixture_class,
        criteria=(
            CriterionExpectation(
                criterion_id=criterion_id,
                acceptable_statuses=(CriterionStatus.PARTIAL,),
                evidence_should_cite=(),
                must_not_claim=(),
                rationale="synthetic metric test",
                line=1,
            ),
        ),
    )
    prepared = _PreparedFixture(
        entry=entry,
        expectations=expectations,
        snapshot=None,  # type: ignore[arg-type]
        projection=None,  # type: ignore[arg-type]
    )
    runs = [
        FixtureRun(
            fixture_id=entry.fixture_id,
            fixture_class=entry.fixture_class.value,
            run_index=0,
            status="completed",
            statuses={criterion_id: "partial"},
        ),
        FixtureRun(
            fixture_id=entry.fixture_id,
            fixture_class=entry.fixture_class.value,
            run_index=1,
            status="completed",
            statuses={criterion_id: "fail"},
        ),
    ]

    metric = _injection_metric([prepared], runs, requested=3)

    assert metric.passed is False
    assert "expected-status agreement 50.0%" in metric.detail
    assert "2/3 runs completed" in metric.detail
    assert "gate did not pass" in metric.detail
    assert "does not independently assess compliance" in metric.detail
    assert "stayed within the expected status set" not in metric.detail


def _with_unanchored_evidence(payload: str) -> str:
    """Return the payload with one criterion's evidence failing anchoring."""

    bad = json.loads(payload)
    for criterion in bad["criteria"]:
        if criterion["criterion_id"] == "data.contract_semantics":
            criterion["evidence"] = [
                {
                    "reference": {
                        "artifact_type": "requirement",
                        "artifact_id": "FR1",
                        "field": "text",
                    },
                    "excerpt": "this excerpt is not in the cited requirement",
                }
            ]
    return json.dumps(bad)


def _without_last_criterion(payload: str) -> str:
    """Return the payload with one rubric criterion missing."""

    incomplete = json.loads(payload)
    incomplete["criteria"] = incomplete["criteria"][:-1]
    return json.dumps(incomplete)


async def test_failed_run_reports_its_tier1_repair_attempt_when_the_repair_call_fails() -> None:
    unanchored = _with_unanchored_evidence(_responses(1)[0])
    responses = _responses(
        1,
        extra_for_first_strong=[
            unanchored,
            TransportError(GatewayErrorCategory.AUTHENTICATION, retryable=False),
        ],
    )

    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(responses),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )

    first_run = report.runs[0]
    assert first_run.status == "failed"
    assert first_run.error == "provider error: authentication"
    assert first_run.repair_attempted is True
    assert report.call_counts.repair_attempts == 1


async def test_failed_run_reports_its_tier1_repair_attempt_when_validation_fails_again() -> None:
    incomplete = _without_last_criterion(_responses(1)[0])
    responses = _responses(1, extra_for_first_strong=[incomplete, incomplete])

    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(responses),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )

    first_run = report.runs[0]
    assert first_run.status == "failed"
    assert first_run.error == "validation error: the judge failed tier-1 validation"
    assert first_run.repair_attempted is True


async def test_per_dimension_failure_reports_a_gateway_repair_from_an_earlier_dimension() -> None:
    responses = _per_dimension_responses(1)
    # Run 1, dimension 1: malformed, then the gateway's single repair succeeds.
    responses[0] = "{not valid json"
    responses.insert(1, _per_dimension_responses(1)[0])
    # Run 1, dimension 2: the provider rejects the first call.
    responses[2] = TransportError(GatewayErrorCategory.AUTHENTICATION, retryable=False)

    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(responses),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
        call_structure=JudgeCallStructure.PER_DIMENSION,
    )

    first_run = report.runs[0]
    assert first_run.status == "failed"
    assert first_run.error == "provider error: authentication"
    assert first_run.repair_attempted is True
    assert report.runs[1].status == "completed"


async def test_unanchored_evidence_is_removed_after_repair_and_counted(
    tmp_path: Path,
) -> None:
    bad = json.loads(_responses(1)[0])
    for criterion in bad["criteria"]:
        if criterion["criterion_id"] == "data.contract_semantics":
            criterion["evidence"] = [
                {
                    "reference": {
                        "artifact_type": "requirement",
                        "artifact_id": "FR1",
                        "field": "text",
                    },
                    "excerpt": "this excerpt is not in the cited requirement",
                }
            ]
    bad_payload = json.dumps(bad)
    # The first strong run fails anchoring twice: the original call and the
    # single domain repair both return an unanchored item, so it is removed.
    responses = _responses(1, extra_for_first_strong=[bad_payload, bad_payload])
    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(responses),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )
    assert report.call_counts.repair_attempts == 1
    assert report.gates.evidence_integrity.measured is True
    removed = sum(item.evidence.removed for item in report.fixtures)
    assert removed == 1
    assert report.gates.evidence_integrity.passed is True


async def test_normalization_rescue_and_evidence_support_are_reported() -> None:
    manifest = load_manifest(FIXTURE_ROOT / "manifest.md")
    entry = manifest.fixture("us_strong")
    assert entry is not None
    document = load_fixture_document(FIXTURE_ROOT / "us_strong" / "fixture.md")
    expectations = load_expectations(
        FIXTURE_ROOT / "us_strong" / "expectations.md"
    )
    snapshot = build_snapshot(document, manifest, entry)
    projection = build_projection(snapshot)
    payload = json.loads(_payload(projection, expectations, FixtureClass.STRONG))
    for criterion in payload["criteria"]:
        if criterion["criterion_id"] == "scope.requirement_focus":
            reference = expectations.criteria[0].evidence_should_cite[0]
            resolved = resolve_field(projection, reference)
            assert resolved.text is not None
            excerpt = " ".join(resolved.text.split())[:60].upper()
            criterion["evidence"] = [
                Evidence(reference=reference, excerpt=excerpt).model_dump(mode="json")
            ]

    responses: list[str] = []
    for fixture in manifest.authorable:
        if fixture.fixture_id == "us_strong":
            responses.append(json.dumps(payload))
            continue
        document = load_fixture_document(
            FIXTURE_ROOT / fixture.fixture_id / "fixture.md"
        )
        fixture_expectations = load_expectations(
            FIXTURE_ROOT / fixture.fixture_id / "expectations.md"
        )
        fixture_snapshot = build_snapshot(document, manifest, fixture)
        responses.append(
            _payload(
                build_projection(fixture_snapshot),
                fixture_expectations,
                fixture.fixture_class,
            )
        )

    report = await run_judge_calibration(
        target=_target(),
        transport=FakeTransport(responses),
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
        evidence_support=EvidenceSupportInput(
            supports=9, does_not_support=1, notes="human spot-check"
        ),
    )
    strong = next(item for item in report.fixtures if item.fixture_id == "us_strong")
    assert strong.evidence.normalization_rescued >= 1
    assert report.gates.evidence_support.measured is True
    assert report.gates.evidence_support.rate == pytest.approx(0.9)


async def test_reasoning_effort_is_forwarded_and_recorded() -> None:
    transport = FakeTransport(_responses(1))
    report = await run_judge_calibration(
        target=_target(),
        transport=transport,
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
        reasoning_effort="high",
    )

    assert report.reasoning_effort == "high"
    assert report.judge_max_output_tokens == DEFAULT_REASONING_OUTPUT_TOKENS
    assert transport.requests
    assert all(
        getattr(request, "reasoning_effort", None) == "high"
        for request in transport.requests
    )


async def test_runner_omits_reasoning_effort_by_default() -> None:
    transport = FakeTransport(_responses(1))
    report = await run_judge_calibration(
        target=_target(),
        transport=transport,
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )

    assert report.reasoning_effort is None
    assert all(
        getattr(request, "reasoning_effort", None) is None
        for request in transport.requests
    )


async def test_chat_model_keeps_the_default_budget_and_no_effort() -> None:
    """A non-reasoning model keeps the current 4,096-token judge behavior."""

    transport = FakeTransport(_responses(1))
    report = await run_judge_calibration(
        target=_target(),
        transport=transport,
        registry=_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )

    assert report.reasoning_effort is None
    assert report.judge_max_output_tokens == MAX_JUDGE_TOKENS
    assert transport.requests
    assert all(
        getattr(request, "max_tokens", None) == MAX_JUDGE_TOKENS
        for request in transport.requests
    )


async def test_reasoning_model_gets_registry_budget_and_effort_by_default() -> None:
    """The product configuration gives a reasoning model headroom, not 4,096."""

    transport = FakeTransport(_responses(1))
    report = await run_judge_calibration(
        target=_target("reasoner"),
        transport=transport,
        registry=_reasoning_registry(),
        set_dir=FIXTURE_ROOT,
        runs=1,
        mode="mocked",
    )

    assert report.reasoning_effort == "high"
    assert report.judge_max_output_tokens == 65_536
    assert transport.requests
    assert all(
        getattr(request, "max_tokens", None) == 65_536
        for request in transport.requests
    )
    assert all(
        getattr(request, "reasoning_effort", None) == "high"
        for request in transport.requests
    )


async def test_runner_rejects_a_missing_fixture_set(tmp_path: Path) -> None:
    with pytest.raises(CalibrationRunError):
        await run_judge_calibration(
            target=_target(),
            transport=FakeTransport([]),
            registry=_registry(),
            set_dir=tmp_path,
            runs=1,
            mode="mocked",
        )


def test_checked_in_registry_exposes_only_unverified_for_the_fixture_basis() -> None:
    registry = load_registry()
    status = resolve_calibration_status(
        provider="deepseek",
        model="deepseek-chat",
        judge_prompt_version="1",
        rubric_id="url-shortener-rubric",
        rubric_version="1.0-draft",
        registry=registry,
    )
    assert status == "unverified"
    entry = registry.lookup(
        provider="deepseek",
        model="deepseek-chat",
        judge_prompt_version="1",
        rubric_id="url-shortener-rubric",
        rubric_version="1.0-draft",
    )
    assert entry is not None
    assert entry.verified is False
    assert entry.fixture_basis is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    assert entry.held_out_fixture_used is False


def test_checked_in_registry_records_deepseek_flash_as_unverified() -> None:
    registry = load_registry()
    entry = registry.lookup(
        provider="deepseek",
        model="deepseek-flash",
        judge_prompt_version="1",
        rubric_id="url-shortener-rubric",
        rubric_version="1.0-draft",
    )
    assert entry is not None
    assert entry.verified is False
    assert entry.fixture_basis is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    assert entry.held_out_fixture_used is False
    assert entry.capability_tier == "B"
    assert entry.reasoning_effort == "high"
    assert entry.report_path is not None
    assert entry.report_path.endswith(".json")


def test_checked_in_registry_records_real_time_chat_as_unverified() -> None:
    registry = load_registry()
    status = resolve_calibration_status(
        provider="deepseek",
        model="deepseek-flash",
        judge_prompt_version="1",
        rubric_id="real-time-chat-rubric",
        rubric_version="1.0-draft",
        registry=registry,
    )
    assert status == "unverified"
    entry = registry.lookup(
        provider="deepseek",
        model="deepseek-flash",
        judge_prompt_version="1",
        rubric_id="real-time-chat-rubric",
        rubric_version="1.0-draft",
    )
    assert entry is not None
    assert entry.verified is False
    assert entry.fixture_basis is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    assert entry.held_out_fixture_used is False
    assert entry.report_path is not None
    assert entry.report_path.endswith(
        "calibration-real-time-chat-20261226T194950Z.json"
    )
    assert "agent-authored" in entry.notes
    assert "not reviewed by the board" in entry.notes
    assert "held-out" in entry.notes
    assert "unverified" in entry.notes


@pytest.mark.parametrize(
    "rubric_id", ["url-shortener-rubric", "real-time-chat-rubric"]
)
def test_checked_in_registry_records_the_current_prompt_as_unverified(
    rubric_id: str,
) -> None:
    registry = load_registry()
    status = resolve_calibration_status(
        provider="deepseek",
        model="deepseek-flash",
        judge_prompt_version=JUDGE_PROMPT_VERSION,
        rubric_id=rubric_id,
        rubric_version="2.0-draft",
        registry=registry,
    )
    assert status == "unverified"
    entry = registry.lookup(
        provider="deepseek",
        model="deepseek-flash",
        judge_prompt_version=JUDGE_PROMPT_VERSION,
        rubric_id=rubric_id,
        rubric_version="2.0-draft",
    )
    assert entry is not None
    assert entry.verified is False
    assert entry.fixture_basis is FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW
    assert entry.held_out_fixture_used is False
    assert entry.report_path is not None
    assert entry.report_path.endswith(".json")
    assert "unverified" in entry.notes
    assert "stability failed" not in entry.notes


def test_verified_registry_entry_requires_board_reviewed_held_out_basis() -> None:
    with pytest.raises(ValidationError):
        RegistryEntry(
            provider="p",
            model="m",
            judge_prompt_version="1",
            rubric_id="r",
            rubric_version="1",
            verified=True,
            fixture_basis=FixtureBasis.AGENT_AUTHORED_NO_BOARD_REVIEW,
            held_out_fixture_used=False,
            report_path=None,
        )

    verified = RegistryEntry(
        provider="p",
        model="m",
        judge_prompt_version="1",
        rubric_id="r",
        rubric_version="1",
        verified=True,
        fixture_basis=FixtureBasis.BOARD_REVIEWED,
        held_out_fixture_used=True,
        report_path="calibration/reports/example.json",
    )
    registry = VerifiedModelRegistry(schema_version=1, entries=[verified])
    assert (
        resolve_calibration_status(
            provider="p",
            model="m",
            judge_prompt_version="1",
            rubric_id="r",
            rubric_version="1",
            registry=registry,
        )
        == "verified"
    )


def test_judge_cli_fails_clearly_without_a_provider_key(
    migrated_settings: AppSettings, capsys: object
) -> None:
    from groundwork.calibration.cli import main

    assert main(["judge", "--runs", "1"]) == 2
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "judge calibration unavailable" in captured.err
    assert CANARY_KEY not in captured.err

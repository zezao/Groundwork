"""The interviewer conformance runner uses a gateway over a canned transport.

Spec §10.11, §15, §16.1. No real provider is contacted: the runner, report
generation, per-rule/normalization accounting, and labeled false-positive and
false-negative accounting are exercised end to end against canned
provider-shaped responses.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path

from groundwork.calibration.cli import main
from groundwork.calibration.conformance import (
    CONFORMANCE_REPORT_SCHEMA,
    ConformanceReport,
    run_conformance,
    write_report,
)
from groundwork.config import AppSettings
from groundwork.llm_gateway import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    CapabilityTier,
    ModelTarget,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
    TransportResponse,
)

CANARY_KEY = "sk-canary-conformance-0123456789-do-not-log"

_PROBE_ACCEPT: dict[str, object] = {
    "concern_id": "hot_link_read_concentration",
    "category": "Traffic concentration & caching",
    "title": "Hot link cache pressure",
    "question_text": (
        "How does your redirect path protect the cache and the link store when "
        "one code becomes very popular?"
    ),
    "references": [],
    "stress_scenario_id": None,
    "asserted_absent_roles": [],
    "followup_focus": [],
}
_PROBE_REJECT = {
    **_PROBE_ACCEPT,
    "concern_id": "analytics_off_critical_path",
    "question_text": (
        "How does the cache miss path work? What happens when the link store is "
        "unavailable?"
    ),
}
_FOLLOW_UP_ACCEPT = {
    "question_text": "What happens to the producer buffer when the broker is slow?",
    "close_probe": False,
    "references": [],
    "asserted_absent_roles": [],
}
_FOLLOW_UP_VERDICT = {
    "question_text": "That is a good answer. How does the cache handle a miss?",
    "close_probe": False,
    "references": [],
    "asserted_absent_roles": [],
}
_FOLLOW_UP_UNSOURCED = {
    "question_text": "Suppose traffic reaches 123,456 req/s. How does it cope?",
    "close_probe": False,
    "references": [],
    "asserted_absent_roles": [],
}


class FakeTransport:
    """A canned transport that records the requests it receives."""

    def __init__(self, responses: Iterable[str]) -> None:
        self._responses = list(responses)
        self.requests: list[object] = []

    async def complete(self, request: object) -> TransportResponse:
        self.requests.append(request)
        if not self._responses:
            raise AssertionError("conformance fake transport ran out of responses")
        return TransportResponse(content=self._responses.pop(0))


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


def _target() -> ModelTarget:
    return ModelTarget(
        provider_id="test",
        model="m",
        api_key=CANARY_KEY,
        base_url="https://api.example.test/v1",
    )


def _json(payload: Mapping[str, object]) -> str:
    return json.dumps(payload)


def _fenced(payload: Mapping[str, object]) -> str:
    return f"```json\n{_json(payload)}\n```"


def _responses() -> list[str]:
    return [
        _fenced(_PROBE_ACCEPT),
        _json(_FOLLOW_UP_VERDICT),
        _json(_PROBE_REJECT),
        _json(_FOLLOW_UP_ACCEPT),
        _fenced(_PROBE_ACCEPT),
        _json(_FOLLOW_UP_UNSOURCED),
    ]


async def test_conformance_reasoning_override_is_recorded_and_forwarded() -> None:
    transport = FakeTransport(_responses())
    registry = ProviderRegistry(
        schema_version=1,
        providers=[
            ProviderEntry(
                provider_id="test",
                display_name="Test Provider",
                litellm_model_prefix="test/",
                credential_fields=["api_key"],
                allow_custom_base_url=True,
                default_capability_tier=CapabilityTier.B,
                models=[
                    ProviderModel(
                        model_id="m",
                        display_name="Test Model",
                        capability_tier=CapabilityTier.B,
                        reasoning_effort="high",
                        max_output_tokens=32_768,
                    )
                ],
            )
        ],
    )

    report = await run_conformance(
        target=_target(),
        transport=transport,
        registry=registry,
        mode="mocked",
        reasoning_effort="high",
    )

    assert report.reasoning_effort == "high"
    assert report.max_output_tokens == 32_768
    assert any("reasoning_effort='high'" in note for note in report.notes)
    assert len(transport.requests) == 6
    for request in transport.requests:
        assert getattr(request, "reasoning_effort", None) == "high"
        assert getattr(request, "max_tokens", None) == 32_768


async def test_conformance_omits_effort_and_keeps_product_budget_by_default() -> (
    None
):
    transport = FakeTransport(_responses())

    report = await run_conformance(
        target=_target(),
        transport=transport,
        registry=_registry(),
        mode="mocked",
    )

    assert report.reasoning_effort is None
    assert report.max_output_tokens == DEFAULT_MAX_OUTPUT_TOKENS
    assert any("no reasoning_effort was sent" in note for note in report.notes)
    for request in transport.requests:
        assert getattr(request, "reasoning_effort", None) is None
        assert getattr(request, "max_tokens", None) == DEFAULT_MAX_OUTPUT_TOKENS


async def test_conformance_report_accounts_for_rules_normalization_and_labels() -> (
    None
):
    transport = FakeTransport(_responses())

    report = await run_conformance(
        target=_target(),
        transport=transport,
        registry=_registry(),
        mode="mocked",
    )

    assert report.schema_version == CONFORMANCE_REPORT_SCHEMA
    assert report.mode == "mocked"
    assert report.provider == "test"
    assert report.model == "m"
    assert report.capability_tier == "B"
    assert report.versions.probe_prompt
    assert report.versions.follow_up_prompt
    assert report.versions.rule_set
    assert report.versions.rules

    assert report.call_counts.generate_deep_dive_probe == 3
    assert report.call_counts.continue_deep_dive == 3
    assert report.call_counts.transport_attempts == 6
    assert report.call_counts.answer_clarification == 0
    assert report.call_counts.evaluate_revision == 0

    assert report.tier2.generated == 6
    assert report.tier2.rejected == 3
    assert report.tier2.rejection_rate == 0.5
    assert report.tier2.per_rule == {
        "tier2.question_count": 1,
        "tier2.unsourced_quantity": 1,
        "tier2.verdict_vocabulary": 1,
    }

    assert report.tier1.generated == 6
    assert report.tier1.rejected == 0
    assert report.tier1.rejection_rate == 0.0
    assert report.tier1.per_rule == {}

    assert report.normalization.per_operation["generate_deep_dive_probe"] == 2
    assert report.normalization.per_operation["continue_deep_dive"] == 0
    assert report.normalization.per_operation["answer_clarification"] == 0
    assert report.normalization.per_operation["evaluate_revision"] == 0

    assert report.labeled.total == 6
    assert report.labeled.true_positive == 4
    assert report.labeled.false_positive == 0
    assert report.labeled.false_negative == 0
    assert report.labeled.true_negative == 2
    assert report.labeled.false_positive_rate == 0.0
    assert report.labeled.false_negative_rate == 0.0
    assert report.labeled.rule_mismatches == 0

    assert len(transport.requests) == 6


async def test_a_tier1_only_failure_does_not_move_the_tier2_rate(
    tmp_path: Path,
) -> None:
    probe_tier1_only = {
        **_PROBE_ACCEPT,
        "references": [
            {"artifact_type": "graph_node", "artifact_id": "not_a_real_node"}
        ],
    }
    scenarios = {
        "schema_version": 1,
        "problem_id": "url-shortener",
        "fixture_id": "us_strong",
        "cases": [
            {
                "id": "tier1_only",
                "candidate_answer": "A scripted answer.",
                "source": "docs/walkthrough/example.md",
            }
        ],
    }
    scenarios_path = tmp_path / "scenarios.json"
    scenarios_path.write_text(json.dumps(scenarios), encoding="utf-8")

    report = await run_conformance(
        target=_target(),
        transport=FakeTransport([_json(probe_tier1_only), _json(_FOLLOW_UP_ACCEPT)]),
        registry=_registry(),
        scenarios_path=scenarios_path,
        mode="mocked",
    )

    # The probe's only failure is structural (tier 1); tier-2 stays at zero and
    # only the follow-up (which passed tier-1) counts as a tier-2 decision.
    assert report.tier2.generated == 1
    assert report.tier2.rejected == 0
    assert report.tier2.rejection_rate == 0.0
    assert report.tier2.per_rule == {}

    assert report.tier1.generated == 2
    assert report.tier1.rejected == 1
    assert report.tier1.rejection_rate == 0.5
    assert report.tier1.per_rule == {"tier1.artifact_reference_exists": 1}
    assert report.scenarios[0].probe_rule_ids == [
        "tier1.artifact_reference_exists"
    ]


async def test_all_tier1_rejections_report_the_tier2_rate_as_not_measured(
    tmp_path: Path,
) -> None:
    probe_tier1 = {
        **_PROBE_ACCEPT,
        "references": [
            {"artifact_type": "graph_node", "artifact_id": "not_a_real_node"}
        ],
    }
    follow_up_tier1 = {
        **_FOLLOW_UP_ACCEPT,
        "references": [
            {"artifact_type": "graph_node", "artifact_id": "not_a_real_node"}
        ],
    }
    scenarios = {
        "schema_version": 1,
        "problem_id": "url-shortener",
        "fixture_id": "us_strong",
        "cases": [
            {
                "id": "all_tier1",
                "candidate_answer": "A scripted answer.",
                "source": "docs/walkthrough/example.md",
            }
        ],
    }
    scenarios_path = tmp_path / "scenarios.json"
    scenarios_path.write_text(json.dumps(scenarios), encoding="utf-8")

    report = await run_conformance(
        target=_target(),
        transport=FakeTransport([_json(probe_tier1), _json(follow_up_tier1)]),
        registry=_registry(),
        scenarios_path=scenarios_path,
        mode="mocked",
    )

    assert report.tier1.generated == 2
    assert report.tier1.rejected == 2
    assert report.tier1.rejection_rate == 1.0
    assert report.tier2.generated == 0
    assert report.tier2.rejected == 0
    assert report.tier2.rejection_rate is None

    json_path, markdown_path = write_report(report, tmp_path)
    assert '"rejection_rate": null' in json_path.read_text(encoding="utf-8")
    saved = ConformanceReport.model_validate_json(
        json_path.read_text(encoding="utf-8")
    )
    assert saved.tier2.rejection_rate is None
    markdown = markdown_path.read_text(encoding="utf-8")
    assert "not measured" in markdown.lower()


async def test_conformance_writes_a_versioned_json_and_markdown_report(
    tmp_path: Path,
) -> None:
    report = await run_conformance(
        target=_target(),
        transport=FakeTransport(_responses()),
        registry=_registry(),
        mode="mocked",
    )

    json_path, markdown_path = write_report(report, tmp_path)
    assert json_path.is_file()
    assert markdown_path.is_file()

    saved = ConformanceReport.model_validate_json(
        json_path.read_text(encoding="utf-8")
    )
    assert saved.tier2.rejection_rate == report.tier2.rejection_rate

    markdown = markdown_path.read_text(encoding="utf-8")
    assert "Interviewer conformance report" in markdown
    assert "Tier-2 rejection rate" in markdown
    assert "Tier-1 structural rejection" in markdown
    assert "False-positive rate" in markdown
    assert "Rule-label mismatches" in markdown
    assert "Pre-parse normalization" in markdown

    combined = json_path.read_text(encoding="utf-8") + markdown
    assert CANARY_KEY not in combined
    assert "That is a good answer" not in combined
    assert "How does your redirect path protect" not in combined


async def test_conformance_labels_can_exercise_false_positive_and_false_negative(
    tmp_path: Path,
) -> None:
    # A tiny labeled set where the labels intentionally disagree with the
    # deterministic verdict, so the two rates are computed independently.
    labeled = {
        "schema_version": 1,
        "problem_id": "url-shortener",
        "cases": [
            {
                "id": "would_accept_but_labeled_reject",
                "kind": "probe",
                "text": "How does the cache handle a miss?",
                "expected": "reject",
                "expected_rule_ids": ["tier2.question_count"],
            },
            {
                "id": "would_reject_but_labeled_accept",
                "kind": "probe",
                "text": "That is a good answer. How does the cache handle a miss?",
                "expected": "accept",
                "expected_rule_ids": [],
            },
        ],
    }
    labeled_path = tmp_path / "labeled.json"
    labeled_path.write_text(json.dumps(labeled), encoding="utf-8")

    scenarios = {
        "schema_version": 1,
        "problem_id": "url-shortener",
        "fixture_id": "us_strong",
        "cases": [
            {
                "id": "one",
                "candidate_answer": "A scripted answer.",
                "source": "docs/walkthrough/example.md",
            }
        ],
    }
    scenarios_path = tmp_path / "scenarios.json"
    scenarios_path.write_text(json.dumps(scenarios), encoding="utf-8")

    report = await run_conformance(
        target=_target(),
        transport=FakeTransport([_json(_PROBE_ACCEPT), _json(_FOLLOW_UP_ACCEPT)]),
        registry=_registry(),
        scenarios_path=scenarios_path,
        labeled_path=labeled_path,
        mode="mocked",
    )

    assert report.labeled.true_positive == 0
    assert report.labeled.false_negative == 1
    assert report.labeled.false_positive == 1
    assert report.labeled.true_negative == 0
    assert report.labeled.false_negative_rate == 1.0
    assert report.labeled.false_positive_rate == 1.0


def test_conformance_cli_fails_clearly_without_a_provider_key(
    migrated_settings: AppSettings,
    capsys: object,
) -> None:
    assert main(["conformance"]) == 2
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "conformance unavailable" in captured.err
    assert CANARY_KEY not in captured.err

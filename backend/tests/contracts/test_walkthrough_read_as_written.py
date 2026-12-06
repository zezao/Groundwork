"""Read-as-written checks over the walkthrough (spec §10.10, §15).

Every rule runs as an ordinary test, so the walkthrough cannot drift away from
what the suite asserts without a failure. The negative tests prove each rule
still rejects; the positive tests prove the walkthrough text passes without
example-specific branches.
"""

from __future__ import annotations

import re

import pytest
from example_material import ExampleMaterial
from walkthrough_material import (
    BASELINE_POPULAR_LINK,
    EXPECTED_CONSIDERATIONS,
    STRESS_SCENARIO,
    Walkthrough,
    WalkthroughRevision,
    build_walkthrough_revision,
    check_citation,
    load_walkthrough,
    validation_context,
)

from groundwork.deep_dives.validation import (
    RULE_EXPECTED_CONSIDERATION_OVERLAP,
    RULE_QUESTION_COUNT,
    RULE_UNSOURCED_QUANTITY,
    RULE_VERDICT_VOCABULARY,
    ProbeValidationContext,
    Quantity,
    StressScenario,
    collect_allowed_quantities,
    extract_quantities,
    validate_artifact_references,
    validate_interviewer_text,
)


@pytest.fixture(scope="module")
def walkthrough() -> Walkthrough:
    return load_walkthrough()


@pytest.fixture(scope="module")
def revision(
    material: ExampleMaterial, walkthrough: Walkthrough
) -> WalkthroughRevision:
    return build_walkthrough_revision(material, walkthrough)


@pytest.fixture(scope="module")
def context(revision: WalkthroughRevision) -> ProbeValidationContext:
    return validation_context(revision.projection)


def test_every_probe_passes_every_read_as_written_rule(
    walkthrough: Walkthrough, context: ProbeValidationContext
) -> None:
    for probe in walkthrough.probes.values():
        assert validate_interviewer_text(probe.question, context) == []
        if probe.follow_up is not None:
            assert validate_interviewer_text(probe.follow_up, context) == []


def test_every_probe_references_exist(
    walkthrough: Walkthrough, revision: WalkthroughRevision
) -> None:
    for probe in walkthrough.probes.values():
        references = [*probe.references]
        if probe.follow_up is not None:
            references.extend(re.findall(r"`([^`]+)`", probe.follow_up))
        assert (
            validate_artifact_references(references, revision.projection) == []
        ), f"probe {probe.order} references an unknown artifact"


def test_scorecard_evidence_resolves_verbatim(
    walkthrough: Walkthrough, revision: WalkthroughRevision
) -> None:
    assert walkthrough.evidence, "scorecard produced no citations"
    for citation in walkthrough.evidence:
        reference, ok = check_citation(revision.projection, citation)
        assert ok, (
            f"{citation.criterion_id} ({reference.artifact_type.value} "
            f"{reference.artifact_id}.{reference.field}) does not anchor: "
            f"{citation.excerpt!r}"
        )


def test_stress_scenario_exceeds_baseline_by_its_multiplier() -> None:
    baseline = BASELINE_POPULAR_LINK
    stress_value = Quantity(5_000.0, "redirects/s")
    multiplier = Quantity(100.0, "x")
    assert StressScenario(
        scenario_id=STRESS_SCENARIO.scenario_id,
        quantities=(stress_value, multiplier),
    ) == STRESS_SCENARIO
    assert stress_value.value == baseline.value * multiplier.value


def test_hypothetical_label_comes_from_the_scenario_id_not_the_text(
    walkthrough: Walkthrough,
) -> None:
    stress_probes = [
        probe for probe in walkthrough.probes.values() if probe.stress_scenario_id
    ]
    assert len(stress_probes) == 1
    probe = stress_probes[0]
    assert probe.stress_scenario_id == STRESS_SCENARIO.scenario_id
    assert "hypothetical" not in probe.question.lower()


def test_quantity_rule_reads_equivalent_forms_as_equal(
    context: ProbeValidationContext,
) -> None:
    assert extract_quantities("500ms") == extract_quantities("500 ms")
    assert extract_quantities("500ms") == extract_quantities("0.5 s")


def test_allowed_quantities_include_declared_artifacts_and_scenario(
    revision: WalkthroughRevision,
) -> None:
    allowed = collect_allowed_quantities(
        revision.projection,
        declared=(BASELINE_POPULAR_LINK,),
        scenario=STRESS_SCENARIO,
    )
    assert BASELINE_POPULAR_LINK in allowed
    assert Quantity(5_000.0, "redirects/s") in allowed
    assert Quantity(100.0, "x") in allowed


def test_question_count_rule_rejects_two_questions(
    context: ProbeValidationContext,
) -> None:
    violations = validate_interviewer_text(
        "What does the cache do? What does the store do?", context
    )
    assert [violation.rule_id for violation in violations] == [RULE_QUESTION_COUNT]


def test_verdict_rule_rejects_verdict_vocabulary(
    context: ProbeValidationContext,
) -> None:
    violations = validate_interviewer_text(
        "Why is this cache design partial?", context
    )
    assert RULE_VERDICT_VOCABULARY in {violation.rule_id for violation in violations}


def test_quantity_rule_rejects_unsourced_quantity(
    context: ProbeValidationContext,
) -> None:
    violations = validate_interviewer_text(
        "Suppose it receives 50,000 redirects per second, what breaks?", context
    )
    assert RULE_UNSOURCED_QUANTITY in {
        violation.rule_id for violation in violations
    }


def test_quantity_rule_accepts_sourced_quantity(
    context: ProbeValidationContext,
) -> None:
    assert (
        validate_interviewer_text(
            "Suppose it receives 5,000 redirects per second, what breaks?", context
        )
        == []
    )


def test_overlap_rule_rejects_expected_consideration(
    context: ProbeValidationContext,
) -> None:
    violations = validate_interviewer_text(
        f"{EXPECTED_CONSIDERATIONS[0]} What happens next?", context
    )
    assert RULE_EXPECTED_CONSIDERATION_OVERLAP in {
        violation.rule_id for violation in violations
    }


def test_reference_rule_rejects_unknown_artifact(
    revision: WalkthroughRevision,
) -> None:
    assert validate_artifact_references(
        ["missing_node"], revision.projection
    ), "unknown reference should fail"
    assert validate_artifact_references(
        ["redirect_cache"], revision.projection
    ) == []

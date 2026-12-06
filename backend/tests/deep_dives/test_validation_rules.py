"""Tier-1/tier-2 validation examples for Deep Dive model output (spec §10.10)."""

from __future__ import annotations

from deep_dive_support import (
    PROBE_QUESTION,
    artifacts_payload,
    graph_payload,
)

from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    FollowUpResult,
    GraphDocument,
    NodeRole,
    ProbeGenerationResult,
    SnapshotArtifacts,
)
from groundwork.deep_dives.context import build_session_projection, present_node_roles
from groundwork.deep_dives.validation import (
    LINT_RULES,
    RULE_ARTIFACT_REFERENCE_EXISTS,
    RULE_ASSERTED_ABSENT_ROLE_PRESENT,
    RULE_CONCERN_NOT_ELIGIBLE,
    RULE_EXPECTED_CONSIDERATION_OVERLAP,
    RULE_QUESTION_COUNT,
    RULE_SET_VERSION,
    RULE_STRESS_SCENARIO_NOT_ELIGIBLE,
    RULE_UNSOURCED_QUANTITY,
    RULE_VERDICT_VOCABULARY,
    Quantity,
    validate_follow_up_result,
    validate_probe_result,
)


def test_lint_config_is_versioned_and_complete() -> None:
    assert RULE_SET_VERSION == "1"
    assert set(LINT_RULES) == {
        RULE_QUESTION_COUNT,
        RULE_VERDICT_VOCABULARY,
        RULE_UNSOURCED_QUANTITY,
        RULE_EXPECTED_CONSIDERATION_OVERLAP,
    }
    for rule in LINT_RULES.values():
        assert rule.version
        assert rule.rationale
        assert rule.enabled is True


def _projection():
    artifacts = SnapshotArtifacts.model_validate(artifacts_payload())
    graph = GraphDocument.model_validate(graph_payload()["document"])
    return build_session_projection(artifacts=artifacts, graph=graph)


def _result(**overrides) -> ProbeGenerationResult:
    payload = {
        "concern_id": "hot_link_read_concentration",
        "category": "Traffic concentration & caching",
        "title": "Hot link",
        "question_text": PROBE_QUESTION,
        "references": [
            ArtifactRef(
                artifact_type=ArtifactType.GRAPH_NODE,
                artifact_id="redirect_cache",
            )
        ],
        "stress_scenario_id": "SS_HOT_LINK",
        "asserted_absent_roles": [],
    }
    payload.update(overrides)
    return ProbeGenerationResult.model_validate(payload)


def _validate(result: ProbeGenerationResult):
    projection = _projection()
    return validate_probe_result(
        result,
        projection=projection,
        eligible_concern_ids=["hot_link_read_concentration"],
        stress_scenario_ids=["SS_HOT_LINK"],
        present_roles=present_node_roles(projection),
        allowed_quantities=(
            Quantity(5000.0, "redirects/s"),
            Quantity(50.0, "redirects/s"),
        ),
        expected_considerations=("request coalescing on every cache miss",),
    )


def test_a_valid_probe_passes() -> None:
    assert _validate(_result()) == []


def test_an_ineligible_concern_is_rejected() -> None:
    violations = _validate(_result(concern_id="not_a_concern"))
    assert [violation.rule_id for violation in violations] == [
        RULE_CONCERN_NOT_ELIGIBLE
    ]


def test_an_unsupplied_stress_scenario_is_rejected() -> None:
    violations = _validate(_result(stress_scenario_id="SS_INVENTED"))
    assert [violation.rule_id for violation in violations] == [
        RULE_STRESS_SCENARIO_NOT_ELIGIBLE
    ]


def test_asserting_a_present_role_is_absent_is_rejected() -> None:
    violations = _validate(_result(asserted_absent_roles=[NodeRole.CACHE]))
    assert [violation.rule_id for violation in violations] == [
        RULE_ASSERTED_ABSENT_ROLE_PRESENT
    ]


def test_an_unknown_artifact_reference_is_rejected() -> None:
    violations = _validate(
        _result(
            references=[
                ArtifactRef(
                    artifact_type=ArtifactType.GRAPH_NODE,
                    artifact_id="not_a_real_node",
                )
            ]
        )
    )
    assert [violation.rule_id for violation in violations] == [
        RULE_ARTIFACT_REFERENCE_EXISTS
    ]


def test_verdict_vocabulary_is_rejected() -> None:
    violations = _validate(
        _result(
            question_text=(
                "That is a good answer. Is the cache enough? What happens on "
                "eviction?"
            )
        )
    )
    assert RULE_VERDICT_VOCABULARY in {violation.rule_id for violation in violations}
    assert RULE_QUESTION_COUNT in {violation.rule_id for violation in violations}


def test_an_unsourced_quantity_is_rejected() -> None:
    violations = _validate(
        _result(
            question_text=(
                "Suppose the code grows to 42 ms. How does the cache react?"
            )
        )
    )
    assert [violation.rule_id for violation in violations] == [
        RULE_UNSOURCED_QUANTITY
    ]


def test_expected_consideration_overlap_is_rejected() -> None:
    violations = _validate(
        _result(
            question_text=(
                "How does request coalescing on every cache miss protect this key?"
            )
        )
    )
    assert [violation.rule_id for violation in violations] == [
        RULE_EXPECTED_CONSIDERATION_OVERLAP
    ]


def test_follow_up_validation_allows_a_close_without_text() -> None:
    projection = _projection()
    result = FollowUpResult(question_text=None, close_probe=True)
    assert (
        validate_follow_up_result(
            result,
            projection=projection,
            present_roles=present_node_roles(projection),
            allowed_quantities=(),
            expected_considerations=(),
        )
        == []
    )


def test_follow_up_validation_rejects_verdict_vocabulary() -> None:
    projection = _projection()
    result = FollowUpResult(
        question_text="That is a good answer, but what happens on eviction?",
        close_probe=False,
    )
    violations = validate_follow_up_result(
        result,
        projection=projection,
        present_roles=present_node_roles(projection),
        allowed_quantities=(),
        expected_considerations=(),
    )
    assert RULE_VERDICT_VOCABULARY in {violation.rule_id for violation in violations}


def test_follow_up_validation_rejects_two_questions() -> None:
    projection = _projection()
    result = FollowUpResult(
        question_text="What happens on eviction? What about the store?",
        close_probe=False,
    )
    violations = validate_follow_up_result(
        result,
        projection=projection,
        present_roles=present_node_roles(projection),
        allowed_quantities=(),
        expected_considerations=(),
    )
    assert RULE_QUESTION_COUNT in {violation.rule_id for violation in violations}

"""Tier-1/tier-2 validation examples for Deep Dive model output (spec §10.10)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from deep_dive_support import (
    PROBE_QUESTION,
    artifacts_payload,
    graph_payload,
)

from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    ClarificationExchange,
    DeepDiveTurn,
    FollowUpResult,
    GraphDocument,
    NodeRole,
    ProbeGenerationResult,
    SnapshotArtifacts,
    TurnOperation,
    TurnRole,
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
    artifact_exists,
    collect_allowed_quantities,
    extract_quantities,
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


def _projection_with_data_flow():
    payload = artifacts_payload()
    payload["data_flow"] = {
        "steps": [
            {
                "id": "DF1",
                "description": "Create validates the URL and stores the link.",
            },
            {
                "id": "DF2",
                "description": (
                    "Redirect reads the edge cache, then the Redis cache, then "
                    "the link store within 20 ms."
                ),
            },
            {
                "id": "DF3",
                "description": "The aggregator consumes click events.",
            },
        ]
    }
    artifacts = SnapshotArtifacts.model_validate(payload)
    graph = GraphDocument.model_validate(graph_payload()["document"])
    return build_session_projection(artifacts=artifacts, graph=graph)


def _projection_with_transcript():
    artifacts = SnapshotArtifacts.model_validate(artifacts_payload())
    graph = GraphDocument.model_validate(graph_payload()["document"])
    clarification = ClarificationExchange(
        id="clar_1",
        question="How many links per day are expected?",
        answer="Not specified in the public prompt.",
    )
    turn = DeepDiveTurn(
        turn_id="turn_1",
        probe_id="probe_1",
        session_id="session_1",
        sequence=1,
        role=TurnRole.CANDIDATE,
        content="I would cache the hot redirect path.",
        created_at=datetime.now(UTC),
        operation=TurnOperation.CANDIDATE_RESPONSE,
    )
    return build_session_projection(
        artifacts=artifacts,
        graph=graph,
        clarifications=[clarification],
        turns=[turn],
    )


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


def _validate_with(result: ProbeGenerationResult, projection):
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


def _validate(result: ProbeGenerationResult):
    return _validate_with(result, _projection())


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


def test_a_data_flow_step_reference_is_valid() -> None:
    projection = _projection_with_data_flow()
    result = _result(
        references=[
            ArtifactRef(
                artifact_type=ArtifactType.DATA_FLOW_STEP, artifact_id="DF2"
            )
        ]
    )
    assert _validate_with(result, projection) == []


def test_an_unknown_data_flow_step_reference_is_rejected() -> None:
    projection = _projection_with_data_flow()
    result = _result(
        references=[
            ArtifactRef(
                artifact_type=ArtifactType.DATA_FLOW_STEP, artifact_id="DF99"
            )
        ]
    )
    assert [
        violation.rule_id for violation in _validate_with(result, projection)
    ] == [RULE_ARTIFACT_REFERENCE_EXISTS]


def test_a_follow_up_data_flow_step_reference_is_valid() -> None:
    projection = _projection_with_data_flow()
    result = FollowUpResult(
        question_text="What happens when the cache in that path misses?",
        close_probe=False,
        references=[
            ArtifactRef(
                artifact_type=ArtifactType.DATA_FLOW_STEP, artifact_id="DF2"
            )
        ],
    )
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


@pytest.mark.parametrize(
    ("artifact_type", "artifact_id", "projection_factory"),
    [
        (ArtifactType.REQUIREMENT, "fr_redirect", _projection),
        (ArtifactType.NFR, "nfr_latency", _projection),
        (ArtifactType.ENTITY, "link", _projection),
        (ArtifactType.API_OPERATION, "api_get_code", _projection),
        (ArtifactType.GRAPH_NODE, "redirect_cache", _projection),
        (ArtifactType.GRAPH_EDGE, "client_to_service", _projection),
        (ArtifactType.DATA_FLOW_STEP, "DF2", _projection_with_data_flow),
    ],
)
def test_each_projection_artifact_kind_resolves(
    artifact_type: ArtifactType, artifact_id: str, projection_factory
) -> None:
    projection = projection_factory()
    assert artifact_exists(artifact_id, projection)
    result = _result(
        references=[
            ArtifactRef(artifact_type=artifact_type, artifact_id=artifact_id)
        ]
    )
    assert _validate_with(result, projection) == []


@pytest.mark.parametrize(
    "artifact_id",
    ["clar_1", "turn_1", "probe_1"],
)
def test_transcript_artifact_kinds_resolve(artifact_id: str) -> None:
    assert artifact_exists(artifact_id, _projection_with_transcript())


def test_data_flow_step_text_sources_quantities() -> None:
    projection = _projection_with_data_flow()
    allowed = collect_allowed_quantities(projection)
    assert Quantity(0.02, "s") in allowed


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2000 acquire requests per second", Quantity(2000.0, "acquire_requests/s")),
        ("10000 lease renewals per second", Quantity(10000.0, "renewals/s")),
        ("20000 messages/s", Quantity(20000.0, "messages/s")),
        ("50000 presence updates/s", Quantity(50000.0, "presence updates/s")),
        ("5000 history reads/s", Quantity(5000.0, "history reads/s")),
        ("90 days", Quantity(90.0, "days")),
        ("10 years", Quantity(10.0, "years")),
    ],
)
def test_profile_quantity_units_are_recognized(text: str, expected: Quantity) -> None:
    assert extract_quantities(text) == [expected]


@pytest.mark.parametrize(
    "text",
    [
        "What if 2 clients acquire the same lock?",
        "Suppose 1 client pauses for a long time.",
        "The channel has 3 members.",
        "Only 5 messages are pending.",
    ],
)
def test_plain_counts_are_not_treated_as_quantities(text: str) -> None:
    # Plain count nouns are not units: hypothetical small counts in an
    # interviewer question must not be rejected as unsourced quantities.
    assert extract_quantities(text) == []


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

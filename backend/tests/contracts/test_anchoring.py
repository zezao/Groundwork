"""Evidence references resolve against the projection and stay candidate-only."""

from __future__ import annotations

from support import build_projection, build_turns

from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    ClarificationExchange,
    Evidence,
    check_evidence,
    resolve_field,
)


def _evidence(artifact_type, artifact_id, excerpt=None, field=None):
    return Evidence(
        reference=ArtifactRef(
            artifact_type=artifact_type, artifact_id=artifact_id, field=field
        ),
        excerpt=excerpt,
    )


def test_graph_node_field_resolves(material):
    projection = build_projection(material, build_turns())
    check = check_evidence(
        projection,
        _evidence(ArtifactType.GRAPH_NODE, "redirect_cache", "Redis", field="technology"),
    )
    assert check.ok
    assert check.display_text == "Redis"


def test_entity_field_renders_from_the_projection(material):
    projection = build_projection(material)
    resolved = resolve_field(
        projection,
        ArtifactRef(
            artifact_type=ArtifactType.ENTITY, artifact_id="link", field="fields[0]"
        ),
    )
    assert resolved.text == "code (string, 7 chars, primary key, unique)"


def test_candidate_turn_is_citable(material):
    projection = build_projection(material, build_turns())
    check = check_evidence(
        projection,
        _evidence(
            ArtifactType.DEEP_DIVE_TURN,
            "turn_probe_1_answer",
            "Postgres can serve 5k reads/s",
        ),
    )
    assert check.ok


def test_interviewer_turn_is_not_citable(material):
    projection = build_projection(material, build_turns())
    check = check_evidence(
        projection,
        _evidence(ArtifactType.DEEP_DIVE_TURN, "turn_probe_1_question", "cache key"),
    )
    assert not check.ok
    assert check.reason == "deep_dive_turn_is_interviewer_authored"


def test_clarification_answer_is_not_citable(material):
    projection = build_projection(material).model_copy(
        update={
            "clarifications": [
                ClarificationExchange(
                    id="clarification_1",
                    question="Do links expire?",
                    answer="The problem does not specify.",
                )
            ]
        }
    )
    check = check_evidence(
        projection,
        _evidence(ArtifactType.CLARIFICATION, "clarification_1", "not specify"),
    )
    assert not check.ok
    assert check.reason == "clarification_answer_is_interviewer_authored"

    question = resolve_field(
        projection,
        ArtifactRef(
            artifact_type=ArtifactType.CLARIFICATION,
            artifact_id="clarification_1",
            field="question",
        ),
    )
    assert question.citable


def test_missing_reference_fails():
    from example_material import load_example

    projection = build_projection(load_example())
    check = check_evidence(
        projection,
        _evidence(ArtifactType.GRAPH_NODE, "does_not_exist", "whatever"),
    )
    assert not check.ok
    assert check.reason == "reference_not_found"


def test_short_field_evidence_needs_no_excerpt(material):
    projection = build_projection(material)
    check = check_evidence(
        projection,
        _evidence(ArtifactType.GRAPH_NODE, "redirect_cache", field="label"),
    )
    assert check.ok
    assert check.display_text == "Redirect Cache"

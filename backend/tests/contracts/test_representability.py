"""The frozen contracts can represent the walkthrough without special cases."""

from __future__ import annotations

from support import (
    CANDIDATE_ANSWER_1,
    FOLLOW_UP_1,
    KNOWLEDGE_PROFILE_ID,
    KNOWLEDGE_PROFILE_VERSION,
    PROBE_1_QUESTION,
    PROBE_2_QUESTION,
    PROBLEM_ID,
    PROBLEM_VERSION,
    RUBRIC_ID,
    RUBRIC_VERSION,
    build_projection,
    build_turns,
)

from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    CriterionResult,
    CriterionStatus,
    DeterministicValidationFinding,
    Evidence,
    FollowUpResult,
    JudgeInput,
    JudgeOutput,
    JudgeProblemContext,
    ProbeGenerationResult,
    RevisionSnapshot,
    Rubric,
    RubricCriterion,
    StaticFinding,
    validate_graph_structure,
)


def test_graph_is_structurally_valid(material):
    assert validate_graph_structure(material.graph_document) == []


def test_every_walkthrough_artifact_is_in_the_projection(material, projection):
    assert {fr.id for fr in projection.functional_requirements} == {
        fr.id for fr in material.functional_requirements
    }
    assert {node.id for node in projection.graph.nodes} == {
        node.id for node in material.graph_document.nodes
    }
    assert {edge.id for edge in projection.graph.edges} == {
        edge.id for edge in material.graph_document.edges
    }
    assert {op.id for op in projection.api_operations} == {
        op.id for op in material.api_operations
    }


def test_revision_snapshot_round_trips(snapshot):
    dumped = snapshot.model_dump(mode="json")
    assert RevisionSnapshot.model_validate(dumped) == snapshot


def test_judge_output_represents_the_mock_scorecard(material):
    projection = build_projection(material, build_turns())
    output = JudgeOutput(
        criteria=[
            CriterionResult(
                criterion_id="scope.requirement_focus",
                status=CriterionStatus.PARTIAL,
                rationale="The click requirement is recorded but click is not defined.",
                evidence=[
                    Evidence(
                        reference=ArtifactRef(
                            artifact_type=ArtifactType.REQUIREMENT, artifact_id="FR3"
                        )
                    )
                ],
                strengths=[],
                gaps=["Click is never defined."],
                improvements=["Define what counts as a click."],
            ),
            CriterionResult(
                criterion_id="data.entities",
                status=CriterionStatus.PASS,
                rationale="The link entity records a primary key and uniqueness.",
                evidence=[
                    Evidence(
                        reference=ArtifactRef(
                            artifact_type=ArtifactType.ENTITY,
                            artifact_id="link",
                            field="fields[0]",
                        ),
                        excerpt="code (string, 7 chars, primary key, unique)",
                    )
                ],
            ),
            CriterionResult(
                criterion_id="arch.bottleneck_scaling",
                status=CriterionStatus.PARTIAL,
                rationale="The cache is explicit but there is no hot-key protection.",
                evidence=[
                    Evidence(
                        reference=ArtifactRef(
                            artifact_type=ArtifactType.GRAPH_NODE,
                            artifact_id="redirect_cache",
                            field="technology",
                        ),
                        excerpt="Redis",
                    )
                ],
            ),
            CriterionResult(
                criterion_id="arch.deep_dive_reasoning",
                status=CriterionStatus.PARTIAL,
                rationale="The fallback is described without coalescing.",
                evidence=[
                    Evidence(
                        reference=ArtifactRef(
                            artifact_type=ArtifactType.DEEP_DIVE_TURN,
                            artifact_id="turn_probe_1_answer",
                        ),
                        excerpt=(
                            "Postgres can serve 5k reads/s with a primary key index, "
                            "so it should hold"
                        ),
                    )
                ],
            ),
        ]
    )
    assert len(output.criteria) == 4
    assert projection.deep_dive_turns[1].role.value == "candidate"


def test_judge_input_represents_the_walkthrough(material, projection):
    output = JudgeInput(
        problem=JudgeProblemContext(
            problem_id=PROBLEM_ID,
            problem_version=PROBLEM_VERSION,
            public_prompt=(
                "Design a service that turns long URLs into short links and redirects "
                "visitors from the short link to the original URL."
            ),
            difficulty="easy",
        ),
        design_context=projection,
        rubric=Rubric(
            rubric_id=RUBRIC_ID,
            version=RUBRIC_VERSION,
            criteria=[
                RubricCriterion(
                    criterion_id="scope.requirement_focus",
                    dimension="scoping",
                    title="Requirement focus",
                    guidance="Assess whether the requirements are focused and testable.",
                )
            ],
        ),
        static_findings=[
            StaticFinding(
                finding_id="finding_unlinked_fr2",
                kind="requirements.unlinked_api",
                artifact_refs=[
                    ArtifactRef(
                        artifact_type=ArtifactType.REQUIREMENT, artifact_id="FR2"
                    )
                ],
                fact_text="FR2 is not listed as supported by any API operation.",
            )
        ],
        check_kind_set_version="1",
        graph_validation=[
            DeterministicValidationFinding(
                code="graph.no_connected_component",
                message="example-only validation note",
            )
        ],
    )
    assert output.design_context.schema_version == 1
    assert output.rubric.version == RUBRIC_VERSION
    assert output.static_findings[0].kind == "requirements.unlinked_api"


def test_probe_and_turn_contracts_represent_the_walkthrough(material):
    projection = build_projection(material, build_turns())
    probe = ProbeGenerationResult(
        concern_id="hot_link_read_concentration",
        title="Hot key eviction",
        question_text=PROBE_1_QUESTION,
        references=[
            ArtifactRef(artifact_type=ArtifactType.GRAPH_NODE, artifact_id="redirect_cache"),
            ArtifactRef(artifact_type=ArtifactType.GRAPH_NODE, artifact_id="link_store"),
        ],
        stress_scenario_id=None,
    )
    assert probe.question_text == PROBE_1_QUESTION

    follow_up = FollowUpResult(question_text=FOLLOW_UP_1, close_probe=False)
    assert follow_up.close_probe is False

    stress_probe = ProbeGenerationResult(
        concern_id="hot_link_read_concentration",
        title="Viral link",
        question_text=PROBE_2_QUESTION,
        references=[
            ArtifactRef(artifact_type=ArtifactType.GRAPH_NODE, artifact_id="redirect_cache")
        ],
        stress_scenario_id="viral_link_5000_rps",
    )
    assert stress_probe.stress_scenario_id == "viral_link_5000_rps"

    candidate_texts = {turn.content for turn in projection.deep_dive_turns}
    assert CANDIDATE_ANSWER_1 in candidate_texts


def test_probe_context_snapshot_records_the_projection(snapshot):
    probe = snapshot.deep_dive_probes[0]
    assert probe.context_snapshot.design_context_schema_version == 1
    assert probe.context_snapshot.design_context.graph.nodes
    assert len(probe.context_snapshot.fingerprint) == 64


def test_walkthrough_static_findings_validate():
    unlinked = StaticFinding(
        finding_id="finding_unlinked_fr2",
        kind="requirements.unlinked_api",
        artifact_refs=[ArtifactRef(artifact_type=ArtifactType.REQUIREMENT, artifact_id="FR2")],
        fact_text="FR2 is not listed as supported by any API operation.",
    )
    unanswered = StaticFinding(
        finding_id="finding_unanswered_probe_2",
        kind="deep_dives.unanswered_probe",
        artifact_refs=[
            ArtifactRef(artifact_type=ArtifactType.DEEP_DIVE_PROBE, artifact_id="probe_2")
        ],
        fact_text="Probe 2 has no candidate response in this revision.",
    )
    assert "status" not in StaticFinding.model_fields
    assert unlinked.kind == "requirements.unlinked_api"
    assert unanswered.artifact_refs[0].artifact_id == "probe_2"
    assert KNOWLEDGE_PROFILE_ID == "url_shortener_knowledge"
    assert KNOWLEDGE_PROFILE_VERSION == "1"

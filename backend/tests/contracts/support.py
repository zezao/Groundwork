"""Shared fixtures and builders for the contract tests."""

from __future__ import annotations

from datetime import UTC, datetime

from example_material import ExampleMaterial, load_example

from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    DeepDiveProbe,
    DeepDiveTurn,
    DesignContextProjection,
    InterviewerProfileRef,
    KnowledgeProfileRef,
    ProbeContextSnapshot,
    ProbeStatus,
    ProbeVersionMetadata,
    ProblemRef,
    RevisionSnapshot,
    RevisionVersionRefs,
    RubricRef,
    SnapshotArtifacts,
    TurnOperation,
    TurnRole,
    build_design_context_projection,
    design_context_fingerprint,
)

FIXED_TIME = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
PROBLEM_ID = "url_shortener"
PROBLEM_VERSION = "1"
KNOWLEDGE_PROFILE_ID = "url_shortener_knowledge"
KNOWLEDGE_PROFILE_VERSION = "1"
RUBRIC_ID = "url_shortener_rubric"
RUBRIC_VERSION = "1"
INTERVIEWER_PROFILE_ID = "standard"
INTERVIEWER_PROFILE_VERSION = "1"

PROBE_1_QUESTION = (
    "Your redirect path reads Redirect Cache before Link Store. A single short link "
    "goes viral and every request targets that same cache key. Walk me through what "
    "happens to that key at peak load and how the design degrades if it starts timing out."
)
CANDIDATE_ANSWER_1 = (
    "The cache absorbs it - it's the same key, so it's one hot entry. If it gets "
    "evicted, the requests fall through to Link Store. Postgres can serve 5k reads/s "
    "with a primary key index, so it should hold, and we'd re-warm the cache on the "
    "first miss."
)
FOLLOW_UP_1 = (
    "You said the cache absorbs the load. If that single key is evicted under memory "
    "pressure, the request falls through to Link Store - walk me through whether Link "
    "Store can serve that read rate."
)
PROBE_2_QUESTION = (
    "Suppose the same link receives 5,000 redirects per second, 100x the declared "
    "baseline for a popular link. What in your design breaks first?"
)


def build_projection(
    material: ExampleMaterial, turns: list[DeepDiveTurn] | None = None
) -> DesignContextProjection:
    return build_design_context_projection(
        graph=material.graph_document,
        functional_requirements=material.functional_requirements,
        non_functional_requirements=material.non_functional_requirements,
        assumptions=material.assumptions,
        estimates=material.estimates,
        entities=material.entities,
        api_operations=material.api_operations,
        deep_dive_turns=turns or (),
    )


def version_refs() -> RevisionVersionRefs:
    return RevisionVersionRefs(
        problem=ProblemRef(id=PROBLEM_ID, version=PROBLEM_VERSION),
        knowledge_profile=KnowledgeProfileRef(
            id=KNOWLEDGE_PROFILE_ID, version=KNOWLEDGE_PROFILE_VERSION
        ),
        rubric=RubricRef(id=RUBRIC_ID, version=RUBRIC_VERSION),
        interviewer_profile=InterviewerProfileRef(
            id=INTERVIEWER_PROFILE_ID, version=INTERVIEWER_PROFILE_VERSION
        ),
        graph_schema_version=material_graph_version(),
    )


def material_graph_version() -> int:
    return load_example().graph_document.schema_version


def probe_versions() -> ProbeVersionMetadata:
    return ProbeVersionMetadata(
        problem_id=PROBLEM_ID,
        problem_version=PROBLEM_VERSION,
        knowledge_profile_id=KNOWLEDGE_PROFILE_ID,
        knowledge_profile_version=KNOWLEDGE_PROFILE_VERSION,
        interviewer_profile_id=INTERVIEWER_PROFILE_ID,
        interviewer_profile_version=INTERVIEWER_PROFILE_VERSION,
        prompt_template_version="1",
        provider="deepseek",
        model="deepseek-chat",
        gateway_capability_tier="A",
        graph_schema_version=1,
        graph_context_projection_schema_version=1,
        design_context_projection_schema_version=1,
        excerpt_normalization_version=1,
    )


def build_turns() -> list[DeepDiveTurn]:
    return [
        DeepDiveTurn(
            turn_id="turn_probe_1_question",
            probe_id="probe_1",
            session_id="session_1",
            sequence=1,
            role=TurnRole.INTERVIEWER,
            content=PROBE_1_QUESTION,
            created_at=FIXED_TIME,
            operation=TurnOperation.PRIMARY_PROBE,
        ),
        DeepDiveTurn(
            turn_id="turn_probe_1_answer",
            probe_id="probe_1",
            session_id="session_1",
            sequence=2,
            role=TurnRole.CANDIDATE,
            content=CANDIDATE_ANSWER_1,
            created_at=FIXED_TIME,
            operation=TurnOperation.CANDIDATE_RESPONSE,
        ),
        DeepDiveTurn(
            turn_id="turn_probe_1_followup",
            probe_id="probe_1",
            session_id="session_1",
            sequence=3,
            role=TurnRole.INTERVIEWER,
            content=FOLLOW_UP_1,
            created_at=FIXED_TIME,
            operation=TurnOperation.FOLLOW_UP,
        ),
    ]


def build_probe(projection: DesignContextProjection) -> DeepDiveProbe:
    return DeepDiveProbe(
        probe_id="probe_1",
        session_id="session_1",
        order=1,
        concern_id="hot_link_read_concentration",
        topic="Hot/viral short URLs",
        category="read_concentration",
        title="Hot key eviction",
        question_text=PROBE_1_QUESTION,
        rationale="The candidate placed a cache before the database without a hot-key plan.",
        references=[
            ArtifactRef(artifact_type=ArtifactType.GRAPH_NODE, artifact_id="redirect_cache"),
            ArtifactRef(artifact_type=ArtifactType.GRAPH_NODE, artifact_id="link_store"),
        ],
        context_snapshot=ProbeContextSnapshot(
            design_context_schema_version=projection.schema_version,
            design_context=projection,
            fingerprint=design_context_fingerprint(projection),
        ),
        versions=probe_versions(),
        status=ProbeStatus.ACTIVE,
        follow_up_count=1,
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    )


def build_snapshot(
    material: ExampleMaterial, projection: DesignContextProjection
) -> RevisionSnapshot:
    return RevisionSnapshot(
        versions=version_refs(),
        artifacts=SnapshotArtifacts(
            functional_requirements=material.functional_requirements,
            non_functional_requirements=material.non_functional_requirements,
            assumptions=material.assumptions,
            estimates=material.estimates,
            entities=material.entities,
            api_operations=material.api_operations,
        ),
        graph_document=material.graph_document,
        graph_layout=material.graph_layout,
        deep_dive_probes=[build_probe(projection)],
        deep_dive_turns=build_turns(),
    )

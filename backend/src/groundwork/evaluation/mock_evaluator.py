"""Deterministic mocked evaluator for Milestone 1 (spec §16).

The scorecard is produced by ordinary code over the real immutable revision so
the submission, revision, evidence-anchoring, static-finding, and stale paths can
be built and tested before the real judge lands in Milestone 2. Every record is
labelled ``Mocked evaluator (not a real model)`` and the evaluator is never
``verified``.

The mock still emits the frozen ``JudgeOutput`` criteria shape, cites real
candidate artifacts, and routes every evidence item through the same anchoring
check the real judge will use. It is deterministic: the same revision produces
the same criteria and evidence.
"""

from __future__ import annotations

from groundwork.catalog.profile import ProblemProfile
from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    CriterionResult,
    CriterionStatus,
    Evidence,
    GraphContextEdge,
    GraphContextNode,
    JudgeOutput,
    RevisionSnapshot,
    StaticFinding,
    TurnRole,
    build_design_context_projection,
    check_evidence,
)
from groundwork.contracts.graph import NodeRole
from groundwork.contracts.normalization import normalize_excerpt
from groundwork.contracts.projection import DesignContextProjection
from groundwork.evaluation.static_findings import has_numeric_target

MOCK_EVALUATOR_LABEL = "Mocked evaluator (not a real model)"
MOCK_PROVIDER = "mock"
MOCK_MODEL = "mock-evaluator"
MOCK_CAPABILITY_TIER = "mock"
MOCK_EVALUATOR_KIND = "mock"
MOCK_JUDGE_PROMPT_VERSION = "mock-judge-1"
EVALUATION_SCHEMA_VERSION = 1

DIMENSIONS = (
    "Scoping & NFRs",
    "Data Model & APIs",
    "Architecture, Deep Dives & Trade-offs",
)

_SHORT_FIELD_LIMIT = 200


def evaluate_mock(
    *,
    snapshot: RevisionSnapshot,
    projection: DesignContextProjection,
    profile: ProblemProfile,
    static_findings: list[StaticFinding],
) -> JudgeOutput:
    """Produce one deterministic criterion result per rubric criterion."""

    pool = _evidence_pool(projection)
    dimensions = {
        criterion.id: criterion.dimension for criterion in profile.rubric_criteria
    }
    criteria = [
        _criterion(
            criterion_id=criterion.id,
            dimension=dimensions.get(criterion.id, DIMENSIONS[0]),
            facts=_facts(projection),
            pool=pool,
            projection=projection,
        )
        for criterion in profile.rubric_criteria
    ]
    # Findings are facts merged by the backend, never criteria; the mock only
    # consults their count so its rationale can point at the separate section.
    _ = static_findings
    return JudgeOutput(criteria=criteria)


def _facts(projection: DesignContextProjection) -> dict[str, int]:
    nfrs = projection.non_functional_requirements
    operations = projection.api_operations
    requirements = projection.functional_requirements
    supported: set[str] = set()
    for operation in operations:
        supported.update(operation.supports_requirement_ids or ())
    unlinked_p0 = [
        requirement.id
        for requirement in requirements
        if requirement.priority.value == "P0" and requirement.id not in supported
    ]
    candidate_turns = [
        turn for turn in projection.deep_dive_turns if turn.role is TurnRole.CANDIDATE
    ]
    return {
        "requirements": len(requirements),
        "nfrs": len(nfrs),
        "nfrs_without_numeric_target": sum(
            1 for nfr in nfrs if not has_numeric_target(nfr)
        ),
        "assumptions": len(projection.assumptions),
        "estimates": len(projection.estimates),
        "entities": len(projection.entities),
        "operations": len(operations),
        "unlinked_p0": len(unlinked_p0),
        "nodes": len(projection.graph.nodes),
        "edges": len(projection.graph.edges),
        "candidate_turns": len(candidate_turns),
        "clarifications": len(projection.clarifications),
    }


def _criterion(
    *,
    criterion_id: str,
    dimension: str,
    facts: dict[str, int],
    pool: dict[str, list[tuple[ArtifactRef, str]]],
    projection: DesignContextProjection,
) -> CriterionResult:
    status, observation, preferred = _assess(criterion_id, dimension, facts)
    evidence = _pick_evidence(projection, pool, preferred)
    return CriterionResult(
        criterion_id=criterion_id,
        status=status,
        rationale=f"{MOCK_EVALUATOR_LABEL}: {observation}",
        evidence=evidence,
        strengths=[observation] if status is CriterionStatus.PASS else [],
        gaps=[observation] if status is not CriterionStatus.PASS else [],
        improvements=(
            []
            if status is CriterionStatus.PASS
            else ["Review this area against the stated requirements and NFRs."]
        ),
    )


def _assess(
    criterion_id: str, dimension: str, facts: dict[str, int]
) -> tuple[CriterionStatus, str, tuple[str, ...]]:
    requirements = facts["requirements"]
    nfrs = facts["nfrs"]
    nfrs_without = facts["nfrs_without_numeric_target"]
    assumptions = facts["assumptions"]
    estimates = facts["estimates"]
    entities = facts["entities"]
    operations = facts["operations"]
    unlinked = facts["unlinked_p0"]
    nodes = facts["nodes"]
    edges = facts["edges"]
    turns = facts["candidate_turns"]
    clarifications = facts["clarifications"]

    if criterion_id == "scope.requirement_focus":
        if requirements == 0:
            return (
                CriterionStatus.FAIL,
                "No functional requirements are recorded.",
                ("requirement",),
            )
        if requirements < 2:
            return (
                CriterionStatus.PARTIAL,
                "Only one functional requirement is recorded.",
                ("requirement",),
            )
        return (
            CriterionStatus.PASS,
            f"{requirements} functional requirements are recorded.",
            ("requirement",),
        )
    if criterion_id == "scope.nfr_measurability":
        if nfrs == 0:
            return CriterionStatus.FAIL, "No non-functional requirements are recorded.", ("nfr",)
        if nfrs_without:
            return (
                CriterionStatus.PARTIAL,
                f"{nfrs_without} of {nfrs} NFRs have no numeric target.",
                ("nfr",),
            )
        return (
            CriterionStatus.PASS,
            f"All {nfrs} NFRs record a numeric target.",
            ("nfr",),
        )
    if criterion_id == "scope.assumptions_clarifications":
        if assumptions or clarifications:
            return (
                CriterionStatus.PASS,
                f"{assumptions} assumptions and {clarifications} clarifications are recorded.",
                ("clarification", "assumption"),
            )
        return (
            CriterionStatus.PARTIAL,
            "No assumptions or clarification exchanges are recorded.",
            ("assumption", "clarification"),
        )
    if criterion_id == "scope.capacity":
        if estimates == 0:
            return CriterionStatus.FAIL, "No estimates are recorded.", ("estimate",)
        return (
            CriterionStatus.PASS,
            f"{estimates} estimates are recorded.",
            ("estimate",),
        )
    if criterion_id == "data.entities":
        if entities == 0:
            return CriterionStatus.FAIL, "No core entities are recorded.", ("entity",)
        return CriterionStatus.PASS, f"{entities} entities are recorded.", ("entity",)
    if criterion_id == "data.api_coverage":
        if operations == 0:
            return CriterionStatus.FAIL, "No API operations are recorded.", ("api_operation",)
        if unlinked:
            return (
                CriterionStatus.PARTIAL,
                f"{unlinked} P0 requirements are not linked to an API operation.",
                ("api_operation", "requirement"),
            )
        return (
            CriterionStatus.PASS,
            f"{operations} API operations are recorded and P0 requirements are linked.",
            ("api_operation",),
        )
    if criterion_id == "data.contract_semantics":
        if operations == 0:
            return CriterionStatus.FAIL, "No API operations are recorded.", ("api_operation",)
        return (
            CriterionStatus.PASS,
            f"{operations} API operations are recorded for contract review.",
            ("api_operation",),
        )
    if criterion_id == "arch.requirement_support":
        if nodes == 0:
            return CriterionStatus.FAIL, "The architecture graph has no nodes.", ("graph_node",)
        if nodes < 2 or edges == 0:
            return (
                CriterionStatus.PARTIAL,
                "The architecture graph does not yet connect multiple components.",
                ("graph_node", "graph_edge"),
            )
        return (
            CriterionStatus.PASS,
            f"The architecture graph has {nodes} nodes and {edges} edges.",
            ("graph_node", "graph_edge"),
        )
    if criterion_id == "arch.bottleneck_scaling":
        if edges == 0:
            return CriterionStatus.FAIL, "The architecture graph has no edges.", ("graph_edge",)
        if nfrs == 0:
            return (
                CriterionStatus.PARTIAL,
                "No NFR is recorded to reason about scaling.",
                ("graph_edge", "nfr"),
            )
        return (
            CriterionStatus.PASS,
            "The graph and recorded NFRs support a scaling discussion.",
            ("graph_edge", "nfr"),
        )
    if criterion_id == "arch.deep_dive_reasoning":
        if turns == 0:
            return (
                CriterionStatus.PARTIAL,
                "No candidate-authored Deep Dive responses are recorded in this revision.",
                ("deep_dive_turn", "graph_node"),
            )
        return (
            CriterionStatus.PASS,
            f"{turns} candidate-authored Deep Dive responses are recorded.",
            ("deep_dive_turn",),
        )
    if criterion_id == "arch.consistency":
        if nodes == 0:
            return CriterionStatus.FAIL, "The architecture graph has no nodes.", ("graph_node",)
        if turns == 0:
            return (
                CriterionStatus.PARTIAL,
                "No Deep Dive responses are recorded to compare against the graph.",
                ("graph_node", "deep_dive_turn"),
            )
        return (
            CriterionStatus.PASS,
            "Deep Dive responses and the graph are both available for consistency review.",
            ("graph_node", "deep_dive_turn"),
        )
    # Unknown/future criterion: stay neutral rather than inventing a verdict.
    if dimension == "Data Model & APIs":
        return CriterionStatus.PARTIAL, "Reviewed from the recorded artifacts.", ("api_operation",)
    if dimension == "Architecture, Deep Dives & Trade-offs":
        return CriterionStatus.PARTIAL, "Reviewed from the recorded artifacts.", ("graph_node",)
    return CriterionStatus.PARTIAL, "Reviewed from the recorded artifacts.", ("requirement",)


def _evidence_pool(
    projection: DesignContextProjection,
) -> dict[str, list[tuple[ArtifactRef, str]]]:
    pool: dict[str, list[tuple[ArtifactRef, str]]] = {
        "requirement": [],
        "nfr": [],
        "assumption": [],
        "estimate": [],
        "entity": [],
        "api_operation": [],
        "graph_node": [],
        "graph_edge": [],
        "clarification": [],
        "deep_dive_turn": [],
    }
    for requirement in projection.functional_requirements:
        pool["requirement"].append(
            (_ref(ArtifactType.REQUIREMENT, requirement.id, "text"), requirement.text)
        )
    for nfr in projection.non_functional_requirements:
        pool["nfr"].append((_ref(ArtifactType.NFR, nfr.id, "text"), nfr.text))
    for assumption in projection.assumptions:
        pool["assumption"].append(
            (_ref(ArtifactType.ASSUMPTION, assumption.id, "text"), assumption.text)
        )
    for estimate in projection.estimates:
        pool["estimate"].append(
            (_ref(ArtifactType.ESTIMATE, estimate.id, "text"), estimate.text)
        )
    for entity in projection.entities:
        pool["entity"].append(
            (_ref(ArtifactType.ENTITY, entity.id, "name"), entity.name)
        )
    for operation in projection.api_operations:
        pool["api_operation"].append(
            (
                _ref(ArtifactType.API_OPERATION, operation.id, "path_or_name"),
                operation.path_or_name,
            )
        )
    for node in projection.graph.nodes:
        pool["graph_node"].append(_node_ref(node))
    for edge in projection.graph.edges:
        edge_ref = _edge_ref(edge)
        if edge_ref is not None:
            pool["graph_edge"].append(edge_ref)
    for exchange in projection.clarifications:
        pool["clarification"].append(
            (_ref(ArtifactType.CLARIFICATION, exchange.id, "question"), exchange.question)
        )
    for turn in projection.deep_dive_turns:
        if turn.role is TurnRole.CANDIDATE:
            pool["deep_dive_turn"].append(
                (_ref(ArtifactType.DEEP_DIVE_TURN, turn.turn_id, "content"), turn.content)
            )
    return pool


def _ref(artifact_type: ArtifactType, artifact_id: str, field: str) -> ArtifactRef:
    return ArtifactRef(
        artifact_type=artifact_type, artifact_id=artifact_id, field=field
    )


def _node_ref(node: GraphContextNode) -> tuple[ArtifactRef, str]:
    return (
        ArtifactRef(
            artifact_type=ArtifactType.GRAPH_NODE,
            artifact_id=node.id,
            field="label",
        ),
        node.label,
    )


def _edge_ref(edge: GraphContextEdge) -> tuple[ArtifactRef, str] | None:
    if edge.label:
        return (
            ArtifactRef(
                artifact_type=ArtifactType.GRAPH_EDGE,
                artifact_id=edge.id,
                field="label",
            ),
            edge.label,
        )
    if edge.purpose:
        return (
            ArtifactRef(
                artifact_type=ArtifactType.GRAPH_EDGE,
                artifact_id=edge.id,
                field="purpose",
            ),
            edge.purpose,
        )
    return None


def _pick_evidence(
    projection: DesignContextProjection,
    pool: dict[str, list[tuple[ArtifactRef, str]]],
    preferred: tuple[str, ...],
) -> list[Evidence]:
    chosen: list[Evidence] = []
    seen: set[tuple[str, str]] = set()
    for kind in preferred:
        for reference, text in pool.get(kind, []):
            key = (reference.artifact_type.value, reference.artifact_id)
            if key in seen:
                continue
            evidence = _make_evidence(projection, reference, text)
            if evidence is None:
                continue
            seen.add(key)
            chosen.append(evidence)
            if len(chosen) == 2:
                return chosen
    return chosen


def _make_evidence(
    projection: DesignContextProjection, reference: ArtifactRef, text: str
) -> Evidence | None:
    normalized = normalize_excerpt(text)
    excerpt = None if len(normalized) <= _SHORT_FIELD_LIMIT else text[:120]
    candidate = Evidence(reference=reference, excerpt=excerpt)
    if check_evidence(projection, candidate).ok:
        return candidate
    fallback_text = text[:120].strip()
    if not fallback_text:
        return None
    fallback = Evidence(reference=reference, excerpt=fallback_text)
    if check_evidence(projection, fallback).ok:
        return fallback
    return None


def build_projection(snapshot: RevisionSnapshot) -> DesignContextProjection:
    """Build the revision's projection exactly as the judge would read it."""

    artifacts = snapshot.artifacts
    return build_design_context_projection(
        graph=snapshot.graph_document,
        functional_requirements=artifacts.functional_requirements,
        non_functional_requirements=artifacts.non_functional_requirements,
        assumptions=artifacts.assumptions,
        estimates=artifacts.estimates,
        entities=artifacts.entities,
        api_operations=artifacts.api_operations,
        data_flow=artifacts.data_flow,
        clarifications=snapshot.clarifications,
        deep_dive_turns=snapshot.deep_dive_turns,
    )


def has_entry_node(projection: DesignContextProjection) -> bool:
    """Exposed for tests that reason about the orphan-node precondition."""

    return any(
        node.role in {NodeRole.CLIENT, NodeRole.EXTERNAL_SYSTEM}
        for node in projection.graph.nodes
    )

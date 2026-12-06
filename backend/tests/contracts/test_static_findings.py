"""Static findings: the four V1 kinds, over example.md and synthetic revisions.

Spec §10.7.1 fixes the container and leaves the check-kind set versioned by
configuration. Each kind is unit-tested with positive and negative examples, and
at least one revision triggers none (§15). Findings are facts: a finding carries
no status and its ``fact_text`` never contains verdict vocabulary.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from example_material import ExampleMaterial
from pydantic import ValidationError
from support import FIXED_TIME, probe_versions, version_refs
from walkthrough_material import (
    Walkthrough,
    WalkthroughRevision,
    build_walkthrough_revision,
    load_walkthrough,
)

from groundwork.contracts import (
    ApiInterfaceType,
    ApiOperation,
    ArtifactType,
    DeepDiveProbe,
    DeepDiveTurn,
    FunctionalRequirement,
    GraphDocument,
    GraphEdge,
    GraphNode,
    InteractionPattern,
    NodeRole,
    NonFunctionalRequirement,
    Priority,
    ProbeContextSnapshot,
    ProbeStatus,
    RevisionSnapshot,
    SnapshotArtifacts,
    StaticFinding,
    TurnOperation,
    TurnRole,
    build_design_context_projection,
    design_context_fingerprint,
)
from groundwork.deep_dives.validation import VERDICT_VOCABULARY
from groundwork.evaluation.static_findings import (
    KIND_NFR_WITHOUT_NUMERIC_TARGET,
    KIND_ORPHAN_NODE,
    KIND_UNANSWERED_PROBE,
    KIND_UNLINKED_API,
    _has_numeric_target,
    compute_static_findings,
)


@pytest.fixture(scope="module")
def walkthrough() -> Walkthrough:
    return load_walkthrough()


@pytest.fixture(scope="module")
def revision(
    material: ExampleMaterial, walkthrough: Walkthrough
) -> WalkthroughRevision:
    return build_walkthrough_revision(material, walkthrough)


def _snapshot(
    *,
    graph: GraphDocument,
    requirements: list[FunctionalRequirement] | None = None,
    nfrs: list[NonFunctionalRequirement] | None = None,
    operations: list[ApiOperation] | None = None,
    probes: list[DeepDiveProbe] | None = None,
    turns: list[DeepDiveTurn] | None = None,
) -> RevisionSnapshot:
    return RevisionSnapshot(
        versions=version_refs(),
        artifacts=SnapshotArtifacts(
            functional_requirements=requirements or [],
            non_functional_requirements=nfrs or [],
            api_operations=operations or [],
        ),
        graph_document=graph,
        deep_dive_probes=probes or [],
        deep_dive_turns=turns or [],
    )


def _probe(
    probe_id: str,
    order: int,
    *,
    status: ProbeStatus = ProbeStatus.ACTIVE,
) -> DeepDiveProbe:
    projection = build_design_context_projection(
        graph=GraphDocument(nodes=[], edges=[])
    )
    return DeepDiveProbe(
        probe_id=probe_id,
        session_id="session_1",
        order=order,
        concern_id="concern",
        topic="topic",
        category="category",
        title="title",
        question_text="Why does this hold?",
        context_snapshot=ProbeContextSnapshot(
            design_context_schema_version=projection.schema_version,
            design_context=projection,
            fingerprint=design_context_fingerprint(projection),
        ),
        versions=probe_versions(),
        status=status,
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    )


def _turn(probe_id: str, *, role: TurnRole = TurnRole.CANDIDATE) -> DeepDiveTurn:
    return DeepDiveTurn(
        turn_id=f"turn_{probe_id}",
        probe_id=probe_id,
        session_id="session_1",
        sequence=2,
        role=role,
        content="The cache absorbs the read.",
        created_at=FIXED_TIME,
        operation=TurnOperation.CANDIDATE_RESPONSE,
    )


def _signature(finding: StaticFinding) -> tuple[str, str, tuple[tuple[str, str], ...]]:
    return (
        finding.kind,
        finding.fact_text,
        tuple(
            (reference.artifact_type.value, reference.artifact_id)
            for reference in finding.artifact_refs
        ),
    )


def _expected_signature(
    kind: str, fact_text: str, artifact_refs: tuple[str, ...]
) -> tuple[str, str, tuple[tuple[str, str], ...]]:
    references: list[tuple[str, str]] = []
    for token in artifact_refs:
        probe_order = token.removeprefix("probe ").strip()
        if token.startswith("probe "):
            references.append(
                (ArtifactType.DEEP_DIVE_PROBE.value, f"probe_{probe_order}")
            )
        else:
            references.append((ArtifactType.REQUIREMENT.value, token))
    return (kind, fact_text, tuple(references))


def test_walkthrough_static_findings_match_its_expectations(
    walkthrough: Walkthrough, revision: WalkthroughRevision
) -> None:
    computed = compute_static_findings(revision.snapshot)
    actual = {_signature(finding) for finding in computed}
    expected = {
        _expected_signature(
            expectation.kind, expectation.fact_text, expectation.artifact_refs
        )
        for expectation in walkthrough.static_findings
    }
    assert actual == expected
    assert {finding.kind for finding in computed} == {
        KIND_UNLINKED_API,
        KIND_UNANSWERED_PROBE,
    }


def test_orphan_node_positive_reports_unreachable_node() -> None:
    graph = GraphDocument(
        nodes=[
            GraphNode(id="browser", role=NodeRole.CLIENT, label="Browser"),
            GraphNode(id="worker", role=NodeRole.WORKER, label="Worker"),
        ],
        edges=[],
    )
    findings = compute_static_findings(_snapshot(graph=graph))
    assert [finding.kind for finding in findings] == [KIND_ORPHAN_NODE]
    assert findings[0].artifact_refs[0].artifact_id == "worker"
    assert "not reachable" in findings[0].fact_text


def test_orphan_node_negative_when_all_reachable() -> None:
    graph = GraphDocument(
        nodes=[
            GraphNode(id="browser", role=NodeRole.CLIENT, label="Browser"),
            GraphNode(id="worker", role=NodeRole.WORKER, label="Worker"),
        ],
        edges=[
            GraphEdge(
                id="e1",
                source_node_id="browser",
                target_node_id="worker",
                interaction_pattern=InteractionPattern.SYNCHRONOUS,
            )
        ],
    )
    assert compute_static_findings(_snapshot(graph=graph)) == []


def test_orphan_node_is_skipped_without_an_entry_node() -> None:
    graph = GraphDocument(
        nodes=[GraphNode(id="worker", role=NodeRole.WORKER, label="Worker")],
        edges=[],
    )
    assert compute_static_findings(_snapshot(graph=graph)) == []


def test_orphan_node_follows_edge_direction() -> None:
    graph = GraphDocument(
        nodes=[
            GraphNode(id="browser", role=NodeRole.CLIENT, label="Browser"),
            GraphNode(id="worker", role=NodeRole.WORKER, label="Worker"),
        ],
        edges=[
            GraphEdge(
                id="e1",
                source_node_id="worker",
                target_node_id="browser",
                interaction_pattern=InteractionPattern.SYNCHRONOUS,
            )
        ],
    )
    findings = compute_static_findings(_snapshot(graph=graph))
    assert [finding.artifact_refs[0].artifact_id for finding in findings] == ["worker"]
    assert "not reachable" in findings[0].fact_text


def test_unlinked_api_positive_for_unsupported_p0() -> None:
    requirement = FunctionalRequirement(id="FR2", priority=Priority.P0, text="Redirect.")
    findings = compute_static_findings(
        _snapshot(
            graph=GraphDocument(nodes=[], edges=[]),
            requirements=[requirement],
        )
    )
    assert [finding.kind for finding in findings] == [KIND_UNLINKED_API]
    assert findings[0].artifact_refs[0].artifact_id == "FR2"
    assert findings[0].fact_text == (
        "FR2 is not listed as supported by any API operation."
    )


def test_unlinked_api_negative_when_supported() -> None:
    requirement = FunctionalRequirement(id="FR2", priority=Priority.P0, text="Redirect.")
    operation = ApiOperation(
        id="api_get_code",
        interface_type=ApiInterfaceType.REST,
        method="GET",
        path_or_name="/{code}",
        supports_requirement_ids=["FR2"],
    )
    assert (
        compute_static_findings(
            _snapshot(
                graph=GraphDocument(nodes=[], edges=[]),
                requirements=[requirement],
                operations=[operation],
            )
        )
        == []
    )


def test_unlinked_api_ignores_non_p0_requirements() -> None:
    requirement = FunctionalRequirement(id="FR3", priority=Priority.P1, text="Stats.")
    assert (
        compute_static_findings(
            _snapshot(
                graph=GraphDocument(nodes=[], edges=[]),
                requirements=[requirement],
            )
        )
        == []
    )


def test_nfr_without_numeric_target_positive() -> None:
    nfr = NonFunctionalRequirement(id="NFR1", text="Redirects must be fast.")
    findings = compute_static_findings(
        _snapshot(graph=GraphDocument(nodes=[], edges=[]), nfrs=[nfr])
    )
    assert [finding.kind for finding in findings] == [
        KIND_NFR_WITHOUT_NUMERIC_TARGET
    ]
    assert findings[0].fact_text == (
        "NFR1 has no digit in its text and no structured threshold."
    )


def test_nfr_with_numeric_target_in_text_negative() -> None:
    nfr = NonFunctionalRequirement(
        id="NFR1", text="p99 redirect latency < 100 ms."
    )
    assert (
        compute_static_findings(
            _snapshot(graph=GraphDocument(nodes=[], edges=[]), nfrs=[nfr])
        )
        == []
    )


def test_nfr_with_structured_threshold_negative() -> None:
    nfr = NonFunctionalRequirement(
        id="NFR1", text="Redirects must be fast.", threshold="100", unit="ms"
    )
    assert (
        compute_static_findings(
            _snapshot(graph=GraphDocument(nodes=[], edges=[]), nfrs=[nfr])
        )
        == []
    )


def test_nfr_with_zero_threshold_counts_as_set() -> None:
    nfr = NonFunctionalRequirement(
        id="NFR1", text="Redirects must be fast.", threshold="0"
    )
    assert (
        compute_static_findings(
            _snapshot(graph=GraphDocument(nodes=[], edges=[]), nfrs=[nfr])
        )
        == []
    )


def test_empty_threshold_is_not_set() -> None:
    assert (
        _has_numeric_target(
            SimpleNamespace(threshold="", text="Redirects must be fast.")
        )
        is False
    )


def test_whitespace_threshold_is_not_set() -> None:
    nfr = NonFunctionalRequirement(
        id="NFR1", text="Redirects must be fast.", threshold="   "
    )
    findings = compute_static_findings(
        _snapshot(graph=GraphDocument(nodes=[], edges=[]), nfrs=[nfr])
    )
    assert [finding.kind for finding in findings] == [
        KIND_NFR_WITHOUT_NUMERIC_TARGET
    ]


def test_digits_in_any_form_pass() -> None:
    nfr = NonFunctionalRequirement(
        id="NFR1", text="p99 latency must be low."
    )
    assert (
        compute_static_findings(
            _snapshot(graph=GraphDocument(nodes=[], edges=[]), nfrs=[nfr])
        )
        == []
    )


def test_number_written_as_word_does_not_pass() -> None:
    nfr = NonFunctionalRequirement(
        id="NFR1", text="The page must load in five seconds."
    )
    findings = compute_static_findings(
        _snapshot(graph=GraphDocument(nodes=[], edges=[]), nfrs=[nfr])
    )
    assert [finding.kind for finding in findings] == [
        KIND_NFR_WITHOUT_NUMERIC_TARGET
    ]


def test_empty_text_without_threshold_has_no_numeric_target() -> None:
    assert (
        _has_numeric_target(SimpleNamespace(threshold=None, text="")) is False
    )


def test_unanswered_probe_positive() -> None:
    findings = compute_static_findings(
        _snapshot(
            graph=GraphDocument(nodes=[], edges=[]),
            probes=[_probe("probe_2", 2)],
        )
    )
    assert [finding.kind for finding in findings] == [KIND_UNANSWERED_PROBE]
    assert findings[0].fact_text == (
        "Probe 2 has no candidate response in this revision."
    )
    assert findings[0].artifact_refs[0].artifact_id == "probe_2"


def test_unanswered_probe_negative_when_answered() -> None:
    assert (
        compute_static_findings(
            _snapshot(
                graph=GraphDocument(nodes=[], edges=[]),
                probes=[_probe("probe_2", 2)],
                turns=[_turn("probe_2")],
            )
        )
        == []
    )


def test_interviewer_turn_does_not_answer_a_probe() -> None:
    findings = compute_static_findings(
        _snapshot(
            graph=GraphDocument(nodes=[], edges=[]),
            probes=[_probe("probe_2", 2)],
            turns=[_turn("probe_2", role=TurnRole.INTERVIEWER)],
        )
    )
    assert [finding.kind for finding in findings] == [KIND_UNANSWERED_PROBE]


def test_completed_probe_is_not_flagged() -> None:
    findings = compute_static_findings(
        _snapshot(
            graph=GraphDocument(nodes=[], edges=[]),
            probes=[_probe("probe_2", 2, status=ProbeStatus.COMPLETED)],
        )
    )
    assert findings == []


def test_a_clean_revision_triggers_none() -> None:
    graph = GraphDocument(
        nodes=[
            GraphNode(id="browser", role=NodeRole.CLIENT, label="Browser"),
            GraphNode(id="api", role=NodeRole.SERVICE, label="API"),
        ],
        edges=[
            GraphEdge(
                id="e1",
                source_node_id="browser",
                target_node_id="api",
                interaction_pattern=InteractionPattern.SYNCHRONOUS,
            )
        ],
    )
    snapshot = _snapshot(
        graph=graph,
        requirements=[FunctionalRequirement(id="FR1", priority=Priority.P0, text="Create.")],
        nfrs=[NonFunctionalRequirement(id="NFR1", text="p99 < 100 ms.")],
        operations=[
            ApiOperation(
                id="api_post_links",
                interface_type=ApiInterfaceType.REST,
                method="POST",
                path_or_name="/links",
                supports_requirement_ids=["FR1"],
            )
        ],
        probes=[_probe("probe_1", 1)],
        turns=[_turn("probe_1")],
    )
    assert compute_static_findings(snapshot) == []


def test_findings_are_deterministic(revision: WalkthroughRevision) -> None:
    first = [_signature(finding) for finding in compute_static_findings(revision.snapshot)]
    second = [
        _signature(finding) for finding in compute_static_findings(revision.snapshot)
    ]
    assert first == second


def test_static_finding_validator_rejects_the_lint_vocabulary() -> None:
    for word in VERDICT_VOCABULARY:
        with pytest.raises(ValidationError):
            StaticFinding(
                finding_id="finding_1",
                kind="graph.orphan_node",
                fact_text=f"node `worker` is {word}",
            )

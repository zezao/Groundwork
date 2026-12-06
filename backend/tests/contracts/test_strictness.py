"""Unknown fields are rejected and overloaded fields never appear."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    DeepDiveProbe,
    DesignContextProjection,
    EdgeProtocol,
    GraphContextNode,
    GraphEdge,
    GraphNode,
    InteractionPattern,
    JudgeOutput,
    NodeRole,
    ProtocolKind,
    StaticFinding,
    TurnOperation,
    TurnRole,
)


def _rejects_extra(instance):
    data = instance.model_dump(mode="json")
    data["unexpected_future_field"] = True
    with pytest.raises(ValidationError):
        type(instance).model_validate(data)


def test_projection_rejects_unknown_fields(projection):
    _rejects_extra(projection)


def test_snapshot_and_records_reject_unknown_fields(snapshot):
    _rejects_extra(snapshot)
    _rejects_extra(snapshot.deep_dive_probes[0])
    _rejects_extra(snapshot.deep_dive_turns[0])


def test_artifact_models_reject_unknown_fields(material):
    _rejects_extra(material.functional_requirements[0])
    _rejects_extra(material.non_functional_requirements[0])
    _rejects_extra(material.entities[0])
    _rejects_extra(material.api_operations[0])


def test_graph_contracts_reject_unknown_fields(material):
    _rejects_extra(material.graph_document)
    _rejects_extra(material.graph_document.nodes[0])
    _rejects_extra(material.graph_document.edges[0])


def test_static_finding_rejects_unknown_fields():
    finding = StaticFinding(
        finding_id="finding_unlinked_fr2",
        kind="requirements.unlinked_api",
        artifact_refs=[ArtifactRef(artifact_type=ArtifactType.REQUIREMENT, artifact_id="FR2")],
        fact_text="FR2 is not listed as supported by any API operation.",
    )
    _rejects_extra(finding)


def test_graph_node_has_no_overloaded_type_field():
    data = {
        "id": "svc",
        "role": "service",
        "label": "Service",
        "type": "service",
    }
    with pytest.raises(ValidationError):
        GraphNode.model_validate(data)


def test_graph_edge_has_no_overloaded_connection_type_field():
    data = {
        "id": "e1",
        "source_node_id": "a",
        "target_node_id": "b",
        "connection_type": "sync",
    }
    with pytest.raises(ValidationError):
        GraphEdge.model_validate(data)


def test_invalid_enum_value_is_rejected():
    with pytest.raises(ValidationError):
        GraphNode(id="svc", role="server", label="Service")


def test_custom_values_require_their_display_names():
    with pytest.raises(ValidationError):
        GraphNode(id="svc", role=NodeRole.CUSTOM, label="Service")
    with pytest.raises(ValidationError):
        EdgeProtocol(kind=ProtocolKind.CUSTOM)
    with pytest.raises(ValidationError):
        GraphEdge(
            id="e1",
            source_node_id="a",
            target_node_id="b",
            interaction_pattern=InteractionPattern.CUSTOM,
        )


def test_known_values_reject_custom_names():
    with pytest.raises(ValidationError):
        GraphNode(
            id="svc",
            role=NodeRole.SERVICE,
            custom_role_name="weird",
            label="Service",
        )
    with pytest.raises(ValidationError):
        EdgeProtocol(kind=ProtocolKind.HTTP_REST, custom_name="weird")


def test_projection_and_context_node_have_no_presentation_fields():
    assert "icon_key" not in DesignContextProjection.model_fields
    assert "icon_key" not in GraphContextNode.model_fields
    assert "layout" not in DesignContextProjection.model_fields
    assert "rubric" not in DesignContextProjection.model_fields


def test_judge_output_has_no_static_findings():
    assert "static_findings" not in JudgeOutput.model_fields


def test_static_finding_rejects_verdict_vocabulary():
    with pytest.raises(ValidationError):
        StaticFinding(
            finding_id="f1",
            kind="graph.orphan_node",
            fact_text="node worker_1 did not pass the reachability check",
        )


def test_static_finding_requires_a_dotted_kind():
    with pytest.raises(ValidationError):
        StaticFinding(
            finding_id="f1",
            kind="orphan_node",
            fact_text="node worker_1 is not reachable from any client.",
        )


def test_judge_output_requires_at_least_one_criterion():
    with pytest.raises(ValidationError):
        JudgeOutput(criteria=[])


def test_design_context_projection_requires_a_graph():
    with pytest.raises(ValidationError):
        DesignContextProjection(graph=None)  # type: ignore[arg-type]


def test_turn_role_and_operation_are_explicit(snapshot):
    turn = snapshot.deep_dive_turns[0]
    assert turn.role is TurnRole.INTERVIEWER
    assert turn.operation is TurnOperation.PRIMARY_PROBE
    assert DeepDiveProbe.model_fields["status"] is not None

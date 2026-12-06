"""Mechanically convert an authored fixture into a revision-snapshot payload.

Conversion is deterministic: the same Markdown produces byte-identical JSON.
It never calls a model. IDs the author does not write are derived with the
published conventions (API operation and entity IDs), timestamps are fixed,
and GraphLayout is a deterministic presentation-only placeholder because the
judge never reads node positions.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from groundwork.contracts import (
    DEEP_DIVE_PROBE_SCHEMA_VERSION,
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    EXCERPT_NORMALIZATION_VERSION,
    GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
    DeepDiveProbe,
    DeepDiveTurn,
    DesignContextProjection,
    GraphLayout,
    NodePosition,
    ProbeContextSnapshot,
    ProbeVersionMetadata,
    RevisionSnapshot,
    SnapshotArtifacts,
    TurnOperation,
    TurnRole,
    build_design_context_projection,
    design_context_fingerprint,
    golden_json,
    validate_graph_structure,
)

from .errors import CalibrationInputError, ValidationIssue
from .fixtures import FixtureDocument, ProbeSpec
from .manifest import CalibrationManifest, FixtureEntry

_SESSION_ID = "calibration_fixture"
_BASE_TIME = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def build_snapshot(
    document: FixtureDocument,
    manifest: CalibrationManifest,
    entry: FixtureEntry,
) -> RevisionSnapshot:
    """Build the frozen revision snapshot for one authored fixture."""

    _check_graph(document)
    turns_by_probe, probes = _build_probes(document, manifest)
    all_turns = [turn for turns in turns_by_probe for turn in turns]
    snapshot = RevisionSnapshot(
        versions=manifest.version_refs(),
        artifacts=SnapshotArtifacts(
            functional_requirements=list(document.functional_requirements),
            non_functional_requirements=list(document.non_functional_requirements),
            assumptions=list(document.assumptions),
            estimates=list(document.estimates),
            entities=list(document.entities),
            api_operations=list(document.api_operations),
            data_flow=document.data_flow,
        ),
        graph_document=document.graph_document,
        graph_layout=_layout(document),
        clarifications=list(document.clarifications),
        deep_dive_probes=probes,
        deep_dive_turns=all_turns,
    )
    # Round-trip the generated payload through the frozen schema once so a
    # converter defect fails here rather than in a later calibration run.
    RevisionSnapshot.model_validate_json(serialize_snapshot(snapshot))
    return snapshot


def serialize_snapshot(snapshot: RevisionSnapshot) -> str:
    return golden_json(snapshot)


def _build_probes(
    document: FixtureDocument, manifest: CalibrationManifest
) -> tuple[list[list[DeepDiveTurn]], list[DeepDiveProbe]]:
    turns_by_probe: list[list[DeepDiveTurn]] = []
    probes: list[DeepDiveProbe] = []
    prior_turns: list[DeepDiveTurn] = []
    turn_index = 0

    for probe_spec in sorted(document.probes, key=lambda probe: probe.order):
        turns = _probe_turns(probe_spec, start_index=turn_index)
        turn_index += len(turns)
        projection = build_design_context_projection(
            graph=document.graph_document,
            functional_requirements=document.functional_requirements,
            non_functional_requirements=document.non_functional_requirements,
            assumptions=document.assumptions,
            estimates=document.estimates,
            entities=document.entities,
            api_operations=document.api_operations,
            data_flow=document.data_flow,
            clarifications=document.clarifications,
            deep_dive_turns=prior_turns,
        )
        probe_created = _timestamp(probe_spec.order * 100)
        probe_updated = (
            turns[-1].created_at if turns else probe_created
        )
        probes.append(
            DeepDiveProbe(
                schema_version=DEEP_DIVE_PROBE_SCHEMA_VERSION,
                probe_id=probe_spec.probe_id,
                session_id=_SESSION_ID,
                order=probe_spec.order,
                concern_id=probe_spec.concern_id,
                topic=probe_spec.topic,
                category=probe_spec.category,
                title=probe_spec.title,
                question_text=_question_text(probe_spec),
                references=list(probe_spec.references),
                stress_scenario_id=probe_spec.stress_scenario_id,
                context_snapshot=ProbeContextSnapshot(
                    design_context_schema_version=projection.schema_version,
                    design_context=projection,
                    fingerprint=design_context_fingerprint(projection),
                ),
                versions=_probe_versions(manifest),
                status=probe_spec.status,
                follow_up_count=_follow_up_count(probe_spec),
                created_at=probe_created,
                updated_at=probe_updated,
            )
        )
        turns_by_probe.append(turns)
        prior_turns = [*prior_turns, *turns]

    # Validate the question text now that every probe has one.
    for probe in probes:
        if not probe.question_text.strip():
            raise CalibrationInputError(
                [
                    ValidationIssue(
                        code="fixture.probe_missing_question",
                        message=f"probe {probe.probe_id} has no INTERVIEWER question",
                        path=document.source,
                    )
                ]
            )
    return turns_by_probe, probes


def build_document_projection(document: FixtureDocument) -> DesignContextProjection:
    """Build the whole-design projection for a fixture, including its turns."""

    turns: list[DeepDiveTurn] = []
    index = 0
    for probe in sorted(document.probes, key=lambda item: item.order):
        turns.extend(_probe_turns(probe, start_index=index))
        index += len(probe.turns)
    return build_design_context_projection(
        graph=document.graph_document,
        functional_requirements=document.functional_requirements,
        non_functional_requirements=document.non_functional_requirements,
        assumptions=document.assumptions,
        estimates=document.estimates,
        entities=document.entities,
        api_operations=document.api_operations,
        data_flow=document.data_flow,
        clarifications=document.clarifications,
        deep_dive_turns=turns,
    )


def _probe_turns(spec: ProbeSpec, *, start_index: int) -> list[DeepDiveTurn]:
    turns: list[DeepDiveTurn] = []
    interviewer_seen = 0
    for offset, turn_spec in enumerate(spec.turns):
        sequence = offset + 1
        if turn_spec.role is TurnRole.INTERVIEWER:
            operation = (
                TurnOperation.PRIMARY_PROBE
                if interviewer_seen == 0
                else TurnOperation.FOLLOW_UP
            )
            interviewer_seen += 1
        else:
            operation = TurnOperation.CANDIDATE_RESPONSE
        turns.append(
            DeepDiveTurn(
                turn_id=f"turn_{spec.probe_id}_{sequence}",
                probe_id=spec.probe_id,
                session_id=_SESSION_ID,
                sequence=sequence,
                role=turn_spec.role,
                content=turn_spec.content,
                created_at=_timestamp(start_index + offset + 1),
                operation=operation,
            )
        )
    return turns


def _question_text(spec: ProbeSpec) -> str:
    for turn in spec.turns:
        if turn.role is TurnRole.INTERVIEWER:
            return turn.content
    return ""


def _follow_up_count(spec: ProbeSpec) -> int:
    interviewer_turns = sum(
        1 for turn in spec.turns if turn.role is TurnRole.INTERVIEWER
    )
    return max(0, interviewer_turns - 1)


def _layout(document: FixtureDocument) -> GraphLayout:
    return GraphLayout(
        positions={
            node.id: NodePosition(x=float(index * 220), y=120.0)
            for index, node in enumerate(document.graph_document.nodes)
        }
    )


def _probe_versions(manifest: CalibrationManifest) -> ProbeVersionMetadata:
    return ProbeVersionMetadata(
        problem_id=manifest.problem_id,
        problem_version=manifest.problem_version,
        knowledge_profile_id=manifest.knowledge_profile_id,
        knowledge_profile_version=manifest.knowledge_profile_version,
        interviewer_profile_id=manifest.interviewer_profile_id,
        interviewer_profile_version=manifest.interviewer_profile_version,
        prompt_template_version="calibration-fixture",
        provider="calibration-fixture",
        model="calibration-fixture",
        gateway_capability_tier="fixture",
        graph_schema_version=manifest.graph_schema_version,
        graph_context_projection_schema_version=GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
        design_context_projection_schema_version=(
            DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION
        ),
        excerpt_normalization_version=EXCERPT_NORMALIZATION_VERSION,
    )


def _timestamp(offset_seconds: int) -> datetime:
    return _BASE_TIME + timedelta(seconds=offset_seconds)


def _check_graph(document: FixtureDocument) -> None:
    errors = validate_graph_structure(document.graph_document)
    if not errors:
        return
    raise CalibrationInputError(
        [
            ValidationIssue(
                code=error.code,
                message=error.message,
                path=document.source,
                hint="fix the graph table; the fixture must satisfy the graph contract",
            )
            for error in errors
        ]
    )

"""Evidence reference resolution and anchoring (spec §10.10).

An evidence reference is resolved against the immutable revision's
``DesignContextProjection``. Interviewer-authored text is never citable as
candidate evidence. Anchoring proves that the cited text exists in the cited
field; it does not prove that the text supports the criterion (tier 3).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from .artifacts import ApiOperation, Entity, NonFunctionalRequirement
from .judge import Evidence
from .normalization import ExcerptMatch, match_excerpt
from .projection import (
    ClarificationExchange,
    DesignContextProjection,
    GraphContextEdge,
    GraphContextNode,
)
from .references import ArtifactRef, ArtifactType

_INDEXED_FIELD = re.compile(r"^([a-z_]+)\[(\d+)\]$")


@dataclass(frozen=True)
class ResolvedField:
    text: str | None
    citable: bool
    reason: str | None = None


@dataclass(frozen=True)
class EvidenceCheck:
    ok: bool
    display_text: str | None
    reason: str | None
    normalization_rescued: bool


def resolve_field(
    projection: DesignContextProjection, reference: ArtifactRef
) -> ResolvedField:
    match reference.artifact_type:
        case ArtifactType.REQUIREMENT:
            return _from_text(
                _find(projection.functional_requirements, reference.artifact_id),
                reference.field,
                {"text": "text"},
            )
        case ArtifactType.NFR:
            nfr = _find(projection.non_functional_requirements, reference.artifact_id)
            return _from_nfr(nfr, reference.field)
        case ArtifactType.ASSUMPTION:
            return _from_text(
                _find(projection.assumptions, reference.artifact_id),
                reference.field,
                {"text": "text"},
            )
        case ArtifactType.ESTIMATE:
            return _from_text(
                _find(projection.estimates, reference.artifact_id),
                reference.field,
                {"text": "text", "calculation": "calculation", "implication": "implication"},
            )
        case ArtifactType.ENTITY:
            return _from_entity(
                _find(projection.entities, reference.artifact_id), reference.field
            )
        case ArtifactType.API_OPERATION:
            return _from_api_operation(
                _find(projection.api_operations, reference.artifact_id), reference.field
            )
        case ArtifactType.DATA_FLOW_STEP:
            step = None
            if projection.data_flow is not None:
                step = _find(projection.data_flow.steps, reference.artifact_id)
            return _from_text(step, reference.field, {"description": "description"})
        case ArtifactType.GRAPH_NODE:
            return _from_graph_node(projection, reference)
        case ArtifactType.GRAPH_EDGE:
            return _from_graph_edge(projection, reference)
        case ArtifactType.CLARIFICATION:
            return _from_clarification(projection, reference)
        case ArtifactType.DEEP_DIVE_TURN:
            return _from_deep_dive_turn(projection, reference)
        case ArtifactType.DEEP_DIVE_PROBE:
            return ResolvedField(
                text=None,
                citable=False,
                reason="probe_question_is_interviewer_authored",
            )
    return ResolvedField(text=None, citable=False, reason="unknown_artifact_type")


def check_evidence(
    projection: DesignContextProjection, evidence: Evidence
) -> EvidenceCheck:
    resolved = resolve_field(projection, evidence.reference)
    if resolved.text is None:
        return EvidenceCheck(
            ok=False,
            display_text=None,
            reason=resolved.reason or "unresolved_reference",
            normalization_rescued=False,
        )
    if not resolved.citable:
        return EvidenceCheck(
            ok=False,
            display_text=None,
            reason=resolved.reason or "not_candidate_authored",
            normalization_rescued=False,
        )
    match: ExcerptMatch = match_excerpt(resolved.text, evidence.excerpt)
    return EvidenceCheck(
        ok=match.ok,
        display_text=match.display_text,
        reason=match.reason,
        normalization_rescued=match.normalization_rescued,
    )


def _find(items: Iterable[object], item_id: str) -> object | None:
    for item in items:
        if getattr(item, "id", None) == item_id:
            return item
    return None


def _from_text(item: object | None, field: str | None, fields: dict[str, str]) -> ResolvedField:
    if item is None:
        return ResolvedField(text=None, citable=False, reason="reference_not_found")
    name = field or next(iter(fields))
    if name not in fields:
        return ResolvedField(text=None, citable=False, reason="field_not_found")
    value = getattr(item, fields[name], None)
    if not isinstance(value, str):
        return ResolvedField(text=None, citable=False, reason="field_is_empty")
    return ResolvedField(text=value, citable=True)


def _from_nfr(nfr: object | None, field: str | None) -> ResolvedField:
    if not isinstance(nfr, NonFunctionalRequirement):
        return ResolvedField(text=None, citable=False, reason="reference_not_found")
    name = field or "text"
    value = getattr(nfr, name, None)
    if not isinstance(value, str):
        return ResolvedField(text=None, citable=False, reason="field_not_found_or_empty")
    return ResolvedField(text=value, citable=True)


def _from_entity(entity: object | None, field: str | None) -> ResolvedField:
    if not isinstance(entity, Entity):
        return ResolvedField(text=None, citable=False, reason="reference_not_found")
    indexed = _INDEXED_FIELD.match(field or "")
    if indexed is not None and indexed.group(1) == "fields":
        index = int(indexed.group(2))
        if index >= len(entity.fields):
            return ResolvedField(text=None, citable=False, reason="field_index_out_of_range")
        return ResolvedField(text=_render_entity_field(entity, index), citable=True)
    if field in (None, "purpose"):
        if entity.purpose is None:
            return ResolvedField(text=None, citable=False, reason="field_is_empty")
        return ResolvedField(text=entity.purpose, citable=True)
    if field in {"name", "lifecycle_notes"}:
        value = getattr(entity, field, None)
        if not isinstance(value, str):
            return ResolvedField(text=None, citable=False, reason="field_is_empty")
        return ResolvedField(text=value, citable=True)
    return ResolvedField(text=None, citable=False, reason="field_not_found")


def _render_entity_field(entity: Entity, index: int) -> str:
    field = entity.fields[index]
    parts = [field.type]
    parts.extend(field.constraints)
    if field.nullable:
        parts.append("nullable")
    return f"{field.name} ({', '.join(parts)})"


def _from_api_operation(
    operation: object | None, field: str | None
) -> ResolvedField:
    if not isinstance(operation, ApiOperation):
        return ResolvedField(text=None, citable=False, reason="reference_not_found")
    name = field or "path_or_name"
    value = getattr(operation, name, None)
    if not isinstance(value, str):
        return ResolvedField(text=None, citable=False, reason="field_not_found_or_empty")
    return ResolvedField(text=value, citable=True)


def _from_graph_node(
    projection: DesignContextProjection, reference: ArtifactRef
) -> ResolvedField:
    node = _find(projection.graph.nodes, reference.artifact_id)
    if not isinstance(node, GraphContextNode):
        return ResolvedField(text=None, citable=False, reason="reference_not_found")
    indexed = _INDEXED_FIELD.match(reference.field or "")
    if indexed is not None and indexed.group(1) == "annotations":
        index = int(indexed.group(2))
        if index >= len(node.annotations):
            return ResolvedField(text=None, citable=False, reason="field_index_out_of_range")
        return ResolvedField(text=node.annotations[index], citable=True)
    name = reference.field or "label"
    value = getattr(node, name, None)
    if not isinstance(value, str):
        return ResolvedField(text=None, citable=False, reason="field_not_found_or_empty")
    return ResolvedField(text=value, citable=True)


def _from_graph_edge(
    projection: DesignContextProjection, reference: ArtifactRef
) -> ResolvedField:
    edge = _find(projection.graph.edges, reference.artifact_id)
    if not isinstance(edge, GraphContextEdge):
        return ResolvedField(text=None, citable=False, reason="reference_not_found")
    indexed = _INDEXED_FIELD.match(reference.field or "")
    if indexed is not None and indexed.group(1) == "annotations":
        index = int(indexed.group(2))
        if index >= len(edge.annotations):
            return ResolvedField(text=None, citable=False, reason="field_index_out_of_range")
        return ResolvedField(text=edge.annotations[index], citable=True)
    if reference.field == "protocol":
        if edge.protocol is None:
            return ResolvedField(text=None, citable=False, reason="field_is_empty")
        if edge.protocol.custom_name is not None:
            protocol_value = edge.protocol.custom_name
        else:
            protocol_value = str(edge.protocol.kind)
        return ResolvedField(text=protocol_value, citable=True)
    name = reference.field or "label"
    value = getattr(edge, name, None)
    if isinstance(value, str):
        return ResolvedField(text=value, citable=True)
    return ResolvedField(text=None, citable=False, reason="field_not_found_or_empty")


def _from_clarification(
    projection: DesignContextProjection, reference: ArtifactRef
) -> ResolvedField:
    exchange = _find(projection.clarifications, reference.artifact_id)
    if not isinstance(exchange, ClarificationExchange):
        return ResolvedField(text=None, citable=False, reason="reference_not_found")
    name = reference.field or "answer"
    if name == "question":
        return ResolvedField(text=exchange.question, citable=True)
    if name == "answer":
        return ResolvedField(
            text=exchange.answer,
            citable=False,
            reason="clarification_answer_is_interviewer_authored",
        )
    return ResolvedField(text=None, citable=False, reason="field_not_found")


def _from_deep_dive_turn(
    projection: DesignContextProjection, reference: ArtifactRef
) -> ResolvedField:
    turn = next(
        (item for item in projection.deep_dive_turns if item.turn_id == reference.artifact_id),
        None,
    )
    if turn is None:
        return ResolvedField(text=None, citable=False, reason="reference_not_found")
    if reference.field not in (None, "content"):
        return ResolvedField(text=None, citable=False, reason="field_not_found")
    citable = turn.role.value == "candidate"
    return ResolvedField(
        text=turn.content,
        citable=citable,
        reason=None if citable else "deep_dive_turn_is_interviewer_authored",
    )

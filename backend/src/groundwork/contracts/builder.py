"""Pure builders for the shared projections.

The builder takes candidate content and produces the frozen projection shape.
It sorts every ID-keyed list so the same content in a different insertion order
serializes byte-identically (spec §8.5 rule 1), and it never copies timestamps,
provider metadata, layout, icons, or internal rationale into the projection.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from .artifacts import (
    ApiOperation,
    Assumption,
    DataFlow,
    Entity,
    Estimate,
    FunctionalRequirement,
    NonFunctionalRequirement,
)
from .graph import GraphDocument
from .probes import DeepDiveTurn
from .projection import (
    ClarificationExchange,
    DesignContextProjection,
    DesignContextTurn,
    GraphContextProjection,
    build_graph_context_projection,
)
from .version import DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION


def build_design_context_projection(
    *,
    graph: GraphDocument,
    functional_requirements: Iterable[FunctionalRequirement] = (),
    non_functional_requirements: Iterable[NonFunctionalRequirement] = (),
    assumptions: Iterable[Assumption] = (),
    estimates: Iterable[Estimate] = (),
    entities: Iterable[Entity] = (),
    api_operations: Iterable[ApiOperation] = (),
    data_flow: DataFlow | None = None,
    clarifications: Iterable[ClarificationExchange] = (),
    deep_dive_turns: Iterable[DeepDiveTurn] = (),
    graph_projection: GraphContextProjection | None = None,
) -> DesignContextProjection:
    """Build the deterministic whole-design projection."""

    projection = graph_projection or build_graph_context_projection(graph)
    turns = [to_design_context_turn(turn) for turn in deep_dive_turns]
    turns.sort(key=lambda turn: (turn.probe_id, turn.sequence, turn.turn_id))

    data_flow_steps = None
    if data_flow is not None:
        data_flow_steps = data_flow.model_copy(
            update={"steps": sorted(data_flow.steps, key=lambda step: step.id)}
        )

    return DesignContextProjection(
        schema_version=DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
        graph=projection,
        functional_requirements=_sorted(functional_requirements),
        non_functional_requirements=_sorted(non_functional_requirements),
        assumptions=_sorted(assumptions),
        estimates=_sorted(estimates),
        entities=_sorted(entities),
        api_operations=_sorted(api_operations),
        data_flow=data_flow_steps,
        clarifications=_sorted(clarifications),
        deep_dive_turns=turns,
    )


def to_design_context_turn(turn: DeepDiveTurn) -> DesignContextTurn:
    return DesignContextTurn(
        turn_id=turn.turn_id,
        probe_id=turn.probe_id,
        sequence=turn.sequence,
        role=turn.role,
        content=turn.content,
        artifact_refs=list(turn.artifact_refs),
    )


class _HasId(Protocol):
    id: str


def _sorted[ItemT: _HasId](items: Iterable[ItemT]) -> list[ItemT]:
    # Every artifact model in this package exposes a stable ``id``.
    return sorted(items, key=lambda item: item.id)

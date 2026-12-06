"""Deep Dive context assembly (spec §8.3, §8.5, §9, §10.3).

The context builder is the only place the interviewer's model input is assembled.
It reads the candidate's design through the shared ``DesignContextProjection``
built from the frozen ``GraphDocument`` and artifacts, never from raw artifact
rows or React Flow objects. Profile facts, concerns, stress scenarios, and
allowed quantities are attached separately from the versioned problem profile.

Everything here is pure and deterministic for the same inputs.
"""

from __future__ import annotations

from collections.abc import Iterable

from groundwork.catalog import Concern, ProblemProfile
from groundwork.catalog.profile import StressScenario as ProfileStressScenario
from groundwork.contracts import (
    ClarificationExchange,
    DeepDiveProbe,
    DeepDiveTurn,
    DesignContextProjection,
    GraphDocument,
    NodeRole,
    SnapshotArtifacts,
    build_design_context_projection,
)

from .validation import Quantity, StressScenario, extract_quantities


def build_session_projection(
    *,
    artifacts: SnapshotArtifacts,
    graph: GraphDocument,
    clarifications: Iterable[ClarificationExchange] = (),
    turns: Iterable[DeepDiveTurn] = (),
) -> DesignContextProjection:
    """Build the whole-design projection the interviewer and judge share."""

    return build_design_context_projection(
        graph=graph,
        functional_requirements=artifacts.functional_requirements,
        non_functional_requirements=artifacts.non_functional_requirements,
        assumptions=artifacts.assumptions,
        estimates=artifacts.estimates,
        entities=artifacts.entities,
        api_operations=artifacts.api_operations,
        data_flow=artifacts.data_flow,
        clarifications=clarifications,
        deep_dive_turns=turns,
    )


def explored_concern_ids(probes: Iterable[DeepDiveProbe]) -> frozenset[str]:
    """Concerns already used by a probe, whatever the probe status (spec §8.1)."""

    return frozenset(probe.concern_id for probe in probes)


def eligible_concerns(
    profile: ProblemProfile, probes: Iterable[DeepDiveProbe]
) -> list[Concern]:
    """The deterministic set of profile concerns not yet explored."""

    explored = explored_concern_ids(probes)
    return [concern for concern in profile.concerns if concern.id not in explored]


def declared_quantities(profile: ProblemProfile) -> tuple[Quantity, ...]:
    """Every quantity-with-unit the model may state from declared problem facts."""

    quantities: list[Quantity] = []
    for fact in profile.facts:
        quantities.extend(extract_quantities(fact.text))
        if fact.value is not None and fact.unit is not None:
            quantities.extend(extract_quantities(f"{fact.value} {fact.unit}"))
    for allowed in profile.allowed_quantities:
        quantities.extend(extract_quantities(f"{allowed.quantity} {allowed.unit}"))
    return tuple(dict.fromkeys(quantities))


def expected_considerations(profile: ProblemProfile) -> tuple[str, ...]:
    """The tier-2 near-verbatim comparison set from the approved profile."""

    values: list[str] = []
    for concern in profile.concerns:
        values.extend(concern.expected_considerations)
    return tuple(dict.fromkeys(values))


def profile_stress_scenario(
    profile: ProblemProfile, scenario_id: str
) -> ProfileStressScenario | None:
    for scenario in profile.stress_scenarios:
        if scenario.id == scenario_id:
            return scenario
    return None


def scenario_quantities(scenario: ProfileStressScenario) -> tuple[Quantity, ...]:
    quantities = list(extract_quantities(f"{scenario.stressed_value} {scenario.unit}"))
    quantities.extend(extract_quantities(scenario.expected_behavior))
    return tuple(dict.fromkeys(quantities))


def validation_scenario(
    profile: ProblemProfile, scenario_id: str | None
) -> StressScenario | None:
    if scenario_id is None:
        return None
    scenario = profile_stress_scenario(profile, scenario_id)
    if scenario is None:
        return None
    return StressScenario(scenario_id=scenario.id, quantities=scenario_quantities(scenario))


def stress_scenario_ids(profile: ProblemProfile) -> frozenset[str]:
    return frozenset(scenario.id for scenario in profile.stress_scenarios)


def present_node_roles(projection: DesignContextProjection) -> frozenset[NodeRole]:
    return frozenset(node.role for node in projection.graph.nodes)

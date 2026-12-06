"""Projection determinism, exclusions, and node/edge field independence."""

from __future__ import annotations

import dataclasses
import json
import random

from support import build_projection, build_turns

from groundwork.contracts import (
    GraphDocument,
    GraphNode,
    InteractionPattern,
    NodeRole,
    build_design_context_projection,
    golden_json,
)

FORBIDDEN_KEYS = {
    "icon_key",
    "positions",
    "viewport",
    "selection",
    "hover",
    "focus",
    "layout",
    "rubric",
    "rationale",
    "reference_solution",
    "evaluator_notes",
}


def _all_keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from _all_keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _all_keys(child)


def test_projection_contains_no_presentation_or_rubric_keys(projection):
    keys = set(_all_keys(projection.model_dump(mode="json")))
    assert keys.isdisjoint(FORBIDDEN_KEYS)


def test_icon_key_does_not_reach_the_projection(material, projection):
    decorated = GraphDocument(
        nodes=[
            node.model_copy(update={"icon_key": "workflow"})
            for node in material.graph_document.nodes
        ],
        edges=material.graph_document.edges,
    )
    material_with_icons = dataclasses.replace(material, graph_document=decorated)
    assert golden_json(build_projection(material_with_icons)) == golden_json(projection)


def test_projection_is_deterministic_under_insertion_order(material, projection):
    rng = random.Random(20260101)
    shuffled = dataclasses.replace(
        material,
        functional_requirements=rng.sample(
            material.functional_requirements, len(material.functional_requirements)
        ),
        non_functional_requirements=rng.sample(
            material.non_functional_requirements, len(material.non_functional_requirements)
        ),
        assumptions=rng.sample(material.assumptions, len(material.assumptions)),
        estimates=rng.sample(material.estimates, len(material.estimates)),
        entities=rng.sample(material.entities, len(material.entities)),
        api_operations=rng.sample(material.api_operations, len(material.api_operations)),
        graph_document=material.graph_document.model_copy(
            update={
                "nodes": rng.sample(
                    material.graph_document.nodes, len(material.graph_document.nodes)
                ),
                "edges": rng.sample(
                    material.graph_document.edges, len(material.graph_document.edges)
                ),
            }
        ),
    )
    rebuilt = build_design_context_projection(
        graph=shuffled.graph_document,
        functional_requirements=shuffled.functional_requirements,
        non_functional_requirements=shuffled.non_functional_requirements,
        assumptions=shuffled.assumptions,
        estimates=shuffled.estimates,
        entities=shuffled.entities,
        api_operations=shuffled.api_operations,
    )
    assert golden_json(rebuilt) == golden_json(projection)


def test_candidate_and_interviewer_roles_are_preserved(material):
    projection = build_projection(material, build_turns())
    roles = [(turn.role.value, turn.sequence) for turn in projection.deep_dive_turns]
    assert roles == [
        ("interviewer", 1),
        ("candidate", 2),
        ("interviewer", 3),
    ]


def test_node_fields_are_independent_dimensions():
    base = GraphNode(
        id="node_1",
        role=NodeRole.SERVICE,
        label="Link API",
        technology="FastAPI",
        subtitle="HTTP service",
        annotations=["Handles redirects"],
    )
    base_dump = base.model_dump(mode="json")

    overrides = {
        "role": NodeRole.API_GATEWAY,
        "label": "Edge API",
        "technology": "Go",
        "subtitle": "Gateway",
        "annotations": ["Different note"],
    }
    for field, value in overrides.items():
        changed = base.model_copy(update={field: value}).model_dump(mode="json")
        differences = {key for key in base_dump if base_dump[key] != changed[key]}
        assert differences == {field}


def test_edge_fields_are_independent_dimensions(material):
    base = material.graph_document.edges[0]
    base_dump = base.model_dump(mode="json")
    assert base.interaction_pattern is InteractionPattern.SYNCHRONOUS
    assert base.protocol is not None

    for field, value in {
        "label": "Other label",
        "purpose": "Other purpose",
        "interaction_pattern": InteractionPattern.ASYNCHRONOUS,
        "annotations": ["retry-safe"],
    }.items():
        changed = base.model_copy(update={field: value}).model_dump(mode="json")
        differences = {key for key in base_dump if base_dump[key] != changed[key]}
        assert differences == {field}


def test_projection_json_is_byte_stable(projection):
    first = golden_json(projection)
    second = golden_json(projection.model_validate(json.loads(first)))
    assert first == second

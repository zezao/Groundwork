"""Dual-hash contract: layout/icon only changes and canonical stability."""

from __future__ import annotations

import dataclasses

from support import build_projection

from groundwork.contracts import (
    GraphLayout,
    NodePosition,
    ProblemRef,
    canonical_json,
    canonical_snapshot_dict,
    content_hash,
    design_context_fingerprint,
    semantic_content_hash,
    semantic_snapshot_dict,
)


def _with_layout(snapshot):
    positions = {
        node_id: NodePosition(x=position.x + 40.0, y=position.y + 10.0)
        for node_id, position in snapshot.graph_layout.positions.items()
    }
    return snapshot.model_copy(update={"graph_layout": GraphLayout(positions=positions)})


def _with_icon(snapshot):
    nodes = [
        node.model_copy(update={"icon_key": "workflow"}) if index == 0 else node
        for index, node in enumerate(snapshot.graph_document.nodes)
    ]
    return snapshot.model_copy(
        update={"graph_document": snapshot.graph_document.model_copy(update={"nodes": nodes})}
    )


def _with_annotation(snapshot):
    nodes = [
        node.model_copy(update={"annotations": ["A new candidate note"]})
        if index == 0
        else node
        for index, node in enumerate(snapshot.graph_document.nodes)
    ]
    return snapshot.model_copy(
        update={"graph_document": snapshot.graph_document.model_copy(update={"nodes": nodes})}
    )


def test_layout_change_alters_only_content_hash(snapshot):
    moved = _with_layout(snapshot)
    assert content_hash(moved) != content_hash(snapshot)
    assert semantic_content_hash(moved) == semantic_content_hash(snapshot)


def test_icon_change_alters_only_content_hash(snapshot):
    decorated = _with_icon(snapshot)
    assert content_hash(decorated) != content_hash(snapshot)
    assert semantic_content_hash(decorated) == semantic_content_hash(snapshot)


def test_semantic_change_alters_both_hashes(snapshot):
    changed = _with_annotation(snapshot)
    assert content_hash(changed) != content_hash(snapshot)
    assert semantic_content_hash(changed) != semantic_content_hash(snapshot)


def test_artifact_insertion_order_does_not_change_hashes(snapshot):
    reordered = snapshot.model_copy(
        update={
            "artifacts": snapshot.artifacts.model_copy(
                update={
                    "functional_requirements": list(
                        reversed(snapshot.artifacts.functional_requirements)
                    ),
                    "api_operations": list(reversed(snapshot.artifacts.api_operations)),
                }
            )
        }
    )
    assert content_hash(reordered) == content_hash(snapshot)
    assert semantic_content_hash(reordered) == semantic_content_hash(snapshot)


def test_version_metadata_is_a_hash_input(snapshot):
    bumped = snapshot.model_copy(
        update={
            "versions": snapshot.versions.model_copy(
                update={
                    "problem": ProblemRef(id=snapshot.versions.problem.id, version="2")
                }
            )
        }
    )
    assert content_hash(bumped) != content_hash(snapshot)
    assert semantic_content_hash(bumped) != semantic_content_hash(snapshot)


def test_semantic_payload_excludes_layout_and_icons(snapshot):
    semantic = semantic_snapshot_dict(snapshot)
    assert "graph_layout" not in semantic
    assert all("icon_key" not in node for node in semantic["graph_document"]["nodes"])


def test_projection_versions_are_not_hash_inputs(snapshot):
    payload = canonical_snapshot_dict(snapshot)
    for probe in payload["deep_dive_probes"]:
        assert "graph_context_projection_schema_version" not in probe["versions"]
        assert "design_context_projection_schema_version" not in probe["versions"]
        assert "excerpt_normalization_version" not in probe["versions"]


def test_projection_fingerprint_is_order_independent(material):
    projection = build_projection(material)
    reversed_material = dataclasses.replace(
        material,
        functional_requirements=list(reversed(material.functional_requirements)),
        graph_document=material.graph_document.model_copy(
            update={"nodes": list(reversed(material.graph_document.nodes))}
        ),
    )
    assert design_context_fingerprint(build_projection(reversed_material)) == (
        design_context_fingerprint(projection)
    )


def test_canonical_json_sorts_keys_and_is_stable():
    assert canonical_json({"b": 2, "a": 1}) == canonical_json({"a": 1, "b": 2})
    assert canonical_json({"a": None}) == b'{"a":null}'


def test_hashes_are_sha256_hex(snapshot):
    assert len(content_hash(snapshot)) == 64
    assert len(semantic_content_hash(snapshot)) == 64

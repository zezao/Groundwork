"""Canonical JSON, stable ordering, and the dual-hash contract (spec §8.3).

* ``content_hash`` covers the complete canonical immutable snapshot, including
  ``GraphLayout`` positions and all persisted candidate/interviewer content.
* ``semantic_content_hash`` covers evaluation-relevant content: it drops layout
  positions and node ``icon_key`` values. A pure reposition changes the first
  hash and not the second.

Canonical JSON uses sorted keys, compact separators, UTF-8, and no NaN. ID-keyed
arrays are sorted so equivalent content in a different insertion order hashes
identically. Candidate-authored list order inside a field (annotations, entity
fields, relationships) is preserved.

Projection versions and the excerpt-normalization version are recorded on
probes and revisions but are not hash inputs (spec §8.3); the same is true of
autosave timestamps, request IDs, and timer ticks, none of which appear in the
snapshot payload.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel

from .projection import DesignContextProjection
from .snapshot import RevisionSnapshot

_NON_HASH_PROBE_VERSION_FIELDS = (
    "graph_context_projection_schema_version",
    "design_context_projection_schema_version",
    "excerpt_normalization_version",
)


def canonical_json(value: BaseModel | Any) -> bytes:
    """Return canonical UTF-8 bytes for a model or plain JSON value."""

    payload = _jsonable(value)
    text = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return text.encode("utf-8")


def golden_json(value: BaseModel | Any) -> str:
    """Return a reviewable, canonical pretty form used by checked-in goldens."""

    payload = _jsonable(value)
    return (
        json.dumps(
            payload,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    )


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def design_context_fingerprint(projection: DesignContextProjection) -> str:
    return sha256_hex(canonical_json(projection))


def content_hash(snapshot: RevisionSnapshot) -> str:
    return sha256_hex(canonical_json(canonical_snapshot_dict(snapshot)))


def semantic_content_hash(snapshot: RevisionSnapshot) -> str:
    return sha256_hex(canonical_json(semantic_snapshot_dict(snapshot)))


def canonical_snapshot_dict(snapshot: RevisionSnapshot) -> dict[str, Any]:
    payload = copy.deepcopy(snapshot.model_dump(mode="json"))
    return _canonicalize_snapshot_payload(payload, semantic=False)


def semantic_snapshot_dict(snapshot: RevisionSnapshot) -> dict[str, Any]:
    payload = copy.deepcopy(snapshot.model_dump(mode="json"))
    return _canonicalize_snapshot_payload(payload, semantic=True)


def _canonicalize_snapshot_payload(
    payload: dict[str, Any], *, semantic: bool
) -> dict[str, Any]:
    artifacts = payload["artifacts"]
    for key in (
        "functional_requirements",
        "non_functional_requirements",
        "assumptions",
        "estimates",
        "entities",
        "api_operations",
    ):
        artifacts[key] = _sorted_by(artifacts[key], "id")
    if artifacts.get("data_flow") is not None:
        artifacts["data_flow"]["steps"] = _sorted_by(
            artifacts["data_flow"]["steps"], "id"
        )

    graph = payload["graph_document"]
    graph["nodes"] = _sorted_by(graph["nodes"], "id")
    graph["edges"] = _sorted_by(graph["edges"], "id")

    payload["clarifications"] = _sorted_by(payload["clarifications"], "id")
    payload["deep_dive_probes"] = sorted(
        payload["deep_dive_probes"], key=lambda probe: (probe["order"], probe["probe_id"])
    )
    payload["deep_dive_turns"] = sorted(
        payload["deep_dive_turns"],
        key=lambda turn: (turn["probe_id"], turn["sequence"], turn["turn_id"]),
    )

    for probe in payload["deep_dive_probes"]:
        probe["references"] = _sort_refs(probe["references"])
        for field_name in _NON_HASH_PROBE_VERSION_FIELDS:
            probe["versions"].pop(field_name, None)
        _sort_projection_payload(probe["context_snapshot"]["design_context"])

    for turn in payload["deep_dive_turns"]:
        turn["artifact_refs"] = _sort_refs(turn["artifact_refs"])

    if semantic:
        payload.pop("graph_layout", None)
        for node in graph["nodes"]:
            node.pop("icon_key", None)

    return payload


def _sort_projection_payload(payload: dict[str, Any]) -> None:
    payload["graph"]["nodes"] = _sorted_by(payload["graph"]["nodes"], "id")
    payload["graph"]["edges"] = _sorted_by(payload["graph"]["edges"], "id")
    for key in (
        "functional_requirements",
        "non_functional_requirements",
        "assumptions",
        "estimates",
        "entities",
        "api_operations",
        "clarifications",
    ):
        payload[key] = _sorted_by(payload[key], "id")
    payload["deep_dive_turns"] = sorted(
        payload["deep_dive_turns"],
        key=lambda turn: (turn["probe_id"], turn["sequence"], turn["turn_id"]),
    )
    if payload.get("data_flow") is not None:
        payload["data_flow"]["steps"] = _sorted_by(
            payload["data_flow"]["steps"], "id"
        )
    for turn in payload["deep_dive_turns"]:
        turn["artifact_refs"] = _sort_refs(turn["artifact_refs"])


def _sorted_by(items: Iterable[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    return sorted(items, key=lambda item: item[key])


def _sort_refs(refs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        refs,
        key=lambda ref: (
            ref["artifact_type"],
            ref["artifact_id"],
            ref.get("field") or "",
        ),
    )


def _jsonable(value: BaseModel | Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    return value

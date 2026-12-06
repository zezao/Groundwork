"""Deterministic static findings over an immutable revision (spec §10.7.1).

Static findings are facts computed by ordinary code with no model involvement.
They carry no status, never gate submission, and are merged into the evaluation
by the backend. The ``StaticFinding`` container is fixed; the set of check kinds
is versioned application configuration, so adding a kind never versions the API
contract.

V1 ships four check kinds:

* ``graph.orphan_node``
* ``requirements.unlinked_api``
* ``requirements.nfr_without_numeric_target``
* ``deep_dives.unanswered_probe``

Each check follows the edge direction convention in §8.3 and states only what
it can prove (for example, an unlinked requirement records that no link was
recorded, not that no operation serves it).
"""

from __future__ import annotations

import re
from collections import defaultdict, deque
from collections.abc import Iterable

from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    FunctionalRequirement,
    GraphDocument,
    NodeRole,
    NonFunctionalRequirement,
    ProbeStatus,
    RevisionSnapshot,
    StaticFinding,
    TurnRole,
)
from groundwork.contracts.artifacts import ApiOperation
from groundwork.contracts.probes import DeepDiveProbe, DeepDiveTurn

#: Version of the configured check-kind set. New kinds are additive and bump
#: this value without changing the ``StaticFinding`` contract.
CHECK_KIND_SET_VERSION = "1"

KIND_ORPHAN_NODE = "graph.orphan_node"
KIND_UNLINKED_API = "requirements.unlinked_api"
KIND_NFR_WITHOUT_NUMERIC_TARGET = "requirements.nfr_without_numeric_target"
KIND_UNANSWERED_PROBE = "deep_dives.unanswered_probe"

_ENTRY_ROLES = frozenset({NodeRole.CLIENT, NodeRole.EXTERNAL_SYSTEM})
_HAS_DIGIT = re.compile(r"\d")


def compute_static_findings(snapshot: RevisionSnapshot) -> list[StaticFinding]:
    """Compute every V1 static finding from an immutable revision snapshot.

    The order is deterministic and independent of dictionary iteration: graph
    findings follow node ID, artifact findings follow their IDs, and probe
    findings follow probe order then ID.
    """

    findings: list[StaticFinding] = []
    findings.extend(_orphan_node_findings(snapshot.graph_document))
    findings.extend(
        _unlinked_api_findings(
            snapshot.artifacts.functional_requirements,
            snapshot.artifacts.api_operations,
        )
    )
    findings.extend(
        _nfr_without_numeric_target_findings(
            snapshot.artifacts.non_functional_requirements
        )
    )
    findings.extend(
        _unanswered_probe_findings(
            snapshot.deep_dive_probes, snapshot.deep_dive_turns
        )
    )
    return findings


def _orphan_node_findings(document: GraphDocument) -> list[StaticFinding]:
    entry_ids = [node.id for node in document.nodes if node.role in _ENTRY_ROLES]
    if not entry_ids:
        # No entry node: the check does not run rather than flagging every node.
        return []

    adjacency: dict[str, list[str]] = defaultdict(list)
    for edge in document.edges:
        adjacency[edge.source_node_id].append(edge.target_node_id)

    reachable: set[str] = set()
    queue: deque[str] = deque(entry_ids)
    while queue:
        node_id = queue.popleft()
        if node_id in reachable:
            continue
        reachable.add(node_id)
        queue.extend(adjacency.get(node_id, []))

    findings: list[StaticFinding] = []
    for node in sorted(document.nodes, key=lambda item: item.id):
        if node.id in reachable:
            continue
        findings.append(
            StaticFinding(
                finding_id=f"{KIND_ORPHAN_NODE}:{node.id}",
                kind=KIND_ORPHAN_NODE,
                artifact_refs=[
                    ArtifactRef(
                        artifact_type=ArtifactType.GRAPH_NODE,
                        artifact_id=node.id,
                    )
                ],
                fact_text=(
                    f"node `{node.id}` is not reachable from any client or "
                    "external system along directed edges"
                ),
            )
        )
    return findings


def _unlinked_api_findings(
    requirements: Iterable[FunctionalRequirement],
    operations: Iterable[ApiOperation],
) -> list[StaticFinding]:
    supported: set[str] = set()
    for operation in operations:
        supported.update(operation.supports_requirement_ids or ())

    findings: list[StaticFinding] = []
    for requirement in sorted(requirements, key=lambda item: item.id):
        if requirement.priority.value != "P0" or requirement.id in supported:
            continue
        findings.append(
            StaticFinding(
                finding_id=f"{KIND_UNLINKED_API}:{requirement.id}",
                kind=KIND_UNLINKED_API,
                artifact_refs=[
                    ArtifactRef(
                        artifact_type=ArtifactType.REQUIREMENT,
                        artifact_id=requirement.id,
                    )
                ],
                fact_text=(
                    f"{requirement.id} is not listed as supported by any API operation."
                ),
            )
        )
    return findings


def _nfr_without_numeric_target_findings(
    requirements: Iterable[NonFunctionalRequirement],
) -> list[StaticFinding]:
    findings: list[StaticFinding] = []
    for requirement in sorted(requirements, key=lambda item: item.id):
        if has_numeric_target(requirement):
            continue
        findings.append(
            StaticFinding(
                finding_id=f"{KIND_NFR_WITHOUT_NUMERIC_TARGET}:{requirement.id}",
                kind=KIND_NFR_WITHOUT_NUMERIC_TARGET,
                artifact_refs=[
                    ArtifactRef(
                        artifact_type=ArtifactType.NFR,
                        artifact_id=requirement.id,
                    )
                ],
                fact_text=(
                    f"{requirement.id} has no digit in its text "
                    "and no structured threshold."
                ),
            )
        )
    return findings


def has_numeric_target(requirement: NonFunctionalRequirement) -> bool:
    """Presence of a numeric target, not recovery of a structured value.

    A structured ``threshold`` is authoritative when the candidate supplied one
    (non-null and non-empty). Otherwise a numeric token in the candidate's own
    wording is the presence signal; the check never rewrites or reinterprets the
    text. The distinction is recorded in ``docs/contracts.md``.
    """

    if requirement.threshold is not None and requirement.threshold.strip():
        return True
    return _HAS_DIGIT.search(requirement.text) is not None


def _unanswered_probe_findings(
    probes: Iterable[DeepDiveProbe],
    turns: Iterable[DeepDiveTurn],
) -> list[StaticFinding]:
    answered = {
        turn.probe_id for turn in turns if turn.role is TurnRole.CANDIDATE
    }
    findings: list[StaticFinding] = []
    for probe in sorted(probes, key=lambda item: (item.order, item.probe_id)):
        if probe.status is not ProbeStatus.ACTIVE or probe.probe_id in answered:
            continue
        findings.append(
            StaticFinding(
                finding_id=f"{KIND_UNANSWERED_PROBE}:{probe.probe_id}",
                kind=KIND_UNANSWERED_PROBE,
                artifact_refs=[
                    ArtifactRef(
                        artifact_type=ArtifactType.DEEP_DIVE_PROBE,
                        artifact_id=probe.probe_id,
                    )
                ],
                fact_text=(
                    f"Probe {probe.order} has no candidate response in this revision."
                ),
            )
        )
    return findings


#: Backwards-compatible private alias; the Phase 1 gate imports the public name.
_has_numeric_target = has_numeric_target

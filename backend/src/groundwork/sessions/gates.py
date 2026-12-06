"""Phase 1 and Phase 2 completeness gates (spec §4, §5.1).

Gates communicate completeness, not design quality. They are deterministic and
operate only on the frozen artifact contracts. The numeric-target rule is the
single lexical presence test from spec §10.7.1, shared with the static finding.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from groundwork.contracts import (
    ArtifactRef,
    ArtifactType,
    GraphDocument,
    SnapshotArtifacts,
)
from groundwork.contracts.artifacts import ApiInterfaceType, ApiOperation
from groundwork.evaluation.static_findings import has_numeric_target
from groundwork.graph.service import gate_errors


class GateIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    artifact_refs: list[ArtifactRef] = Field(default_factory=list)


class GateResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phase: int
    passed: bool
    issues: list[GateIssue] = Field(default_factory=list)


class GateSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phase_1: GateResult
    phase_2: GateResult
    phase_3: GateResult


def _requirement_ref(requirement_id: str) -> ArtifactRef:
    return ArtifactRef(
        artifact_type=ArtifactType.REQUIREMENT, artifact_id=requirement_id
    )


def _nfr_ref(nfr_id: str) -> ArtifactRef:
    return ArtifactRef(artifact_type=ArtifactType.NFR, artifact_id=nfr_id)


def phase_1_gate(artifacts: SnapshotArtifacts) -> GateResult:
    issues: list[GateIssue] = []

    if len(artifacts.functional_requirements) < 2:
        issues.append(
            GateIssue(
                code="phase_1.functional_requirements",
                message="Add at least two functional requirements.",
                artifact_refs=[
                    _requirement_ref(requirement.id)
                    for requirement in artifacts.functional_requirements
                ],
            )
        )

    if not any(
        has_numeric_target(requirement)
        for requirement in artifacts.non_functional_requirements
    ):
        if artifacts.non_functional_requirements:
            message = (
                "Record a numeric target: write a number in an NFR's text, or set "
                "its structured target."
            )
            issues.append(
                GateIssue(
                    code="phase_1.numeric_nfr_target",
                    message=message,
                    artifact_refs=[
                        _nfr_ref(requirement.id)
                        for requirement in artifacts.non_functional_requirements
                    ],
                )
            )
        else:
            issues.append(
                GateIssue(
                    code="phase_1.numeric_nfr_target",
                    message=(
                        "Add at least one NFR and record a numeric target: write a "
                        "number in its text, or set its structured target."
                    ),
                )
            )

    return GateResult(phase=1, passed=not issues, issues=issues)


def _api_has_minimum_fields(operation: ApiOperation) -> bool:
    # The frozen contract already requires an interface type and a path/name.
    # REST additionally needs an HTTP method to identify the operation.
    if operation.interface_type is ApiInterfaceType.REST:
        return bool(operation.method and operation.method.strip())
    return True


def phase_2_gate(artifacts: SnapshotArtifacts) -> GateResult:
    issues: list[GateIssue] = []

    if not artifacts.entities:
        issues.append(
            GateIssue(
                code="phase_2.entities",
                message="Add at least one core entity with a name.",
            )
        )

    api_issues: list[ArtifactRef] = []
    valid_operations = 0
    for operation in artifacts.api_operations:
        if _api_has_minimum_fields(operation):
            valid_operations += 1
        else:
            api_issues.append(
                ArtifactRef(
                    artifact_type=ArtifactType.API_OPERATION,
                    artifact_id=operation.id,
                )
            )

    if valid_operations == 0:
        issues.append(
            GateIssue(
                code="phase_2.api_operation",
                message=(
                    "Add at least one API/interface operation with a path or "
                    "operation name; a REST operation also needs an HTTP method."
                ),
                artifact_refs=api_issues,
            )
        )
    elif api_issues:
        issues.append(
            GateIssue(
                code="phase_2.api_operation_fields",
                message="Add an HTTP method to each REST operation.",
                artifact_refs=api_issues,
            )
        )

    return GateResult(phase=2, passed=not issues, issues=issues)


def phase_3_gate(document: GraphDocument) -> GateResult:
    """Report whether the architecture draft meets the Phase 3 minimum.

    The gate is deterministic and structural only (spec §4, §8.3): it never
    judges architecture quality and never requires a reference topology. The
    messages are neutral facts, not verdicts.
    """

    issues = [
        GateIssue(code=error.code, message=error.message)
        for error in gate_errors(document)
    ]
    return GateResult(phase=3, passed=not issues, issues=issues)


def evaluate_gates(
    artifacts: SnapshotArtifacts, graph_document: GraphDocument | None = None
) -> GateSummary:
    document = graph_document or GraphDocument()
    return GateSummary(
        phase_1=phase_1_gate(artifacts),
        phase_2=phase_2_gate(artifacts),
        phase_3=phase_3_gate(document),
    )


def unlocked_phase(gates: GateSummary) -> int:
    """The furthest phase the current artifacts permit navigating to.

    Phase 1 is always available. Phase 2 needs the Phase 1 gate; Phase 3 needs
    both earlier gates. Phase 4 requires an explicit submitted revision and is
    not unlocked by artifacts alone in this milestone.
    """

    if not gates.phase_1.passed:
        return 1
    if not gates.phase_2.passed:
        return 2
    return 3

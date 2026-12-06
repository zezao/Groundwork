"""Cross-artifact validity checks applied before a save is persisted.

Structural validity lives in the frozen contracts; these checks cover the
references between artifacts, which no single frozen model can validate. A save
with dangling references is rejected rather than stored, so every persisted
``supports_requirement_ids`` or relationship target resolves.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from groundwork.contracts import ArtifactRef, ArtifactType, SnapshotArtifacts


class ArtifactValidationIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    artifact_refs: list[ArtifactRef] = Field(default_factory=list)


class ArtifactValidationError(ValueError):
    def __init__(self, issues: list[ArtifactValidationIssue]) -> None:
        self.issues = issues
        super().__init__("; ".join(issue.message for issue in issues))


def _duplicate_ids(items: Sequence[object], attribute: str = "id") -> list[str]:
    seen: set[str] = set()
    duplicated: list[str] = []
    for item in items:
        value = getattr(item, attribute)
        if value in seen and value not in duplicated:
            duplicated.append(value)
        seen.add(value)
    return duplicated


def _requirement_ref(requirement_id: str) -> ArtifactRef:
    return ArtifactRef(artifact_type=ArtifactType.REQUIREMENT, artifact_id=requirement_id)


def _entity_ref(entity_id: str) -> ArtifactRef:
    return ArtifactRef(artifact_type=ArtifactType.ENTITY, artifact_id=entity_id)


def _api_ref(operation_id: str) -> ArtifactRef:
    return ArtifactRef(
        artifact_type=ArtifactType.API_OPERATION, artifact_id=operation_id
    )


def _data_flow_ref(step_id: str) -> ArtifactRef:
    return ArtifactRef(
        artifact_type=ArtifactType.DATA_FLOW_STEP, artifact_id=step_id
    )


def validate_artifacts(artifacts: SnapshotArtifacts) -> None:
    issues: list[ArtifactValidationIssue] = []

    lists = (
        ("functional requirement", artifacts.functional_requirements),
        ("non-functional requirement", artifacts.non_functional_requirements),
        ("assumption", artifacts.assumptions),
        ("estimate", artifacts.estimates),
        ("entity", artifacts.entities),
        ("API operation", artifacts.api_operations),
    )
    for label, items in lists:
        for duplicate in _duplicate_ids(items):
            issues.append(
                ArtifactValidationIssue(
                    code="artifacts.duplicate_id",
                    message=f"duplicate {label} id {duplicate!r}",
                )
            )

    if artifacts.data_flow is not None:
        for duplicate in _duplicate_ids(artifacts.data_flow.steps):
            issues.append(
                ArtifactValidationIssue(
                    code="artifacts.duplicate_data_flow_step_id",
                    message=f"duplicate data-flow step id {duplicate!r}",
                    artifact_refs=[_data_flow_ref(duplicate)],
                )
            )

    requirement_ids = {item.id for item in artifacts.functional_requirements}
    for operation in artifacts.api_operations:
        for requirement_id in operation.supports_requirement_ids or []:
            if requirement_id not in requirement_ids:
                issues.append(
                    ArtifactValidationIssue(
                        code="artifacts.unknown_supported_requirement",
                        message=(
                            f"API operation {operation.id!r} references unknown "
                            f"functional requirement {requirement_id!r}"
                        ),
                        artifact_refs=[_api_ref(operation.id)],
                    )
                )

    entity_ids = {item.id for item in artifacts.entities}
    for entity in artifacts.entities:
        for relationship in entity.relationships:
            if relationship.target_entity_id not in entity_ids:
                issues.append(
                    ArtifactValidationIssue(
                        code="artifacts.unknown_relationship_target",
                        message=(
                            f"entity {entity.id!r} references unknown target entity "
                            f"{relationship.target_entity_id!r}"
                        ),
                        artifact_refs=[_entity_ref(entity.id)],
                    )
                )

    if issues:
        raise ArtifactValidationError(issues)

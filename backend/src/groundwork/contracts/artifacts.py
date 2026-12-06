"""Artifact contracts for Phases 1 and 2 (spec §4, §8.5, §9).

The schemas here describe what a candidate records. They intentionally keep
candidate-entered dimensions separate; nothing is overloaded into one ``text``
or ``type`` field. Fields that the walkthrough does not supply are optional
rather than absent from the model, so the same shape represents a minimal and a
detailed attempt without special cases.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field, model_validator

from .base import (
    MAX_ANNOTATIONS,
    MAX_LIST_ITEMS,
    Annotation,
    ContractModel,
    Identifier,
    ShortText,
    Text,
)


class Priority(StrEnum):
    """Functional-requirement priority.

    V1 records P0 (must-have), P1 (should-have), and P2 (could-have). The spec
    requires a priority but does not enumerate the scale; this is the chosen
    convention and is flagged as a spec gap in ``docs/contracts.md``.
    """

    P0 = "P0"
    P1 = "P1"
    P2 = "P2"


class FunctionalRequirement(ContractModel):
    id: Identifier
    priority: Priority
    text: Text


class NonFunctionalRequirement(ContractModel):
    """An NFR, with optional structured target fields.

    ``metric``/``threshold``/``unit``/``scope`` are populated only when the
    candidate structures them. ``text`` is always the candidate's own wording,
    so the projection and the static checks never depend on parsing prose.
    """

    id: Identifier
    text: Text
    metric: ShortText | None = None
    threshold: ShortText | None = None
    unit: ShortText | None = None
    scope: ShortText | None = None


class Assumption(ContractModel):
    id: Identifier
    text: Text


class Estimate(ContractModel):
    id: Identifier
    text: Text
    calculation: Text | None = None
    implication: Text | None = None


class EntityField(ContractModel):
    name: ShortText
    type: ShortText
    nullable: bool = False
    constraints: list[Annotation] = Field(default_factory=list, max_length=MAX_ANNOTATIONS)


class EntityRelationship(ContractModel):
    target_entity_id: Identifier
    cardinality: ShortText
    description: Text | None = None


class Entity(ContractModel):
    id: Identifier
    name: ShortText
    purpose: Text | None = None
    fields: list[EntityField] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    keys: list[Identifier] = Field(default_factory=list, max_length=MAX_ANNOTATIONS)
    relationships: list[EntityRelationship] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
    lifecycle_notes: Text | None = None


class ApiInterfaceType(StrEnum):
    REST = "rest"
    GRAPHQL = "graphql"
    GRPC = "grpc"
    WEBSOCKET = "websocket"
    SSE = "sse"
    CUSTOM = "custom"


class ApiOperation(ContractModel):
    """One interface operation.

    ``supports_requirement_ids`` is optional at entry because the field is what
    the ``requirements.unlinked_api`` static finding reads (spec §10.7.1). An
    explicit ``None`` means "not recorded"; an empty list means "recorded as
    supporting nothing" and is treated the same by the finding.
    """

    id: Identifier
    interface_type: ApiInterfaceType
    custom_interface_type: ShortText | None = None
    method: ShortText | None = None
    path_or_name: ShortText
    purpose: Text | None = None
    supports_requirement_ids: list[Identifier] | None = None
    request: Text | None = None
    response: Text | None = None
    auth: Text | None = None
    idempotency: Text | None = None
    error_semantics: Text | None = None
    consistency: Text | None = None
    pagination: Text | None = None
    ordering: Text | None = None

    @model_validator(mode="after")
    def _custom_interface_name(self) -> ApiOperation:
        if self.interface_type is ApiInterfaceType.CUSTOM:
            if not self.custom_interface_type:
                raise ValueError("custom_interface_type is required for a custom interface")
        elif self.custom_interface_type is not None:
            raise ValueError("custom_interface_type must be null for a known interface type")
        return self


class DataFlowStep(ContractModel):
    id: Identifier
    description: Text


class DataFlow(ContractModel):
    steps: list[DataFlowStep] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)

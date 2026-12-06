"""Immutable revision snapshot payload and record metadata (spec §8.3, §9).

The snapshot payload holds candidate content, the canonical graph and layout,
Deep Dive history, clarifications, and the five version references that are
hash inputs. It deliberately holds no timestamps of its own and no projection
versions: projection versions are recorded on the revision *record* so a change
in how content is serialized never becomes a hash input (spec §8.3).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from .artifacts import (
    ApiOperation,
    Assumption,
    DataFlow,
    Entity,
    Estimate,
    FunctionalRequirement,
    NonFunctionalRequirement,
)
from .base import (
    MAX_LIST_ITEMS,
    ContractModel,
    Identifier,
    Sha256Hex,
    ShortText,
)
from .graph import GraphDocument, GraphLayout
from .probes import DeepDiveProbe, DeepDiveTurn
from .projection import ClarificationExchange
from .version import (
    DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION,
    EXCERPT_NORMALIZATION_VERSION,
    GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION,
    REVISION_SNAPSHOT_SCHEMA_VERSION,
)


class ProblemRef(ContractModel):
    id: Identifier
    version: ShortText


class KnowledgeProfileRef(ContractModel):
    id: Identifier
    version: ShortText


class RubricRef(ContractModel):
    id: Identifier
    version: ShortText


class InterviewerProfileRef(ContractModel):
    id: Identifier
    version: ShortText


class RevisionVersionRefs(ContractModel):
    """The five version references that are hash inputs (spec §8.3)."""

    problem: ProblemRef
    knowledge_profile: KnowledgeProfileRef
    rubric: RubricRef
    interviewer_profile: InterviewerProfileRef
    graph_schema_version: int


class SnapshotArtifacts(ContractModel):
    functional_requirements: list[FunctionalRequirement] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
    non_functional_requirements: list[NonFunctionalRequirement] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
    assumptions: list[Assumption] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    estimates: list[Estimate] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    entities: list[Entity] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    api_operations: list[ApiOperation] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    data_flow: DataFlow | None = None


class RevisionSnapshot(ContractModel):
    schema_version: int = REVISION_SNAPSHOT_SCHEMA_VERSION
    versions: RevisionVersionRefs
    artifacts: SnapshotArtifacts = Field(default_factory=SnapshotArtifacts)
    graph_document: GraphDocument
    graph_layout: GraphLayout = Field(default_factory=GraphLayout)
    clarifications: list[ClarificationExchange] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
    deep_dive_probes: list[DeepDiveProbe] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    deep_dive_turns: list[DeepDiveTurn] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)

    @model_validator(mode="after")
    def _graph_version_matches(self) -> RevisionSnapshot:
        if self.versions.graph_schema_version != self.graph_document.schema_version:
            raise ValueError(
                "versions.graph_schema_version must match graph_document.schema_version"
            )
        return self


class RevisionRecord(ContractModel):
    """Metadata stored alongside a revision.

    ``content_hash`` and ``semantic_content_hash`` are computed over the
    snapshot payload by ``groundwork.contracts.hashing``. The projection
    versions and excerpt-normalization version are recorded here for audit and
    are not hash inputs.
    """

    revision_id: Identifier
    session_id: Identifier
    revision_number: int = Field(ge=1)
    content_hash: Sha256Hex
    semantic_content_hash: Sha256Hex
    versions: RevisionVersionRefs
    graph_context_projection_schema_version: int = GRAPH_CONTEXT_PROJECTION_SCHEMA_VERSION
    design_context_projection_schema_version: int = DESIGN_CONTEXT_PROJECTION_SCHEMA_VERSION
    excerpt_normalization_version: int = EXCERPT_NORMALIZATION_VERSION
    design_context_fingerprint: Sha256Hex
    created_at: datetime

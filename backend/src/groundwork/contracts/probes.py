"""Deep Dive probe and turn contracts (spec §4, §8.1, §9, §10.4–§10.5).

Two kinds of shape live here:

* model-output shapes (``ProbeGenerationResult``, ``FollowUpResult``) are
  untrusted and strictly validated before persistence; and
* persisted records (``DeepDiveProbe``, ``DeepDiveTurn``) retain versions,
  context snapshots, and timestamps that the projection deliberately drops.

An interviewer message is never candidate evidence; ``TurnRole`` is preserved
everywhere so the judge and the backend can keep them apart.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import Field, model_validator

from .base import (
    MAX_LIST_ITEMS,
    ContractModel,
    Identifier,
    Sha256Hex,
    ShortText,
    Text,
)
from .graph import NodeRole
from .projection import DesignContextProjection, TurnRole
from .references import ArtifactRef
from .version import DEEP_DIVE_PROBE_SCHEMA_VERSION, DEEP_DIVE_TURN_SCHEMA_VERSION


class ProbeStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class TurnOperation(StrEnum):
    PRIMARY_PROBE = "primary_probe"
    FOLLOW_UP = "follow_up"
    CANDIDATE_RESPONSE = "candidate_response"
    SKIP = "skip"
    FINISH = "finish"


class ProbeGenerationResult(ContractModel):
    """What the interviewer model may return for a new primary probe.

    ``category``, ``rationale``, and ``followup_focus`` are additive fields from
    spec §10.4. They are optional so a provider that omits them is still
    representable and the persisted probe can fall back to profile data.
    """

    concern_id: Identifier
    category: ShortText | None = None
    title: ShortText
    question_text: Text
    rationale: Text | None = None
    references: list[ArtifactRef] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    stress_scenario_id: Identifier | None = None
    asserted_absent_roles: list[NodeRole] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )
    followup_focus: list[ShortText] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )


class FollowUpResult(ContractModel):
    """What the interviewer model may return for a follow-up or a close.

    ``question_text`` is required when asking a follow-up and may be omitted when
    closing the probe; a closing action carries no candidate-facing message
    (spec §10.5).
    """

    question_text: Text | None = None
    close_probe: bool = False
    references: list[ArtifactRef] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    asserted_absent_roles: list[NodeRole] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )

    @model_validator(mode="after")
    def _question_required_unless_closing(self) -> FollowUpResult:
        if not self.close_probe and not (self.question_text or "").strip():
            raise ValueError("question_text is required unless close_probe is true")
        return self



class ProbeContextSnapshot(ContractModel):
    """The design as it stood when a probe was generated.

    The full projection is retained because it is already deterministic and
    typed; a deterministic compaction may be applied before storage, and it
    never rewrites candidate text (spec §8.5 rule 6).
    """

    schema_version: int = DEEP_DIVE_PROBE_SCHEMA_VERSION
    design_context_schema_version: int
    design_context: DesignContextProjection
    fingerprint: Sha256Hex


class ProbeVersionMetadata(ContractModel):
    problem_id: Identifier
    problem_version: ShortText
    knowledge_profile_id: Identifier
    knowledge_profile_version: ShortText
    interviewer_profile_id: Identifier
    interviewer_profile_version: ShortText
    prompt_template_version: ShortText
    provider: ShortText
    model: ShortText
    gateway_capability_tier: ShortText
    graph_schema_version: int
    graph_context_projection_schema_version: int
    design_context_projection_schema_version: int
    excerpt_normalization_version: int


class DeepDiveProbe(ContractModel):
    schema_version: int = DEEP_DIVE_PROBE_SCHEMA_VERSION
    probe_id: Identifier
    session_id: Identifier
    order: int = Field(ge=1)
    concern_id: Identifier
    topic: ShortText
    category: ShortText
    title: ShortText
    question_text: Text
    #: Internal selection metadata. Never displayed as a grade and never part
    #: of the DesignContextProjection or GraphContextProjection.
    rationale: Text | None = None
    references: list[ArtifactRef] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    stress_scenario_id: Identifier | None = None
    context_snapshot: ProbeContextSnapshot
    versions: ProbeVersionMetadata
    status: ProbeStatus = ProbeStatus.ACTIVE
    follow_up_count: int = Field(default=0, ge=0)
    created_at: datetime
    updated_at: datetime


class DeepDiveTurn(ContractModel):
    schema_version: int = DEEP_DIVE_TURN_SCHEMA_VERSION
    turn_id: Identifier
    probe_id: Identifier
    session_id: Identifier
    sequence: int = Field(ge=1)
    role: TurnRole
    content: Text
    created_at: datetime
    operation: TurnOperation
    artifact_refs: list[ArtifactRef] = Field(default_factory=list, max_length=MAX_LIST_ITEMS)
    provider: ShortText | None = None
    model: ShortText | None = None
    prompt_template_version: ShortText | None = None

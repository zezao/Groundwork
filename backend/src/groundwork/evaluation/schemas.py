"""HTTP schemas for submission review, revisions, and the scorecard (spec §4, §9).

The scorecard deliberately carries criteria, per-dimension counts, static
findings, and the evaluator identity/label. It never carries a numerical
aggregate score (spec §4: an aggregate score is out of scope for V1).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from groundwork.catalog.profile import ReferenceSolution
from groundwork.contracts import (
    ArtifactRef,
    CriterionStatus,
    RevisionSnapshot,
    StaticFinding,
)


class EvaluatorInfo(BaseModel):
    """Who produced the evaluation, and whether that is trustworthy.

    A mocked evaluation is never ``verified``. The explicit label is part of the
    contract so the UI cannot accidentally present a mock as a real model.
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["mock", "model"]
    label: str
    provider: str
    model: str
    capability_tier: str
    calibration_status: Literal["verified", "unverified"]
    verified: bool
    is_mock: bool
    notice: str


class SubmissionArtifactSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    title: str
    status: Literal["included", "skipped", "incomplete"]
    count: int = Field(ge=0)
    detail: str


class SubmissionDisclosure(BaseModel):
    """What happens when the candidate confirms, in plain terms."""

    model_config = ConfigDict(extra="forbid")

    external_request: bool
    provider_host: str | None = None


class SubmissionReviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    problem_id: str
    title: str
    #: The draft save counter, used for optimistic concurrency.
    current_revision: int = Field(ge=0)
    #: The monotonic immutable revision number a confirmed submission creates.
    next_revision: int = Field(ge=1)
    current_semantic_content_hash: str
    artifact_sections: list[SubmissionArtifactSection]
    deep_dive_status: str
    deep_dive_detail: str
    missing_or_partial: list[str]
    can_submit: bool
    confirmation_required: bool
    evaluator: EvaluatorInfo
    disclosure: SubmissionDisclosure


class CreateRevisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: Explicit confirmation. A revision is never created without it.
    confirmed: bool = False
    expected_revision: int | None = Field(default=None, ge=0)


class RevisionSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision_id: str
    session_id: str
    revision_number: int = Field(ge=1)
    content_hash: str
    semantic_content_hash: str
    created_at: datetime
    evaluation_id: str | None = None
    evaluation_status: str | None = None
    stale: bool = False


class RevisionDetail(RevisionSummary):
    snapshot: RevisionSnapshot


class ScorecardEvidence(BaseModel):
    """An anchored citation with the revision's own display text.

    ``display_text`` is always resolved from the immutable revision, never the
    model's excerpt (spec §10.10). The raw ``excerpt`` is retained for audit.
    """

    model_config = ConfigDict(extra="forbid")

    reference: ArtifactRef
    excerpt: str | None = None
    display_text: str


class ScorecardCriterion(BaseModel):
    """A criterion result plus the rubric dimension it belongs to.

    The dimension comes from the pinned rubric metadata; criterion guidance and
    status expectations are never exposed (spec §10.10).
    """

    model_config = ConfigDict(extra="forbid")

    criterion_id: str
    dimension: str
    status: CriterionStatus
    rationale: str
    evidence: list[ScorecardEvidence]
    strengths: list[str]
    gaps: list[str]
    improvements: list[str]


class DimensionSummary(BaseModel):
    """Counts, not a score. Dimensions are the three §4 top-level dimensions."""

    model_config = ConfigDict(extra="forbid")

    dimension: str
    criteria_count: int = Field(ge=0)
    pass_count: int = Field(ge=0)
    partial_count: int = Field(ge=0)
    fail_count: int = Field(ge=0)


class ScorecardResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evaluation_id: str
    revision_id: str
    revision_number: int = Field(ge=1)
    evaluation_status: str
    stale: bool
    current_revision: int = Field(ge=0)
    evaluated_semantic_content_hash: str
    current_semantic_content_hash: str
    evaluator: EvaluatorInfo
    check_kind_set_version: str
    criteria: list[ScorecardCriterion]
    dimensions: list[DimensionSummary]
    static_findings: list[StaticFinding]
    reference_solution_unlocked: bool
    reference_solution: ReferenceSolution | None = None
    created_at: datetime
    completed_at: datetime | None = None

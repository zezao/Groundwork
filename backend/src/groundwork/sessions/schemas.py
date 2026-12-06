"""HTTP request and response schemas for session lifecycle and Phases 1-2."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from groundwork.contracts import (
    GraphDocument,
    GraphLayout,
    InterviewerProfileRef,
    KnowledgeProfileRef,
    ProblemRef,
    RubricRef,
    SnapshotArtifacts,
)
from groundwork.contracts.base import Identifier

from .gates import GateSummary


class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    problem_id: Identifier = "url-shortener"


class SaveArtifactsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifacts: SnapshotArtifacts
    expected_revision: int | None = Field(default=None, ge=0)


class SaveGraphRequest(BaseModel):
    """A canonical graph draft and its separately stored layout.

    ``document`` is the semantic graph; ``layout`` is presentation only. Both
    use the frozen contracts, so raw React Flow objects never reach this
    boundary.
    """

    model_config = ConfigDict(extra="forbid")

    document: GraphDocument
    layout: GraphLayout
    expected_revision: int | None = Field(default=None, ge=0)


class PhaseUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phase: int = Field(ge=1, le=4)
    expected_revision: int | None = Field(default=None, ge=0)


class SessionVersions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    problem: ProblemRef
    knowledge_profile: KnowledgeProfileRef
    rubric: RubricRef
    interviewer_profile: InterviewerProfileRef


class SessionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    problem_id: str
    current_phase: int
    unlocked_phase: int
    revision: int
    versions: SessionVersions
    artifacts: SnapshotArtifacts
    graph_document: GraphDocument
    graph_layout: GraphLayout
    content_hash: str
    semantic_content_hash: str
    gates: GateSummary
    created_at: datetime
    updated_at: datetime


class SessionSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    problem_id: str
    title: str
    difficulty: str
    current_phase: int
    unlocked_phase: int
    revision: int
    created_at: datetime
    updated_at: datetime

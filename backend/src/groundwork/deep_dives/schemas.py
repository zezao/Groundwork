"""HTTP request and response schemas for Deep Dive orchestration (spec §5.6, §8.2).

These are candidate-facing shapes. They expose the persisted question, status,
and conversation, and deliberately omit the internal probe rationale, the context
snapshot/fingerprint, and the raw projection. ``is_hypothetical`` is derived from
the persisted ``stress_scenario_id``, never from question wording (§10.10).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from groundwork.contracts import ArtifactRef, ProbeStatus, TurnOperation, TurnRole

MAX_CANDIDATE_RESPONSE_LENGTH = 20_000


class SubmitTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    probe_id: str = Field(min_length=1, max_length=64)
    content: str = Field(min_length=1, max_length=MAX_CANDIDATE_RESPONSE_LENGTH)


class ProbeView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    probe_id: str
    order: int = Field(ge=1)
    concern_id: str
    topic: str
    category: str
    title: str
    question_text: str
    references: list[ArtifactRef]
    stress_scenario_id: str | None
    is_hypothetical: bool
    status: ProbeStatus
    follow_up_count: int = Field(ge=0)
    remaining_follow_ups: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class TurnView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turn_id: str
    probe_id: str
    sequence: int = Field(ge=1)
    role: TurnRole
    content: str
    operation: TurnOperation
    artifact_refs: list[ArtifactRef]
    created_at: datetime


class DeepDiveStateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    status: str
    revision: int = Field(ge=0)
    interviewer_profile_id: str
    interviewer_profile_version: str
    max_primary_probes: int = Field(ge=1)
    max_follow_ups_per_probe: int = Field(ge=0)
    primary_probes_used: int = Field(ge=0)
    remaining_primary_probes: int = Field(ge=0)
    active_probe_id: str | None
    probes: list[ProbeView]
    turns: list[TurnView]


class ProbeDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    probe: ProbeView
    turns: list[TurnView]

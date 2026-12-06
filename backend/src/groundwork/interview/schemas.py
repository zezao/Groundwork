"""HTTP request and response schemas for Phase 1 clarification (spec §4, §8.2)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

MAX_QUESTION_LENGTH = 2_000


class ClarificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)


class ClarificationAnswerResponse(BaseModel):
    """One persisted clarification exchange plus the remaining question budget."""

    model_config = ConfigDict(extra="forbid")

    id: str
    session_id: str
    sequence: int = Field(ge=1)
    question: str
    answer: str
    supporting_fact_ids: list[str]
    grounded: bool
    provider: str
    model: str
    capability_tier: str
    created_at: datetime
    remaining_questions: int = Field(ge=0)


class ClarificationHistoryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clarifications: list[ClarificationAnswerResponse]
    max_questions: int = Field(ge=1)
    remaining_questions: int = Field(ge=0)

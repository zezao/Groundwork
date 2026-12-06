"""Clarification model-output contract (spec §4 Phase 1, §10.2).

The clarification operation is the only interviewer operation in Phase 1. Its
model output is untrusted: the backend resolves ``supporting_fact_ids`` against
the answerable fact set and replaces the answer with the standard "not
specified" fallback when the answer is unsupported or fails a tier-1/tier-2
check.

The contract lives in the frozen contract package so the gateway and the
``interview`` domain module share one shape. It carries no persisted metadata;
the session's clarification history is an application record.
"""

from __future__ import annotations

from pydantic import Field

from .base import MAX_LIST_ITEMS, ContractModel, Identifier, Text


class ClarificationAnswerResult(ContractModel):
    """What the clarification model may return (spec §10.2).

    ``supporting_fact_ids`` is empty when the model answers the standard "not
    specified" fallback. The backend still validates every identifier against
    the problem's declared answerable facts; the gateway only guarantees the
    shape.
    """

    answer: Text
    supporting_fact_ids: list[Identifier] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )

"""Named gateway operations and their validated result models (spec §10.1).

Three result models are the frozen contracts from the contract package
(``ProbeGenerationResult``, ``FollowUpResult``, ``JudgeOutput``). The
clarification result is declared here provisionally because the contract
package does not yet own it; the Phase 1 clarification slice should move it
into ``groundwork.contracts`` before the V1 API contract is frozen.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from groundwork.contracts import ContractModel
from groundwork.contracts.base import MAX_LIST_ITEMS, Identifier, Text


class OperationName(StrEnum):
    ANSWER_CLARIFICATION = "answer_clarification"
    GENERATE_DEEP_DIVE_PROBE = "generate_deep_dive_probe"
    CONTINUE_DEEP_DIVE = "continue_deep_dive"
    EVALUATE_REVISION = "evaluate_revision"


class ClarificationAnswerResult(ContractModel):
    """What the clarification model may return (spec §10.2).

    The backend still validates ``supporting_fact_ids`` against the problem's
    declared facts and applies the safe fallback; the gateway only guarantees
    that the shape is valid.
    """

    answer: Text
    supporting_fact_ids: list[Identifier] = Field(
        default_factory=list, max_length=MAX_LIST_ITEMS
    )

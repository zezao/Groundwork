"""Named gateway operations (spec §10.1).

The result models are the frozen contracts from the contract package
(``ClarificationAnswerResult``, ``ProbeGenerationResult``, ``FollowUpResult``,
``JudgeOutput``). This module keeps the stable operation names the gateway
dispatches on.
"""

from __future__ import annotations

from enum import StrEnum


class OperationName(StrEnum):
    ANSWER_CLARIFICATION = "answer_clarification"
    GENERATE_DEEP_DIVE_PROBE = "generate_deep_dive_probe"
    CONTINUE_DEEP_DIVE = "continue_deep_dive"
    EVALUATE_REVISION = "evaluate_revision"

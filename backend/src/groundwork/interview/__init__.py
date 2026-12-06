"""Interview module (spec §8, §10.2).

Owns Phase 1 clarification policy, grounded clarification operations, and
question limits. The interviewer never grades (spec §10.6).
"""

from .errors import (
    ClarificationIdempotencyConflictError,
    ClarificationLimitReachedError,
    ClarificationNotConfiguredError,
    ClarificationProfileMismatchError,
    ClarificationProviderError,
    ClarificationSessionNotFoundError,
    InterviewError,
)
from .policy import (
    CLARIFICATION_PROMPT_VERSION,
    NOT_SPECIFIED_TEXT,
    ClarificationProfileView,
    build_profile_view,
)
from .schemas import (
    ClarificationAnswerResponse,
    ClarificationHistoryResponse,
    ClarificationRequest,
)
from .service import InterviewService, load_clarification_exchanges

__all__ = [
    "CLARIFICATION_PROMPT_VERSION",
    "NOT_SPECIFIED_TEXT",
    "ClarificationAnswerResponse",
    "ClarificationHistoryResponse",
    "ClarificationIdempotencyConflictError",
    "ClarificationLimitReachedError",
    "ClarificationNotConfiguredError",
    "ClarificationProfileMismatchError",
    "ClarificationProfileView",
    "ClarificationProviderError",
    "ClarificationRequest",
    "ClarificationSessionNotFoundError",
    "InterviewError",
    "InterviewService",
    "build_profile_view",
    "load_clarification_exchanges",
]

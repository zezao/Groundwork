"""Typed clarification failures with safe, fixed public messages.

Canonical rules: spec §5.7, §10.9, §11. Provider failures are recoverable and
must not roll back saved work. No exception here carries a key, a prompt, or a
raw provider payload.
"""

from __future__ import annotations

from groundwork.llm_gateway import GatewayErrorCategory


class InterviewError(Exception):
    """Base class for recoverable Phase 1 clarification failures."""


class ClarificationSessionNotFoundError(InterviewError):
    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        super().__init__(f"session {session_id!r} does not exist")


class ClarificationLimitReachedError(InterviewError):
    def __init__(self, limit: int) -> None:
        self.limit = limit
        super().__init__(f"the clarification budget of {limit} questions is exhausted")


class ClarificationNotConfiguredError(InterviewError):
    """No usable provider/model/key is configured for the running application."""


class ClarificationProfileMismatchError(InterviewError):
    def __init__(self, problem_id: str) -> None:
        self.problem_id = problem_id
        super().__init__(
            f"the session's pinned problem {problem_id!r} does not match the "
            "bundled catalog version"
        )


class ClarificationProviderError(InterviewError):
    """A sanitized gateway failure, exposed as a recoverable state."""

    def __init__(self, category: GatewayErrorCategory, message: str) -> None:
        self.category = category
        super().__init__(message)


class ClarificationIdempotencyConflictError(InterviewError):
    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(f"idempotency key {key!r} was used for a different request")

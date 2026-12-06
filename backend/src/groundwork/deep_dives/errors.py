"""Typed Deep Dive errors mapped to structured HTTP responses (spec §8.2, §10.9).

Provider and validation failures are recoverable: candidate turns are committed
before the next provider operation, so a retry can continue without losing work.
A validation error exposes only stable rule IDs, never candidate text, prompt
text, or raw provider output.
"""

from __future__ import annotations

from groundwork.llm_gateway import GatewayErrorCategory

from .validation import RuleViolation


class DeepDiveError(Exception):
    """Base class for recoverable Deep Dive failures."""


class DeepDiveSessionNotFoundError(DeepDiveError):
    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        super().__init__(f"session {session_id!r} does not exist")


class DeepDiveProbeNotFoundError(DeepDiveError):
    def __init__(self, probe_id: str) -> None:
        self.probe_id = probe_id
        super().__init__(f"probe {probe_id!r} does not exist in this session")


class DeepDiveNotConfiguredError(DeepDiveError):
    """No active interviewer provider/key is configured."""


class DeepDiveProviderError(DeepDiveError):
    def __init__(self, category: GatewayErrorCategory, public_message: str) -> None:
        self.category = category
        self.public_message = public_message
        super().__init__(public_message)


class DeepDiveValidationError(DeepDiveError):
    """Model output failed tier-1/tier-2 checks after the single repair attempt."""

    def __init__(self, violations: list[RuleViolation], operation: str) -> None:
        self.violations = tuple(violations)
        self.operation = operation
        self.rule_ids = tuple(sorted({violation.rule_id for violation in violations}))
        super().__init__("the interviewer returned output that failed validation")


class DeepDiveInvalidStateError(DeepDiveError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


class DeepDiveBudgetExhaustedError(DeepDiveError):
    def __init__(self, budget: str) -> None:
        self.budget = budget
        super().__init__(f"the {budget} budget is exhausted")


class DeepDiveIdempotencyConflictError(DeepDiveError):
    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(f"idempotency key {key!r} was used for a different request")


class DeepDiveProfileMismatchError(DeepDiveError):
    def __init__(self, profile_id: str) -> None:
        self.profile_id = profile_id
        super().__init__(
            f"the session's pinned problem/interviewer profile {profile_id!r} is "
            "not available in this build"
        )

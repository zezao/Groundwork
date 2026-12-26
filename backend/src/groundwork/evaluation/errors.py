"""Typed submission and evaluation failures (spec §4, §5.4, §9).

Every error carries a stable code the HTTP layer maps to a structured response.
None carries a provider key, a prompt, or candidate content.
"""

from __future__ import annotations

from collections.abc import Iterable

from groundwork.llm_gateway import GatewayErrorCategory


class EvaluationError(Exception):
    """Base class for recoverable submission and evaluation failures."""


class EvaluationSessionNotFoundError(EvaluationError):
    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        super().__init__(f"session {session_id!r} does not exist")


class RevisionNotFoundError(EvaluationError):
    def __init__(self, revision_id: str) -> None:
        self.revision_id = revision_id
        super().__init__(f"revision {revision_id!r} does not exist for this session")


class EvaluationNotFoundError(EvaluationError):
    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        super().__init__(f"session {session_id!r} has no evaluation yet")


class EvaluationNotCompletedError(EvaluationError):
    def __init__(self, evaluation_id: str, status: str) -> None:
        self.evaluation_id = evaluation_id
        self.status = status
        super().__init__(
            f"evaluation {evaluation_id!r} is not completed (status {status!r})"
        )


class EvaluationProfileMismatchError(EvaluationError):
    def __init__(self, problem_id: str) -> None:
        self.problem_id = problem_id
        super().__init__(
            f"the session's pinned problem/profile version {problem_id!r} is not "
            "available in this build"
        )


class ConfirmationRequiredError(EvaluationError):
    def __init__(self) -> None:
        super().__init__(
            "an explicit confirmation is required before a revision is created"
        )


class EvaluationRevisionConflictError(EvaluationError):
    def __init__(self, expected: int, current: int) -> None:
        self.expected = expected
        self.current = current
        super().__init__(
            f"expected revision {expected}, but the current revision is {current}"
        )


class EvaluationIdempotencyConflictError(EvaluationError):
    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(f"idempotency key {key!r} was used for a different request")


class EvaluationNotConfiguredError(EvaluationError):
    """No evaluation provider/model/credential is configured."""


class EvaluationProviderError(EvaluationError):
    """A sanitized provider failure during evaluation (spec §10.9)."""

    def __init__(
        self,
        category: GatewayErrorCategory,
        public_message: str,
        *,
        repair_attempted: bool = False,
    ) -> None:
        self.category = category
        self.public_message = public_message
        self.repair_attempted = repair_attempted
        super().__init__(public_message)


class EvaluationValidationError(EvaluationError):
    """Judge output still failed tier-1 validation after the repair attempt."""

    def __init__(
        self,
        rule_ids: Iterable[str],
        *,
        repair_attempted: bool = False,
    ) -> None:
        self.rule_ids = tuple(sorted(set(rule_ids)))
        self.repair_attempted = repair_attempted
        super().__init__("the judge returned output that failed tier-1 validation")

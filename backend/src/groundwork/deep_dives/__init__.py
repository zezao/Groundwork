"""Deep Dive orchestration module (spec §8.1, §10.3-§10.5).

Owns the bounded, application-controlled state machine, context builder, probe
selection and generation, follow-up orchestration, turn persistence, budgets,
and artifact-reference validation. It is not an autonomous agent runtime.
"""

from .errors import (
    DeepDiveBudgetExhaustedError,
    DeepDiveError,
    DeepDiveIdempotencyConflictError,
    DeepDiveInvalidStateError,
    DeepDiveNotConfiguredError,
    DeepDiveProbeNotFoundError,
    DeepDiveProfileMismatchError,
    DeepDiveProviderError,
    DeepDiveSessionNotFoundError,
    DeepDiveValidationError,
)
from .schemas import (
    DeepDiveStateResponse,
    ProbeDetailResponse,
    ProbeView,
    SubmitTurnRequest,
    TurnView,
)
from .service import (
    DeepDiveService,
    load_persisted_probes,
    load_persisted_turns,
)

__all__ = [
    "DeepDiveBudgetExhaustedError",
    "DeepDiveError",
    "DeepDiveIdempotencyConflictError",
    "DeepDiveInvalidStateError",
    "DeepDiveNotConfiguredError",
    "DeepDiveProfileMismatchError",
    "DeepDiveProbeNotFoundError",
    "DeepDiveProviderError",
    "DeepDiveService",
    "DeepDiveSessionNotFoundError",
    "DeepDiveStateResponse",
    "DeepDiveValidationError",
    "load_persisted_probes",
    "load_persisted_turns",
    "ProbeDetailResponse",
    "ProbeView",
    "SubmitTurnRequest",
    "TurnView",
]

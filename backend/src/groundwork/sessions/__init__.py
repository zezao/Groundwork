"""Session lifecycle module (spec §8, §5).

Owns session creation, navigation state, phase gates, and the mutable artifact
and architecture-draft set. Artifacts and the canonical graph use the frozen
contracts; this module owns persistence, idempotency, and the gates that decide
forward navigation.
"""

from .gates import GateIssue, GateResult, GateSummary, evaluate_gates, unlocked_phase
from .schemas import SessionResponse, SessionSummary

__all__ = [
    "GateIssue",
    "GateResult",
    "GateSummary",
    "SessionResponse",
    "SessionSummary",
    "evaluate_gates",
    "unlocked_phase",
]

"""LLM gateway module (spec §10.1).

Owns named LLM operations, the provider registry, structured-output capability
tiers, pre-parse normalization, parsing and a single repair, timeouts, bounded
retries, and error normalization. Only the transport submodule may import
LiteLLM or a provider SDK; telemetry stays disabled.
"""

from groundwork.contracts import ClarificationAnswerResult

from .errors import GatewayError, GatewayErrorCategory, redact
from .gateway import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    GenerationSettings,
    LLMGateway,
    ModelTarget,
    OperationMetadata,
    OperationResult,
    resolve_generation_settings,
)
from .normalization import NormalizationResult, normalize_payload
from .operations import OperationName
from .registry import (
    CapabilityTier,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
    get_registry,
    load_registry,
)
from .transport import (
    LiteLLMTransport,
    ModelMessage,
    ModelTransport,
    RepairContinuation,
    TransportError,
    TransportRequest,
    TransportResponse,
)

__all__ = [
    "CapabilityTier",
    "ClarificationAnswerResult",
    "DEFAULT_MAX_OUTPUT_TOKENS",
    "GatewayError",
    "GatewayErrorCategory",
    "GenerationSettings",
    "LLMGateway",
    "LiteLLMTransport",
    "ModelMessage",
    "ModelTarget",
    "ModelTransport",
    "NormalizationResult",
    "OperationMetadata",
    "OperationName",
    "OperationResult",
    "ProviderEntry",
    "ProviderModel",
    "ProviderRegistry",
    "RepairContinuation",
    "TransportError",
    "TransportRequest",
    "TransportResponse",
    "get_registry",
    "load_registry",
    "normalize_payload",
    "redact",
    "resolve_generation_settings",
]

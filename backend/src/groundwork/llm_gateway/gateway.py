"""The application-owned LLM gateway (spec §10.1, §10.9).

Domain modules call one of the four named operations and receive a validated
Pydantic object plus the provider/model/tier metadata they must persist. The
gateway never sees product rules: callers supply the messages; the gateway adds
only structural output-format instructions, then owns tier selection, the
transport call, deterministic normalization, one constrained repair, timeouts,
bounded provider retries, and sanitized errors.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from groundwork.contracts import (
    ClarificationAnswerResult,
    FollowUpResult,
    JudgeOutput,
    ProbeGenerationResult,
)

from .errors import GatewayError, GatewayErrorCategory
from .normalization import (
    normalize_payload,
    sanitized_parse_summary,
)
from .operations import OperationName
from .registry import CapabilityTier, ProviderRegistry, get_registry
from .transport import (
    ModelMessage,
    ModelTransport,
    RepairContinuation,
    TransportError,
    TransportRequest,
    TransportResponse,
)

_LOGGER = logging.getLogger("groundwork.llm_gateway")

ResultT = TypeVar("ResultT", bound=BaseModel)
SleepFunction = Callable[[float], Awaitable[None]]

_MAX_TRANSPORT_ATTEMPTS = 3

#: Model-neutral fallback completion budget for an operation when the selected
#: model has no recorded ``max_output_tokens``. ``max_tokens`` is a cap, not an
#: allocation, so this leaves the model room to finish structured JSON without
#: forcing longer outputs. Known models record their own value in the registry.
DEFAULT_MAX_OUTPUT_TOKENS = 4_096


class ModelTarget(BaseModel):
    """A resolved provider, model, credential, and optional base URL.

    ``api_key`` is excluded from ``repr`` and serialization so a target can
    never leak a credential through logging or a model dump.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider_id: str = Field(min_length=1, max_length=40)
    model: str = Field(min_length=1, max_length=200)
    api_key: str = Field(repr=False, exclude=True, min_length=1)
    base_url: str | None = Field(default=None, max_length=2_000)
    #: Optional reasoning/thinking effort (for example ``high``). When set the
    #: transport forwards it and the provider enables thinking mode.
    reasoning_effort: str | None = Field(default=None, max_length=40)


@dataclass(frozen=True)
class GenerationSettings:
    """Resolved completion budget and reasoning effort for one provider call."""

    max_output_tokens: int
    reasoning_effort: str | None


def resolve_generation_settings(
    target: ModelTarget,
    registry: ProviderRegistry,
    *,
    max_output_tokens: int | None = None,
    reasoning_effort: str | None = None,
) -> GenerationSettings:
    """Resolve the one model-level generation configuration for a call.

    Reasoning effort uses: an explicit override, then a value already pinned on
    the target (for example a calibration override), then the selected model's
    registry capability data, then no effort. The completion budget uses only:
    the explicit ``max_tokens`` override, then the selected model's registry
    capability data, then ``DEFAULT_MAX_OUTPUT_TOKENS``; a target cannot pin a
    budget. The gateway applies both settings to every named operation so
    product paths cannot drift from calibration or each other.
    """

    if max_output_tokens is not None and max_output_tokens < 1:
        raise ValueError("max_tokens must be positive")
    provider = registry.find(target.provider_id)
    recorded_budget = provider.max_output_tokens(target.model) if provider else None
    recorded_effort = provider.reasoning_effort(target.model) if provider else None
    effective_budget = (
        max_output_tokens
        if max_output_tokens is not None
        else recorded_budget
        if recorded_budget is not None
        else DEFAULT_MAX_OUTPUT_TOKENS
    )
    effective_effort = (
        reasoning_effort
        if reasoning_effort is not None
        else target.reasoning_effort
        if target.reasoning_effort is not None
        else recorded_effort
    )
    return GenerationSettings(
        max_output_tokens=effective_budget,
        reasoning_effort=effective_effort,
    )


@dataclass(frozen=True)
class OperationMetadata:
    """What the caller records with the generated probe/turn/evaluation."""

    operation: OperationName
    provider_id: str
    model: str
    capability_tier: CapabilityTier
    repair_attempted: bool
    normalization_applied: bool
    transport_attempts: int
    duration_ms: int


@dataclass(frozen=True)
class OperationResult(Generic[ResultT]):  # noqa: UP046 - method-level TypeVar is shared
    value: ResultT
    metadata: OperationMetadata
    # Opaque gateway state passed back only by a repair call; never persisted.
    repair_continuation: RepairContinuation | None = field(default=None, repr=False)


class LLMGateway:
    """Runs named operations through one :class:`ModelTransport`."""

    def __init__(
        self,
        transport: ModelTransport,
        registry: ProviderRegistry | None = None,
        *,
        timeout_seconds: float = 60.0,
        max_transport_attempts: int = 2,
        retry_backoff_seconds: float = 0.5,
        sleep: SleepFunction | None = None,
    ) -> None:
        if not 1 <= max_transport_attempts <= _MAX_TRANSPORT_ATTEMPTS:
            raise ValueError(
                f"max_transport_attempts must be between 1 and {_MAX_TRANSPORT_ATTEMPTS}"
            )
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self._transport = transport
        self._registry = registry if registry is not None else get_registry()
        self._timeout_seconds = timeout_seconds
        self._max_transport_attempts = max_transport_attempts
        self._retry_backoff_seconds = max(0.0, retry_backoff_seconds)
        self._sleep: SleepFunction = sleep if sleep is not None else asyncio.sleep
        self._normalization_counts: dict[OperationName, int] = {
            operation: 0 for operation in OperationName
        }
        self._invocation_counts: dict[OperationName, int] = {
            operation: 0 for operation in OperationName
        }

    @property
    def registry(self) -> ProviderRegistry:
        """The registry the gateway validates every target against.

        Callers that need model-aware capability data read it from here so they
        resolve against the same registry the call will use.
        """

        return self._registry

    @property
    def normalization_counts(self) -> dict[OperationName, int]:
        """Count of applied normalizations, per operation (no content)."""

        return dict(self._normalization_counts)

    @property
    def invocation_counts(self) -> dict[OperationName, int]:
        """Count of logical operation invocations, per operation (no content).

        This counts each named-operation call once, independent of transport
        retries or the gateway's single malformed-output repair, so callers can
        report logical call counts separately from provider attempts.
        """

        return dict(self._invocation_counts)

    async def answer_clarification(
        self,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        repair_continuation: RepairContinuation | None = None,
        timeout_seconds: float | None = None,
    ) -> OperationResult[ClarificationAnswerResult]:
        return await self._invoke(
            OperationName.ANSWER_CLARIFICATION,
            target,
            messages,
            ClarificationAnswerResult,
            temperature=temperature,
            max_tokens=max_tokens,
            repair_continuation=repair_continuation,
            timeout_seconds=timeout_seconds,
        )

    async def generate_deep_dive_probe(
        self,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        allow_repair: bool = True,
        repair_continuation: RepairContinuation | None = None,
        timeout_seconds: float | None = None,
    ) -> OperationResult[ProbeGenerationResult]:
        return await self._invoke(
            OperationName.GENERATE_DEEP_DIVE_PROBE,
            target,
            messages,
            ProbeGenerationResult,
            temperature=temperature,
            max_tokens=max_tokens,
            allow_repair=allow_repair,
            repair_continuation=repair_continuation,
            timeout_seconds=timeout_seconds,
        )

    async def continue_deep_dive(
        self,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        allow_repair: bool = True,
        repair_continuation: RepairContinuation | None = None,
        timeout_seconds: float | None = None,
    ) -> OperationResult[FollowUpResult]:
        return await self._invoke(
            OperationName.CONTINUE_DEEP_DIVE,
            target,
            messages,
            FollowUpResult,
            temperature=temperature,
            max_tokens=max_tokens,
            allow_repair=allow_repair,
            repair_continuation=repair_continuation,
            timeout_seconds=timeout_seconds,
        )

    async def evaluate_revision(
        self,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        allow_repair: bool = True,
        repair_continuation: RepairContinuation | None = None,
        timeout_seconds: float | None = None,
    ) -> OperationResult[JudgeOutput]:
        return await self._invoke(
            OperationName.EVALUATE_REVISION,
            target,
            messages,
            JudgeOutput,
            temperature=temperature,
            max_tokens=max_tokens,
            allow_repair=allow_repair,
            repair_continuation=repair_continuation,
            timeout_seconds=timeout_seconds,
        )

    async def _invoke(
        self,
        operation: OperationName,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        result_model: type[ResultT],
        *,
        temperature: float,
        max_tokens: int | None,
        allow_repair: bool = True,
        repair_continuation: RepairContinuation | None = None,
        timeout_seconds: float | None = None,
    ) -> OperationResult[ResultT]:
        started = time.perf_counter()
        if timeout_seconds is not None and timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        effective_timeout = (
            self._timeout_seconds if timeout_seconds is None else timeout_seconds
        )
        self._invocation_counts[operation] += 1
        provider = self._registry.find(target.provider_id)
        if provider is None or not provider.enabled:
            raise GatewayError(GatewayErrorCategory.PROVIDER_UNAVAILABLE)
        if target.base_url is not None:
            if not provider.allow_custom_base_url:
                raise GatewayError(
                    GatewayErrorCategory.UNSUPPORTED_CAPABILITY, retryable=False
                )
            parsed = urlparse(target.base_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise GatewayError(
                    GatewayErrorCategory.PROVIDER_UNAVAILABLE, retryable=False
                )

        try:
            litellm_model = provider.model_string(target.model)
        except ValueError:
            raise GatewayError(
                GatewayErrorCategory.UNSUPPORTED_CAPABILITY, retryable=False
            ) from None
        tier = provider.capability_tier(target.model)
        settings = resolve_generation_settings(
            target,
            self._registry,
            max_output_tokens=max_tokens,
        )
        max_tokens = settings.max_output_tokens
        target = target.model_copy(update={"reasoning_effort": settings.reasoning_effort})
        schema = result_model.model_json_schema()
        base_messages = self._with_output_instruction(messages, schema, tier)
        response_format = self._response_format(operation, tier, schema)

        normalization_applied = False
        transport_attempts = 0
        repair_attempted = False

        async def attempt(
            outgoing: Sequence[ModelMessage],
            continuation: RepairContinuation | None = None,
        ) -> tuple[TransportResponse, str]:
            nonlocal normalization_applied, transport_attempts
            response, used = await self._complete(
                litellm_model,
                target,
                outgoing,
                response_format,
                temperature,
                max_tokens,
                repair_continuation=continuation,
                timeout_seconds=effective_timeout,
            )
            transport_attempts += used
            normalized = normalize_payload(response.content)
            if normalized.applied:
                normalization_applied = True
                self._normalization_counts[operation] += 1
            return response, normalized.text

        response, text = await attempt(base_messages, repair_continuation)
        value, summary = self._validate_payload(text, result_model)
        if value is None and not allow_repair:
            self._log(operation, started, GatewayErrorCategory.MALFORMED_OUTPUT)
            raise GatewayError(
                GatewayErrorCategory.MALFORMED_OUTPUT, retryable=False
            )
        if value is None:
            repair_attempted = True
            repair_messages = self._repair_messages(
                base_messages, response.content, schema, summary or "invalid output"
            )
            try:
                response, text = await attempt(
                    repair_messages, response.repair_continuation
                )
            except GatewayError as exc:
                raise GatewayError(
                    exc.category,
                    retryable=exc.retryable,
                    repair_attempted=True,
                ) from None
            value, summary = self._validate_payload(text, result_model)
            if value is None:
                self._log(operation, started, GatewayErrorCategory.MALFORMED_OUTPUT)
                raise GatewayError(
                    GatewayErrorCategory.MALFORMED_OUTPUT,
                    retryable=False,
                    repair_attempted=True,
                )

        self._log(operation, started)
        metadata = OperationMetadata(
            operation=operation,
            provider_id=target.provider_id,
            model=target.model,
            capability_tier=tier,
            repair_attempted=repair_attempted,
            normalization_applied=normalization_applied,
            transport_attempts=transport_attempts,
            duration_ms=int((time.perf_counter() - started) * 1_000),
        )
        return OperationResult(
            value=value,
            metadata=metadata,
            repair_continuation=response.repair_continuation,
        )

    async def _complete(
        self,
        litellm_model: str,
        target: ModelTarget,
        messages: Sequence[ModelMessage],
        response_format: dict[str, Any] | None,
        temperature: float,
        max_tokens: int | None,
        *,
        repair_continuation: RepairContinuation | None = None,
        timeout_seconds: float,
    ) -> tuple[TransportResponse, int]:
        attempts = 0
        while True:
            attempts += 1
            request = TransportRequest(
                provider_id=target.provider_id,
                model=litellm_model,
                api_key=target.api_key,
                messages=tuple(messages),
                base_url=target.base_url,
                response_format=response_format,
                temperature=temperature,
                max_tokens=max_tokens,
                reasoning_effort=target.reasoning_effort,
                timeout_seconds=timeout_seconds,
                repair_continuation=repair_continuation,
            )
            try:
                return await self._transport.complete(request), attempts
            except TransportError as exc:
                if exc.retryable and attempts < self._max_transport_attempts:
                    delay = self._retry_backoff_seconds * (2 ** (attempts - 1))
                    if exc.retry_after_seconds is not None:
                        delay = max(delay, min(exc.retry_after_seconds, 10.0))
                    if delay > 0:
                        await self._sleep(delay)
                    continue
                raise GatewayError(exc.category, retryable=exc.retryable) from None

    @staticmethod
    def _validate_payload(
        text: str, result_model: type[ResultT]
    ) -> tuple[ResultT | None, str | None]:
        try:
            parsed = json.loads(text)
        except (TypeError, ValueError) as exc:
            return None, sanitized_parse_summary(exc)
        if not isinstance(parsed, dict):
            return None, "top-level JSON value is not an object"
        try:
            return result_model.model_validate(parsed), None
        except ValidationError as exc:
            return None, sanitized_parse_summary(exc)

    @staticmethod
    def _with_output_instruction(
        messages: Sequence[ModelMessage],
        schema: dict[str, Any],
        tier: CapabilityTier,
    ) -> tuple[ModelMessage, ...]:
        outgoing = list(messages)
        if tier is CapabilityTier.A:
            return tuple(outgoing)
        instruction = _format_instruction(schema, tier)
        if outgoing and outgoing[0].role == "system":
            outgoing[0] = ModelMessage(
                role="system", content=f"{outgoing[0].content}\n\n{instruction}"
            )
        else:
            outgoing.insert(0, ModelMessage(role="system", content=instruction))
        return tuple(outgoing)

    @staticmethod
    def _response_format(
        operation: OperationName, tier: CapabilityTier, schema: dict[str, Any]
    ) -> dict[str, Any] | None:
        if tier is CapabilityTier.A:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": operation.value,
                    "schema": schema,
                    "strict": True,
                },
            }
        if tier is CapabilityTier.B:
            return {"type": "json_object"}
        return None

    @staticmethod
    def _repair_messages(
        base_messages: Sequence[ModelMessage],
        raw_output: str,
        schema: dict[str, Any],
        summary: str,
    ) -> tuple[ModelMessage, ...]:
        messages = list(base_messages)
        if raw_output.strip():
            # Keep the full provider response: truncating JSON mid-object
            # leaves an invalid assistant turn in the repair history.
            messages.append(ModelMessage(role="assistant", content=raw_output))
        messages.append(
            ModelMessage(
                role="user",
                content=_repair_instruction(schema, summary),
            )
        )
        return tuple(messages)

    @staticmethod
    def _log(
        operation: OperationName,
        started: float,
        category: GatewayErrorCategory | None = None,
    ) -> None:
        duration_ms = int((time.perf_counter() - started) * 1_000)
        if category is None:
            _LOGGER.info(
                "llm_operation operation=%s duration_ms=%d outcome=ok",
                operation.value,
                duration_ms,
            )
        else:
            _LOGGER.warning(
                "llm_operation operation=%s duration_ms=%d outcome=%s",
                operation.value,
                duration_ms,
                category.value,
            )


def _format_instruction(schema: dict[str, Any], tier: CapabilityTier) -> str:
    schema_text = json.dumps(schema, indent=2, sort_keys=True)
    example_text = json.dumps(_example_from_schema(schema), indent=2, sort_keys=True)
    if tier is CapabilityTier.B:
        lead = (
            "Return exactly one JSON object and nothing else. The provider is in "
            "JSON-object mode; do not wrap the object in a Markdown code fence."
        )
    else:
        lead = (
            "Return exactly one JSON object and nothing else, with no Markdown "
            "fence and no commentary."
        )
    return (
        f"{lead}\n\nIt must match this JSON Schema:\n{schema_text}\n\n"
        f"Example shape (values are illustrative):\n{example_text}"
    )


def _repair_instruction(schema: dict[str, Any], summary: str) -> str:
    schema_text = json.dumps(schema, indent=2, sort_keys=True)
    example_text = json.dumps(_example_from_schema(schema), indent=2, sort_keys=True)
    return (
        "The previous response could not be accepted "
        f"({summary}). Return exactly one JSON object and nothing else, with no "
        "Markdown fence and no commentary. It must validate against this JSON "
        f"Schema:\n{schema_text}\n\nExample shape (values are illustrative):\n"
        f"{example_text}"
    )


def _example_from_schema(
    schema: dict[str, Any], defs: dict[str, Any] | None = None, depth: int = 0
) -> Any:
    """Build a small illustrative JSON value from a schema.

    It is only a shape hint for tier B/C prompts, so it stops at a shallow depth
    and returns empty containers for large nested structures.
    """

    if depth > 4:
        return None
    defs = defs if defs is not None else schema.get("$defs", {})
    if not isinstance(defs, dict):
        defs = {}

    if "$ref" in schema and isinstance(schema["$ref"], str):
        target = _resolve_ref(schema["$ref"], defs)
        if target is not None:
            return _example_from_schema(target, defs, depth + 1)
        return None
    for combinator in ("anyOf", "oneOf", "allOf"):
        options = schema.get(combinator)
        if isinstance(options, list) and options:
            for option in options:
                if isinstance(option, dict) and option.get("type") != "null":
                    return _example_from_schema(option, defs, depth + 1)
            return _example_from_schema(options[0], defs, depth + 1)
    if "const" in schema:
        return schema["const"]
    enum = schema.get("enum")
    if isinstance(enum, list) and enum:
        return enum[0]

    schema_type = schema.get("type")
    if isinstance(schema_type, list):
        non_null = [item for item in schema_type if item != "null"]
        schema_type = non_null[0] if non_null else "null"
    if schema_type == "object" or "properties" in schema:
        properties = schema.get("properties")
        if not isinstance(properties, dict):
            return {}
        return {
            name: _example_from_schema(value, defs, depth + 1)
            for name, value in list(properties.items())
            if isinstance(value, dict)
        }
    if schema_type == "array":
        return []
    if schema_type == "integer":
        return 0
    if schema_type == "number":
        return 0
    if schema_type == "boolean":
        return False
    if schema_type == "null":
        return None
    return "string"


def _resolve_ref(ref: str, defs: dict[str, Any]) -> dict[str, Any] | None:
    prefix = "#/$defs/"
    if not ref.startswith(prefix):
        return None
    name = ref[len(prefix) :]
    target = defs.get(name)
    return target if isinstance(target, dict) else None

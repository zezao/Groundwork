"""The only module allowed to import LiteLLM or a provider SDK (spec §10.1).

Everything above this file talks to :class:`ModelTransport`. The LiteLLM
implementation below is deliberately thin: it builds one provider call from a
:class:`TransportRequest`, passes the credential per call, keeps telemetry,
callbacks, and message logging disabled, and converts any provider exception
into a sanitized :class:`TransportError`. Tests substitute the protocol with a
canned transport, so no real provider call is needed in CI.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any, Protocol

from .errors import RETRYABLE_CATEGORIES, GatewayErrorCategory


@dataclass(frozen=True)
class ModelMessage:
    role: str
    content: str


@dataclass(frozen=True)
class RepairContinuation:
    """Provider payload fields to replay on the assistant turn being repaired.

    A frozen sequence of ``(provider field name, value)`` pairs. Product code
    creates it only in the transport, from a provider response, and passes it
    back only for the repair request that replays that assistant message.
    Gateway and domain modules carry the handle without reading ``fields``; a
    boundary test keeps provider field names out of every other module. Its
    contents are transient and never persisted or logged.
    """

    fields: tuple[tuple[str, str], ...] = field(default=(), repr=False)


@dataclass(frozen=True)
class TransportRequest:
    """One provider call, fully resolved by the gateway."""

    provider_id: str
    #: The full LiteLLM model string, for example ``deepseek/deepseek-chat``.
    model: str
    api_key: str = field(repr=False)
    messages: tuple[ModelMessage, ...] = ()
    base_url: str | None = None
    response_format: dict[str, Any] | None = None
    temperature: float = 0.0
    max_tokens: int | None = None
    #: Provider reasoning/thinking effort. LiteLLM maps a non-``none`` value to
    #: DeepSeek's ``thinking={"type": "enabled"}`` and forwards the effort level
    #: (for example ``low``, ``high``, or ``max``).
    reasoning_effort: str | None = None
    timeout_seconds: float = 60.0
    #: Opaque state used to replay the assistant message in a repair request.
    repair_continuation: RepairContinuation | None = field(default=None, repr=False)


@dataclass(frozen=True)
class TransportResponse:
    content: str
    model: str | None = None
    #: Opaque state for replaying this assistant turn in a repair request.
    repair_continuation: RepairContinuation | None = field(default=None, repr=False)


class TransportError(Exception):
    """A provider failure already reduced to a safe category.

    The original exception is intentionally not chained; its text may contain
    the API key or prompt content.
    """

    def __init__(
        self,
        category: GatewayErrorCategory,
        *,
        retryable: bool | None = None,
        retry_after_seconds: float | None = None,
        status_code: int | None = None,
    ) -> None:
        self.category = category
        self.retryable = (
            category in RETRYABLE_CATEGORIES if retryable is None else retryable
        )
        self.retry_after_seconds = retry_after_seconds
        self.status_code = status_code
        super().__init__(category.value)


class ModelTransport(Protocol):
    """The replaceable boundary beneath the gateway."""

    async def complete(self, request: TransportRequest) -> TransportResponse: ...


#: Set every integration to off. Attributes that a given LiteLLM build does not
#: expose are skipped rather than failing the call.
_TELEMETRY_OFF: dict[str, object] = {
    "telemetry": False,
    "set_verbose": False,
    "suppress_debug_info": True,
    "turn_off_message_logging": True,
    "drop_params": True,
    "callbacks": [],
    "success_callback": [],
    "failure_callback": [],
    "async_success_callback": [],
    "async_failure_callback": [],
    "_async_success_callback": [],
    "_async_failure_callback": [],
    "_async_input_callback": [],
    "audit_log_callbacks": [],
}


def _load_litellm() -> ModuleType:
    try:
        module = importlib.import_module("litellm")
    except ImportError:
        raise TransportError(
            GatewayErrorCategory.PROVIDER_UNAVAILABLE, retryable=False
        ) from None
    return module


def _disable_telemetry(litellm: ModuleType) -> None:
    for attribute, value in _TELEMETRY_OFF.items():
        try:
            setattr(litellm, attribute, value)
        except Exception:  # pragma: no cover - depends on the installed build
            continue


_AUTHENTICATION = frozenset(
    {"AuthenticationError", "PermissionDeniedError", "AuthenticationAPIError"}
)
_RATE_LIMIT = frozenset({"RateLimitError"})
_TIMEOUT = frozenset(
    {"Timeout", "TimeoutError", "APITimeoutError", "ReadTimeout", "ConnectTimeout"}
)
_UNSUPPORTED = frozenset(
    {
        "UnsupportedParamsError",
        "BadRequestError",
        "InvalidRequestError",
        "UnprocessableEntityError",
    }
)
_UNAVAILABLE = frozenset(
    {
        "APIConnectionError",
        "ServiceUnavailableError",
        "InternalServerError",
        "APIError",
        "APIResponseError",
    }
)


def _map_exception(exc: BaseException) -> TransportError:
    names = {klass.__name__ for klass in type(exc).__mro__}
    status_code = getattr(exc, "status_code", None)
    if not isinstance(status_code, int):
        status_code = None

    if names & _AUTHENTICATION:
        category = GatewayErrorCategory.AUTHENTICATION
    elif names & _RATE_LIMIT or status_code == 429:
        category = GatewayErrorCategory.RATE_LIMIT
    elif names & _TIMEOUT:
        category = GatewayErrorCategory.TIMEOUT
    elif names & _UNSUPPORTED or status_code in (400, 404, 422):
        category = GatewayErrorCategory.UNSUPPORTED_CAPABILITY
    elif names & _UNAVAILABLE or (status_code is not None and status_code >= 500):
        category = GatewayErrorCategory.PROVIDER_UNAVAILABLE
    else:
        category = GatewayErrorCategory.PROVIDER_UNAVAILABLE

    retry_after = getattr(exc, "retry_after", None)
    if not isinstance(retry_after, (int, float)):
        retry_after = None
    return TransportError(
        category,
        retry_after_seconds=float(retry_after) if retry_after is not None else None,
        status_code=status_code,
    )


def _extract_repair_continuation(response_message: object) -> RepairContinuation | None:
    """Map provider response fields into opaque repair continuation state.

    The provider-specific field name stays inside the transport. Empty or
    whitespace-only values are treated as absent so they are not echoed as
    empty fields to providers that do not expect them.
    """

    reasoning_content = getattr(response_message, "reasoning_content", None)
    if not isinstance(reasoning_content, str) or not reasoning_content.strip():
        provider_specific_fields = getattr(
            response_message, "provider_specific_fields", None
        )
        if isinstance(provider_specific_fields, dict):
            reasoning_content = provider_specific_fields.get("reasoning_content")
    if not isinstance(reasoning_content, str) or not reasoning_content.strip():
        return None
    return RepairContinuation(fields=(("reasoning_content", reasoning_content),))


class LiteLLMTransport:
    """LiteLLM-backed transport. Imported lazily so the package is optional."""

    @staticmethod
    def _serialize_messages(request: TransportRequest) -> list[dict[str, str]]:
        """Build provider messages, replaying state on the replayed assistant turn.

        The continuation belongs to the assistant response being replayed, which
        is the last assistant message of a repair request.
        """

        messages: list[dict[str, str]] = [
            {"role": message.role, "content": message.content}
            for message in request.messages
        ]
        if request.repair_continuation is not None:
            for message in reversed(messages):
                if message["role"] == "assistant":
                    message.update(dict(request.repair_continuation.fields))
                    break
        return messages

    async def complete(self, request: TransportRequest) -> TransportResponse:
        litellm = _load_litellm()
        _disable_telemetry(litellm)

        kwargs: dict[str, Any] = {
            "model": request.model,
            "messages": self._serialize_messages(request),
            "api_key": request.api_key,
            "temperature": request.temperature,
            "timeout": request.timeout_seconds,
            # The gateway owns the single bounded retry policy; do not let
            # LiteLLM/OpenAI SDK retries run underneath each transport attempt.
            "max_retries": 0,
        }
        if request.base_url:
            kwargs["base_url"] = request.base_url
        if request.max_tokens is not None:
            kwargs["max_tokens"] = request.max_tokens
        if request.response_format is not None:
            kwargs["response_format"] = request.response_format
        if request.reasoning_effort is not None:
            kwargs["reasoning_effort"] = request.reasoning_effort

        try:
            response = await litellm.acompletion(**kwargs)
        except Exception as exc:
            raise _map_exception(exc) from None

        try:
            response_message = response.choices[0].message
            content = response_message.content
        except Exception:
            raise TransportError(
                GatewayErrorCategory.MALFORMED_OUTPUT, retryable=False
            ) from None
        if content is None:
            content = ""
        if not isinstance(content, str):
            raise TransportError(
                GatewayErrorCategory.MALFORMED_OUTPUT, retryable=False
            )
        response_model = getattr(response, "model", None)
        return TransportResponse(
            content=content,
            model=response_model if isinstance(response_model, str) else None,
            repair_continuation=_extract_repair_continuation(response_message),
        )

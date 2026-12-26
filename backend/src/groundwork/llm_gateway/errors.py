"""Normalized gateway errors (spec §10.1, §10.9, §11).

Provider and LiteLLM errors collapse to a small internal set. Their messages are
never carried through: client-library text may echo request parameters, prompt
content, or the API key, so an error exposes only a stable category and a fixed,
safe public message.
"""

from __future__ import annotations

from enum import StrEnum


class GatewayErrorCategory(StrEnum):
    AUTHENTICATION = "authentication"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    MALFORMED_OUTPUT = "malformed_output"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    UNSUPPORTED_CAPABILITY = "unsupported_capability"


_PUBLIC_MESSAGES: dict[GatewayErrorCategory, str] = {
    GatewayErrorCategory.AUTHENTICATION: (
        "The provider rejected the credential. Check the saved API key."
    ),
    GatewayErrorCategory.RATE_LIMIT: (
        "The provider is rate limiting requests. Try again shortly."
    ),
    GatewayErrorCategory.TIMEOUT: "The provider did not respond in time.",
    GatewayErrorCategory.MALFORMED_OUTPUT: (
        "The model did not return valid structured output."
    ),
    GatewayErrorCategory.PROVIDER_UNAVAILABLE: (
        "The configured provider is unavailable."
    ),
    GatewayErrorCategory.UNSUPPORTED_CAPABILITY: (
        "The configured model does not support the requested operation."
    ),
}

#: Categories where retrying the same request may succeed without user action.
RETRYABLE_CATEGORIES = frozenset(
    {
        GatewayErrorCategory.RATE_LIMIT,
        GatewayErrorCategory.TIMEOUT,
        GatewayErrorCategory.PROVIDER_UNAVAILABLE,
    }
)


class GatewayError(Exception):
    """A recoverable, sanitized gateway failure.

    ``message`` is fixed per category. Never attach provider exception text,
    prompts, or credentials to this exception; the original exception is dropped
    by the transport so tracebacks do not leak it either.
    """

    def __init__(
        self,
        category: GatewayErrorCategory,
        *,
        retryable: bool | None = None,
        repair_attempted: bool = False,
    ) -> None:
        self.category = category
        self.retryable = (
            category in RETRYABLE_CATEGORIES if retryable is None else retryable
        )
        self.repair_attempted = repair_attempted
        super().__init__(_PUBLIC_MESSAGES[category])

    @property
    def public_message(self) -> str:
        return _PUBLIC_MESSAGES[self.category]

    def __repr__(self) -> str:  # pragma: no cover - trivial
        return (
            f"GatewayError(category={self.category.value!r}, "
            f"retryable={self.retryable!r}, "
            f"repair_attempted={self.repair_attempted!r})"
        )


def redact(text: str, secrets: tuple[str, ...] = ()) -> str:
    """Defense in depth for any string that might be logged or displayed.

    Gateway code does not log prompts or raw provider text at all. This helper
    exists so callers that must surface a short diagnostic can strip known
    secrets and bound the length first.
    """

    cleaned = text
    for secret in secrets:
        if secret:
            cleaned = cleaned.replace(secret, "[redacted]")
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > 500:
        cleaned = f"{cleaned[:497]}..."
    return cleaned

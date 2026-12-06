"""Error normalization and secret/prompt hygiene (spec §10.1, §11, §15)."""

from __future__ import annotations

import logging

import pytest
from llm_gateway_support import (
    CANARY_KEY,
    CANARY_PROMPT,
    PROBE,
    FakeTransport,
    make_registry,
    make_target,
    messages,
    no_sleep,
    payload_json,
)

from groundwork.llm_gateway import (
    CapabilityTier,
    GatewayError,
    GatewayErrorCategory,
    LLMGateway,
    TransportError,
    redact,
)
from groundwork.llm_gateway.transport import _map_exception


class AuthenticationError(Exception):
    """Name-matches LiteLLM's exception family without importing it."""


class RateLimitError(Exception):
    pass


def test_target_repr_and_dump_exclude_the_key() -> None:
    target = make_target()
    assert CANARY_KEY not in repr(target)
    assert CANARY_KEY not in str(target)
    assert CANARY_KEY not in repr(target.model_dump())
    assert CANARY_KEY not in target.model_dump_json()


def test_gateway_error_is_fixed_and_sanitized() -> None:
    error = GatewayError(GatewayErrorCategory.AUTHENTICATION)
    assert CANARY_KEY not in str(error)
    assert CANARY_PROMPT not in str(error)
    assert error.public_message
    assert error.retryable is False


def test_mapped_exception_drops_provider_text() -> None:
    raw = AuthenticationError(f"bad key {CANARY_KEY} prompt {CANARY_PROMPT}")
    mapped = _map_exception(raw)

    assert mapped.category is GatewayErrorCategory.AUTHENTICATION
    assert CANARY_KEY not in str(mapped)
    assert CANARY_PROMPT not in str(mapped)
    assert CANARY_KEY not in repr(mapped)
    assert mapped.__cause__ is None


def test_rate_limit_mapping_is_retryable() -> None:
    mapped = _map_exception(RateLimitError("slow down"))
    assert mapped.category is GatewayErrorCategory.RATE_LIMIT
    assert mapped.retryable is True


def test_status_codes_map_to_categories() -> None:
    class StatusError(Exception):
        def __init__(self, status_code: int) -> None:
            self.status_code = status_code

    assert (
        _map_exception(StatusError(429)).category is GatewayErrorCategory.RATE_LIMIT
    )
    assert (
        _map_exception(StatusError(503)).category
        is GatewayErrorCategory.PROVIDER_UNAVAILABLE
    )
    assert (
        _map_exception(StatusError(400)).category
        is GatewayErrorCategory.UNSUPPORTED_CAPABILITY
    )


def test_redact_removes_known_secrets_and_bounds_length() -> None:
    cleaned = redact(f"key={CANARY_KEY} " + "x" * 2_000, (CANARY_KEY,))
    assert CANARY_KEY not in cleaned
    assert len(cleaned) <= 500


async def test_successful_call_logs_no_key_or_prompt(
    caplog: pytest.LogCaptureFixture,
) -> None:
    gateway = LLMGateway(
        FakeTransport([payload_json(PROBE)]),
        make_registry(CapabilityTier.B),
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )
    with caplog.at_level(logging.DEBUG):
        await gateway.generate_deep_dive_probe(make_target(), messages())

    assert CANARY_KEY not in caplog.text
    assert CANARY_PROMPT not in caplog.text


async def test_failed_call_logs_no_key_or_prompt(
    caplog: pytest.LogCaptureFixture,
) -> None:
    gateway = LLMGateway(
        FakeTransport(["", ""]),
        make_registry(CapabilityTier.C),
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )
    with caplog.at_level(logging.DEBUG), pytest.raises(GatewayError):
        await gateway.generate_deep_dive_probe(make_target(), messages())

    assert CANARY_KEY not in caplog.text
    assert CANARY_PROMPT not in caplog.text


async def test_transport_error_category_survives_the_gateway() -> None:
    error = TransportError(GatewayErrorCategory.UNSUPPORTED_CAPABILITY, retryable=False)
    gateway = LLMGateway(
        FakeTransport([error]),
        make_registry(CapabilityTier.A),
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )
    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(make_target(), messages())

    assert raised.value.category is GatewayErrorCategory.UNSUPPORTED_CAPABILITY

"""Timeouts and bounded provider retries (spec §10.9)."""

from __future__ import annotations

import pytest
from llm_gateway_support import (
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
)


def _gateway(
    responses: list[str | Exception],
    *,
    max_transport_attempts: int = 2,
    timeout_seconds: float = 30.0,
) -> tuple[LLMGateway, FakeTransport]:
    transport = FakeTransport(responses)
    gateway = LLMGateway(
        transport,
        make_registry(CapabilityTier.B),
        timeout_seconds=timeout_seconds,
        max_transport_attempts=max_transport_attempts,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )
    return gateway, transport


@pytest.mark.parametrize(
    "category",
    [
        GatewayErrorCategory.RATE_LIMIT,
        GatewayErrorCategory.TIMEOUT,
        GatewayErrorCategory.PROVIDER_UNAVAILABLE,
    ],
)
async def test_retryable_errors_are_retried_then_succeed(
    category: GatewayErrorCategory,
) -> None:
    gateway, transport = _gateway(
        [TransportError(category), payload_json(PROBE)], max_transport_attempts=2
    )
    result = await gateway.generate_deep_dive_probe(make_target(), messages())

    assert result.value.concern_id == "concern_cache"
    assert result.metadata.transport_attempts == 2
    assert len(transport.requests) == 2


async def test_non_retryable_error_is_not_retried() -> None:
    error = TransportError(GatewayErrorCategory.AUTHENTICATION, retryable=False)
    gateway, transport = _gateway([error, payload_json(PROBE)])

    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(make_target(), messages())

    assert raised.value.category is GatewayErrorCategory.AUTHENTICATION
    assert len(transport.requests) == 1


async def test_retries_stop_at_the_bound() -> None:
    timeouts = [
        TransportError(GatewayErrorCategory.TIMEOUT),
        TransportError(GatewayErrorCategory.TIMEOUT),
        TransportError(GatewayErrorCategory.TIMEOUT),
    ]
    gateway, transport = _gateway(timeouts, max_transport_attempts=2)

    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(make_target(), messages())

    assert raised.value.category is GatewayErrorCategory.TIMEOUT
    assert len(transport.requests) == 2


async def test_timeout_is_passed_to_the_transport() -> None:
    gateway, transport = _gateway([payload_json(PROBE)], timeout_seconds=12.5)
    await gateway.generate_deep_dive_probe(make_target(), messages())

    assert transport.requests[0].timeout_seconds == 12.5


async def test_operation_timeout_overrides_the_gateway_default() -> None:
    gateway, transport = _gateway([payload_json(PROBE)], timeout_seconds=30.0)
    await gateway.generate_deep_dive_probe(
        make_target(), messages(), timeout_seconds=300.0
    )

    assert transport.requests[0].timeout_seconds == 300.0


async def test_invalid_operation_timeout_is_rejected_before_transport() -> None:
    gateway, transport = _gateway([payload_json(PROBE)])

    with pytest.raises(ValueError):
        await gateway.evaluate_revision(
            make_target(), messages(), timeout_seconds=0.0
        )

    assert transport.requests == []


def test_attempt_bound_is_validated() -> None:
    with pytest.raises(ValueError):
        LLMGateway(FakeTransport([]), make_registry(CapabilityTier.C), max_transport_attempts=0)
    with pytest.raises(ValueError):
        LLMGateway(FakeTransport([]), make_registry(CapabilityTier.C), max_transport_attempts=4)

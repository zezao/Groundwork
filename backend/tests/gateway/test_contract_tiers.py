"""Contract tests for capability tiers A, B, and C (spec §10.1, §15).

Every canned payload is provider-shaped text. No real provider call is made.
"""

from __future__ import annotations

import json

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
    RepairContinuation,
    TransportError,
    TransportResponse,
)


def _gateway(
    tier: CapabilityTier, responses: list[str | TransportResponse | Exception]
) -> tuple[LLMGateway, FakeTransport]:
    transport = FakeTransport(responses)
    gateway = LLMGateway(
        transport,
        make_registry(tier),
        max_transport_attempts=2,
        retry_backoff_seconds=0.0,
        sleep=no_sleep,
    )
    return gateway, transport


_GOOD = payload_json(PROBE)

_WRAPPED_SHAPES = {
    "fenced": f"```json\n{_GOOD}\n```",
    "tilde_fenced": f"~~~json\n{_GOOD}\n~~~",
    "prose_around": f"Sure, here is the probe:\n{_GOOD}\nLet me know if you need more.",
    "bom": "\ufeff" + _GOOD,
    "surrounding_whitespace": f"\n\t{_GOOD}\n\t",
}

_BAD_SHAPES = {
    "blank": "",
    "whitespace_only": "   \n\t ",
    "malformed": "{not valid json",
    "two_objects": f"{_GOOD} {_GOOD}",
    "no_object": "I could not produce a probe right now.",
}


@pytest.mark.parametrize("tier", list(CapabilityTier))
async def test_valid_payload_succeeds_in_every_tier(tier: CapabilityTier) -> None:
    gateway, transport = _gateway(tier, [payload_json(PROBE)])
    result = await gateway.generate_deep_dive_probe(make_target(), messages())

    assert result.value.concern_id == "concern_cache"
    assert result.metadata.capability_tier is tier
    assert result.metadata.repair_attempted is False
    assert result.metadata.transport_attempts == 1
    assert len(transport.requests) == 1


@pytest.mark.parametrize("tier", list(CapabilityTier))
@pytest.mark.parametrize("shape", sorted(_WRAPPED_SHAPES))
async def test_normalization_recovers_formatting_without_a_repair(
    tier: CapabilityTier, shape: str
) -> None:
    gateway, transport = _gateway(tier, [_WRAPPED_SHAPES[shape]])
    result = await gateway.generate_deep_dive_probe(make_target(), messages())

    assert result.value.concern_id == "concern_cache"
    assert result.metadata.repair_attempted is False
    assert result.metadata.transport_attempts == 1
    assert result.metadata.normalization_applied is True
    assert len(transport.requests) == 1


@pytest.mark.parametrize("tier", list(CapabilityTier))
@pytest.mark.parametrize("shape", sorted(_BAD_SHAPES))
async def test_malformed_payload_gets_exactly_one_repair(
    tier: CapabilityTier, shape: str
) -> None:
    gateway, transport = _gateway(tier, [_BAD_SHAPES[shape], payload_json(PROBE)])
    result = await gateway.generate_deep_dive_probe(make_target(), messages())

    assert result.value.concern_id == "concern_cache"
    assert result.metadata.repair_attempted is True
    assert result.metadata.transport_attempts == 2
    assert len(transport.requests) == 2
    repair_text = "\n".join(
        message.content for message in transport.requests[1].messages
    )
    assert "JSON Schema" in repair_text


async def test_repair_replays_transient_reasoning_content() -> None:
    reasoning = "private provider reasoning"
    continuation = RepairContinuation(fields=(("reasoning_content", reasoning),))
    gateway, transport = _gateway(
        CapabilityTier.C,
        [
            TransportResponse(
                content="{not valid json",
                repair_continuation=continuation,
            ),
            payload_json(PROBE),
        ],
    )

    result = await gateway.generate_deep_dive_probe(make_target(), messages())

    second_request = transport.requests[1]
    assistant_message = next(
        message for message in second_request.messages if message.role == "assistant"
    )
    assert result.value.concern_id == "concern_cache"
    assert assistant_message.content == "{not valid json"
    assert second_request.repair_continuation is not None
    assert reasoning not in repr(second_request)
    assert reasoning not in repr(second_request.repair_continuation)
    assert reasoning not in repr(result)
    assert reasoning not in repr(transport.requests[0])


async def test_repair_history_is_not_truncated_mid_json() -> None:
    long_malformed = '{"broken": "' + ("x" * 12_000)
    gateway, transport = _gateway(
        CapabilityTier.B, [long_malformed, payload_json(PROBE)]
    )

    result = await gateway.generate_deep_dive_probe(make_target(), messages())

    second_request = transport.requests[1]
    assistant_message = next(
        message for message in second_request.messages if message.role == "assistant"
    )
    assert result.metadata.repair_attempted is True
    assert assistant_message.content == long_malformed
    assert len(assistant_message.content) > 8_000


@pytest.mark.parametrize("tier", list(CapabilityTier))
async def test_repair_failure_is_a_recoverable_malformed_error(
    tier: CapabilityTier,
) -> None:
    gateway, transport = _gateway(tier, ["", "still not json"])

    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(make_target(), messages())

    assert raised.value.category is GatewayErrorCategory.MALFORMED_OUTPUT
    assert raised.value.retryable is False
    assert raised.value.repair_attempted is True
    assert len(transport.requests) == 2


async def test_transport_failure_during_the_repair_attempt_keeps_both_facts() -> None:
    # A retryable timeout is retried once (two transport attempts per call).
    gateway, transport = _gateway(
        CapabilityTier.C,
        [
            "{not valid json",
            TransportError(GatewayErrorCategory.TIMEOUT),
            TransportError(GatewayErrorCategory.TIMEOUT),
        ],
    )

    with pytest.raises(GatewayError) as raised:
        await gateway.generate_deep_dive_probe(make_target(), messages())

    assert raised.value.category is GatewayErrorCategory.TIMEOUT
    assert raised.value.retryable is True
    assert raised.value.repair_attempted is True
    assert "repair_attempted=True" in repr(raised.value)
    assert len(transport.requests) == 3


@pytest.mark.parametrize(
    ("tier", "expected_type"),
    [
        (CapabilityTier.A, "json_schema"),
        (CapabilityTier.B, "json_object"),
        (CapabilityTier.C, None),
    ],
)
async def test_response_format_matches_tier(
    tier: CapabilityTier, expected_type: str | None
) -> None:
    gateway, transport = _gateway(tier, [payload_json(PROBE)])
    await gateway.generate_deep_dive_probe(make_target(), messages())

    response_format = transport.requests[0].response_format
    if expected_type is None:
        assert response_format is None
    else:
        assert response_format is not None
        assert response_format["type"] == expected_type


@pytest.mark.parametrize(
    ("tier", "includes_schema"),
    [(CapabilityTier.A, False), (CapabilityTier.B, True), (CapabilityTier.C, True)],
)
async def test_prompt_schema_instruction_only_for_prompt_tiers(
    tier: CapabilityTier, includes_schema: bool
) -> None:
    gateway, transport = _gateway(tier, [payload_json(PROBE)])
    await gateway.generate_deep_dive_probe(make_target(), messages())

    system_content = transport.requests[0].messages[0].content
    assert ("JSON Schema" in system_content) is includes_schema
    if includes_schema:
        # Tier B/C must include both a schema and an example shape.
        assert "Example shape" in system_content


async def test_json_schema_response_format_is_named_for_the_operation() -> None:
    gateway, transport = _gateway(CapabilityTier.A, [payload_json(PROBE)])
    await gateway.generate_deep_dive_probe(make_target(), messages())

    response_format = transport.requests[0].response_format
    assert response_format is not None
    assert response_format["json_schema"]["name"] == "generate_deep_dive_probe"
    assert response_format["json_schema"]["strict"] is True
    assert json.loads(json.dumps(response_format["json_schema"]["schema"]))


async def test_normalization_count_is_per_operation() -> None:
    gateway, _ = _gateway(CapabilityTier.C, [f"```json\n{_GOOD}\n```"])
    await gateway.generate_deep_dive_probe(make_target(), messages())

    counts = gateway.normalization_counts
    assert counts[next(iter(counts))] >= 0
    assert sum(counts.values()) == 1

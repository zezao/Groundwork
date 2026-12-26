"""Shared fakes and canned provider-shaped payloads for gateway tests."""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence

from groundwork.llm_gateway import (
    CapabilityTier,
    ModelMessage,
    ModelTarget,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
    TransportResponse,
)

CANARY_KEY = "sk-canary-0099-do-not-log-this-key"
CANARY_PROMPT = "CANDIDATE-PROMPT-CANARY: my private design notes"

PROBE = {
    "concern_id": "concern_cache",
    "title": "Cache invalidation",
    "question_text": "How does the design invalidate a cached entity after a write?",
}
FOLLOWUP = {
    "question_text": "What happens on a cache miss during a read-after-write?",
    "close_probe": False,
}
JUDGE = {
    "criteria": [
        {
            "criterion_id": "criterion_scaling",
            "status": "pass",
            "rationale": "The candidate explains horizontal scaling.",
            "evidence": [],
            "strengths": [],
            "gaps": [],
            "improvements": [],
        }
    ]
}
CLARIFICATION = {
    "answer": "The problem states 10,000 requests per second.",
    "supporting_fact_ids": ["fact_traffic"],
}


def payload_json(payload: dict[str, object]) -> str:
    return json.dumps(payload)


def make_registry(tier: CapabilityTier) -> ProviderRegistry:
    return ProviderRegistry(
        schema_version=1,
        providers=[
            ProviderEntry(
                provider_id="test",
                display_name="Test Provider",
                litellm_model_prefix="test/",
                credential_fields=["api_key"],
                allow_custom_base_url=True,
                default_base_url="https://api.example.test",
                default_capability_tier=tier,
                models=[
                    ProviderModel(
                        model_id="m",
                        display_name="Test Model",
                        capability_tier=tier,
                    )
                ],
            )
        ],
    )


def make_target() -> ModelTarget:
    return ModelTarget(
        provider_id="test",
        model="m",
        api_key=CANARY_KEY,
        base_url="https://api.example.test/v1",
    )


def messages() -> tuple[ModelMessage, ...]:
    return (
        ModelMessage(role="system", content="You are the interviewer."),
        ModelMessage(role="user", content=CANARY_PROMPT),
    )


class FakeTransport:
    """A canned transport that records every request."""

    def __init__(
        self, responses: Iterable[str | TransportResponse | Exception]
    ) -> None:
        self._responses = list(responses)
        self.requests = []

    async def complete(self, request: object) -> TransportResponse:
        self.requests.append(request)
        if not self._responses:
            raise AssertionError("FakeTransport ran out of canned responses")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, TransportResponse):
            return item
        return TransportResponse(content=item)


async def no_sleep(_seconds: float) -> None:
    return None


def payloads_for_operation(operation: str) -> dict[str, object]:
    if operation == "clarification":
        return CLARIFICATION
    if operation == "probe":
        return PROBE
    if operation == "followup":
        return FOLLOWUP
    if operation == "judge":
        return JUDGE
    raise ValueError(operation)


def message_contents(request: object) -> list[str]:
    return [message.content for message in request.messages]  # type: ignore[attr-defined]


def all_requests_text(requests: Sequence[object]) -> str:
    parts: list[str] = []
    for request in requests:
        parts.extend(message_contents(request))
    return "\n".join(parts)

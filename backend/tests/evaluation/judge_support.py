"""Canned judge gateway and payload builders for evaluation tests (spec §15).

No test contacts a real provider. The gateway is the real implementation over a
canned transport, and the evaluation target resolver is injected, so the tests
exercise the same service the running app uses. The canned output cites real
artifacts from the standard seeded design so tier-1 anchoring passes; helpers let
a test inject an unanchored item, a missing criterion, or malformed output.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from groundwork.evaluation.schemas import EvaluatorInfo, SubmissionDisclosure
from groundwork.evaluation.service import EvaluatorPreview
from groundwork.llm_gateway import (
    CapabilityTier,
    ModelTarget,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
    TransportResponse,
)

CANARY_KEY = "sk-canary-judge-0123456789-do-not-log"

#: The eleven URL Shortener rubric criteria (spec §4, catalog profile).
CRITERION_IDS = (
    "scope.requirement_focus",
    "scope.nfr_measurability",
    "scope.assumptions_clarifications",
    "scope.capacity",
    "data.entities",
    "data.api_coverage",
    "data.contract_semantics",
    "arch.requirement_support",
    "arch.bottleneck_scaling",
    "arch.deep_dive_reasoning",
    "arch.consistency",
)

_EVIDENCE: dict[str, list[dict[str, Any]]] = {}


def _reference(artifact_type: str, artifact_id: str, field: str) -> dict[str, Any]:
    return {
        "reference": {
            "artifact_type": artifact_type,
            "artifact_id": artifact_id,
            "field": field,
        },
        "excerpt": None,
    }


_EVIDENCE.update(
    {
        "scope.requirement_focus": [
            _reference("requirement", "fr_create", "text")
        ],
        "scope.nfr_measurability": [_reference("nfr", "nfr_latency", "text")],
        "scope.assumptions_clarifications": [
            _reference("assumption", "assumption_read_heavy", "text")
        ],
        "scope.capacity": [_reference("estimate", "estimate_qps", "text")],
        "data.entities": [_reference("entity", "link", "name")],
        "data.api_coverage": [
            _reference("api_operation", "api_post_links", "path_or_name")
        ],
        "data.contract_semantics": [
            _reference("api_operation", "api_get_code", "path_or_name")
        ],
        "arch.requirement_support": [
            _reference("graph_node", "redirect_service", "label")
        ],
        "arch.bottleneck_scaling": [
            _reference("graph_node", "redirect_cache", "label")
        ],
        "arch.deep_dive_reasoning": [],
        "arch.consistency": [_reference("graph_node", "link_store", "label")],
    }
)


def make_registry() -> ProviderRegistry:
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
                default_capability_tier=CapabilityTier.B,
                models=[
                    ProviderModel(
                        model_id="m",
                        display_name="Test Model",
                        capability_tier=CapabilityTier.B,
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


def make_preview() -> EvaluatorPreview:
    return EvaluatorPreview(
        evaluator=EvaluatorInfo(
            kind="model",
            label="test/m",
            provider="test",
            model="m",
            capability_tier="B",
            calibration_status="unverified",
            verified=False,
            is_mock=False,
            notice="This model has not been checked against the calibration set.",
        ),
        disclosure=SubmissionDisclosure(
            external_request=True, provider_host="api.example.test"
        ),
    )


class FakeTransport:
    """A canned transport that records every request.

    With ``default_response`` set, an empty queue yields that response instead of
    failing, which keeps multi-submission tests concise. Tests that need a
    specific sequence still append responses.
    """

    def __init__(
        self,
        responses: Iterable[str | TransportResponse | Exception] = (),
        *,
        default_response: str | None = None,
    ) -> None:
        self.responses = list(responses)
        self.default_response = default_response
        self.requests: list[object] = []

    async def complete(self, request: object) -> TransportResponse:
        self.requests.append(request)
        if self.responses:
            item = self.responses.pop(0)
            if isinstance(item, Exception):
                raise item
            if isinstance(item, TransportResponse):
                return item
            return TransportResponse(content=item)
        if self.default_response is not None:
            return TransportResponse(content=self.default_response)
        raise AssertionError("FakeTransport ran out of canned responses")


async def no_sleep(_seconds: float) -> None:
    return None


def criterion(
    criterion_id: str,
    *,
    status: str = "pass",
    evidence: list[dict[str, Any]] | None = None,
    rationale: str | None = None,
) -> dict[str, Any]:
    return {
        "criterion_id": criterion_id,
        "status": status,
        "rationale": rationale or f"Reviewed {criterion_id} from the submitted artifacts.",
        "evidence": _EVIDENCE.get(criterion_id, []) if evidence is None else evidence,
        "strengths": [],
        "gaps": [],
        "improvements": [],
    }


def judge_payload(
    criteria: list[dict[str, Any]] | None = None,
) -> str:
    items = criteria if criteria is not None else [criterion(cid) for cid in CRITERION_IDS]
    return json.dumps({"schema_version": 1, "criteria": items})


def payload_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload)


def unanchored_evidence() -> list[dict[str, Any]]:
    """An evidence item whose excerpt does not occur in the cited field."""

    return [
        {
            "reference": {
                "artifact_type": "requirement",
                "artifact_id": "fr_create",
                "field": "text",
            },
            "excerpt": "this text does not appear anywhere in the requirement",
        }
    ]


def malformed_payload() -> str:
    return "{not valid json"

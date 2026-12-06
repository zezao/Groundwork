"""Manual real-provider smoke call.

This is the only live-provider path (spec §15): automated tests use a canned
transport, and a human runs this command with a key stored through the key-store
CLI and a provider/model selected through the settings CLI.

The call goes through :class:`groundwork.llm_gateway.LLMGateway` exactly like a
product operation, so it exercises the real gateway, registry, transport,
structured-output handling, and error sanitization. It prints the provider,
model, capability tier, endpoint, and a short answer, and it never prints the
API key.
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable

from groundwork.cli._common import build_settings_service
from groundwork.config import AppSettings, get_settings
from groundwork.llm_gateway import (
    GatewayError,
    LiteLLMTransport,
    LLMGateway,
    ModelMessage,
    ModelTransport,
    redact,
)
from groundwork.llm_gateway.registry import ProviderRegistry, get_registry
from groundwork.secrets import SecretStoreError
from groundwork.settings import SettingsError

_SYSTEM_PROMPT = (
    "You are a connectivity smoke test for Groundwork. Answer briefly. "
    "Return exactly one JSON object with an 'answer' string field and, "
    "optionally, a 'supporting_fact_ids' array. No Markdown fence, no commentary."
)
_USER_PROMPT = "What is 2 + 2? Put the numeric result in the answer field."


async def run_smoke(
    app_settings: AppSettings,
    transport: ModelTransport | None = None,
    *,
    registry: ProviderRegistry | None = None,
    out: Callable[[str], None] = print,
    err: Callable[[str], None] = print,
) -> int:
    """Run one real (or injected) gateway call and return a process status."""

    registry = registry or get_registry()
    engine, service = build_settings_service(app_settings)
    gateway = LLMGateway(
        transport if transport is not None else LiteLLMTransport(),
        registry,
        max_transport_attempts=1,
    )
    try:
        try:
            target = await service.resolve_target()
        except (SettingsError, SecretStoreError) as exc:
            err(f"smoke call failed: {exc}")
            return 2

        messages = (
            ModelMessage(role="system", content=_SYSTEM_PROMPT),
            ModelMessage(role="user", content=_USER_PROMPT),
        )
        try:
            result = await gateway.answer_clarification(
                target, messages, temperature=0.0, max_tokens=128
            )
        except GatewayError as exc:
            err(
                "smoke call failed: "
                f"{exc.public_message} (category={exc.category.value})"
            )
            return 1

        answer = redact(result.value.answer, (target.api_key,))
        endpoint = target.base_url or "(provider default endpoint)"
        out(
            "provider="
            f"{result.metadata.provider_id} "
            f"model={result.metadata.model} "
            f"tier={result.metadata.capability_tier.value} "
            f"duration_ms={result.metadata.duration_ms}"
        )
        out(f"endpoint={endpoint}")
        out(f"answer={answer}")
        return 0
    finally:
        await engine.dispose()


def main() -> int:
    return asyncio.run(run_smoke(get_settings()))


if __name__ == "__main__":
    sys.exit(main())

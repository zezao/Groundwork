"""Manual Deep Dive smoke command, exercised with an injected transport.

The real command is the Milestone 1 real-provider path; this test proves the
wiring and sanitization without contacting a provider (spec §15).
"""

from __future__ import annotations

from deep_dive_support import CANARY_KEY, FakeTransport, follow_up_payload, probe_payload

from groundwork.cli.smoke_deep_dive import run_smoke
from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.llm_gateway import get_registry
from groundwork.secrets import SecretStore
from groundwork.settings import SettingsService


async def _configure_deepseek(settings: AppSettings) -> None:
    engine = create_engine(settings)
    try:
        factory = create_sessionmaker(engine)
        secret_store = SecretStore(settings.secrets_dir)
        secret_store.save_api_key("deepseek", CANARY_KEY)
        await SettingsService(factory, get_registry(), secret_store).set_active(
            "deepseek", "deepseek-chat"
        )
    finally:
        await engine.dispose()


async def test_smoke_runs_a_probe_and_a_follow_up(
    migrated_settings: AppSettings,
) -> None:
    await _configure_deepseek(migrated_settings)
    transport = FakeTransport([probe_payload(), follow_up_payload()])
    lines: list[str] = []

    status = await run_smoke(
        migrated_settings,
        transport,
        registry=get_registry(),
        out=lines.append,
        err=lines.append,
    )

    text = "\n".join(lines)
    assert status == 0, text
    assert "provider=deepseek" in text
    assert "model=deepseek-chat" in text
    assert "tier=B" in text
    assert "hypothetical=True" in text
    assert "action=follow_up" in text
    assert "follow_up=" in text
    assert CANARY_KEY not in text
    assert len(transport.requests) == 2

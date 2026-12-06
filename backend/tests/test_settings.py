"""Non-secret settings and target resolution (spec §8, §10.1, §11).

Settings live in SQLite; configured status is derived from secret files. The
resolved ``ModelTarget`` carries the per-call credential but must never expose it
through ``repr`` or serialization.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.llm_gateway import (
    CapabilityTier,
    ProviderEntry,
    ProviderModel,
    ProviderRegistry,
    get_registry,
)
from groundwork.models import AppSetting
from groundwork.secrets import SecretNotFound, SecretStore
from groundwork.settings import (
    InvalidSettingsValue,
    NotConfiguredError,
    SettingsService,
)

CANARY_KEY = "sk-canary-settings-0099"


@pytest.fixture
async def session_factory(
    migrated_settings: AppSettings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(migrated_settings)
    try:
        yield create_sessionmaker(engine)
    finally:
        await engine.dispose()


@pytest.fixture
def secrets(migrated_settings: AppSettings) -> SecretStore:
    return SecretStore(migrated_settings.secrets_dir)


@pytest.fixture
def service(
    session_factory: async_sessionmaker[AsyncSession], secrets: SecretStore
) -> SettingsService:
    return SettingsService(session_factory, get_registry(), secrets)


async def test_active_selection_roundtrip(service: SettingsService) -> None:
    assert (await service.get()).has_active_selection is False

    await service.set_active("deepseek", "deepseek-chat")

    settings = await service.get()
    assert settings.active_provider_id == "deepseek"
    assert settings.active_model == "deepseek-chat"
    assert settings.has_active_selection is True


async def test_active_selection_persists_across_services(
    session_factory: async_sessionmaker[AsyncSession], secrets: SecretStore
) -> None:
    await SettingsService(session_factory, get_registry(), secrets).set_active(
        "deepseek", "deepseek-reasoner"
    )

    reloaded = SettingsService(session_factory, get_registry(), secrets)

    assert (await reloaded.get()).active_model == "deepseek-reasoner"


async def test_model_prefix_is_normalized(service: SettingsService) -> None:
    await service.set_active("deepseek", "deepseek/deepseek-chat")

    assert (await service.get()).active_model == "deepseek-chat"


async def test_unknown_provider_is_rejected(service: SettingsService) -> None:
    with pytest.raises(InvalidSettingsValue):
        await service.set_active("nope", "model")


async def test_unknown_model_is_rejected_for_a_known_provider(
    service: SettingsService,
) -> None:
    with pytest.raises(InvalidSettingsValue):
        await service.set_active("deepseek", "not-a-registered-model")


async def test_custom_provider_accepts_an_arbitrary_model(
    service: SettingsService,
) -> None:
    await service.set_active("custom", "openai/gpt-4o")

    assert (await service.get()).active_model == "openai/gpt-4o"


async def test_evaluation_override_uses_active_provider_when_omitted(
    service: SettingsService,
) -> None:
    await service.set_active("deepseek", "deepseek-chat")

    await service.set_evaluation_override(None, "deepseek-reasoner")

    settings = await service.get()
    assert settings.evaluation_provider_id is None
    assert settings.evaluation_model == "deepseek-reasoner"


async def test_evaluation_override_can_name_a_provider(service: SettingsService) -> None:
    await service.set_evaluation_override("deepseek", "deepseek-reasoner")

    settings = await service.get()
    assert settings.evaluation_provider_id == "deepseek"
    assert settings.evaluation_model == "deepseek-reasoner"

    await service.set_evaluation_override(None, None)
    assert (await service.get()).has_evaluation_override is False


async def test_evaluation_override_without_provider_requires_active_selection(
    service: SettingsService,
) -> None:
    with pytest.raises(NotConfiguredError):
        await service.set_evaluation_override(None, "deepseek-reasoner")


async def test_base_url_set_and_clear(service: SettingsService) -> None:
    await service.set_base_url("deepseek", "https://example.test/v1")

    assert (await service.get()).base_urls == {"deepseek": "https://example.test/v1"}

    await service.set_base_url("deepseek", None)

    assert (await service.get()).base_urls == {}


@pytest.mark.parametrize(
    "base_url",
    ["ftp://example.test", "https://", "not a url", "", "example.test"],
)
async def test_invalid_base_url_is_rejected(
    service: SettingsService, base_url: str
) -> None:
    with pytest.raises(InvalidSettingsValue):
        await service.set_base_url("deepseek", base_url)


async def test_base_url_is_rejected_for_a_provider_that_disallows_it(
    session_factory: async_sessionmaker[AsyncSession], secrets: SecretStore
) -> None:
    registry = ProviderRegistry(
        schema_version=1,
        providers=[
            ProviderEntry(
                provider_id="fixed",
                display_name="Fixed Endpoint",
                litellm_model_prefix="fixed/",
                credential_fields=["api_key"],
                allow_custom_base_url=False,
                models=[
                    ProviderModel(
                        model_id="m", display_name="M", capability_tier=CapabilityTier.B
                    )
                ],
            )
        ],
    )
    service = SettingsService(session_factory, registry, secrets)

    with pytest.raises(InvalidSettingsValue):
        await service.set_base_url("fixed", "https://example.test")


async def test_configured_status_is_derived_from_secret_files(
    service: SettingsService, secrets: SecretStore
) -> None:
    assert service.is_configured("deepseek") is False
    statuses = {status.provider_id: status for status in await service.status()}
    assert statuses["deepseek"].configured is False

    secrets.save_api_key("deepseek", CANARY_KEY)

    assert service.is_configured("deepseek") is True
    statuses = {status.provider_id: status for status in await service.status()}
    assert statuses["deepseek"].configured is True

    secrets.delete_api_key("deepseek")

    assert service.is_configured("deepseek") is False


async def test_resolve_target_reads_the_key_per_call_and_masks_it(
    service: SettingsService, secrets: SecretStore
) -> None:
    await service.set_active("deepseek", "deepseek-chat")
    secrets.save_api_key("deepseek", CANARY_KEY)

    target = await service.resolve_target()

    assert target.provider_id == "deepseek"
    assert target.model == "deepseek-chat"
    assert target.api_key == CANARY_KEY
    assert target.base_url == "https://api.deepseek.com"
    assert CANARY_KEY not in repr(target)
    assert CANARY_KEY not in target.model_dump_json()


async def test_resolve_target_uses_a_stored_base_url_override(
    service: SettingsService, secrets: SecretStore
) -> None:
    await service.set_active("deepseek", "deepseek-chat")
    await service.set_base_url("deepseek", "https://proxy.example.test/v1")
    secrets.save_api_key("deepseek", CANARY_KEY)

    target = await service.resolve_target()

    assert target.base_url == "https://proxy.example.test/v1"


async def test_resolve_target_honors_the_evaluation_override(
    service: SettingsService, secrets: SecretStore
) -> None:
    await service.set_active("deepseek", "deepseek-chat")
    await service.set_evaluation_override(None, "deepseek-reasoner")
    secrets.save_api_key("deepseek", CANARY_KEY)

    interviewer = await service.resolve_target()
    judge = await service.resolve_target(for_evaluation=True)

    assert interviewer.model == "deepseek-chat"
    assert judge.model == "deepseek-reasoner"


async def test_resolve_target_requires_a_stored_key(
    service: SettingsService,
) -> None:
    await service.set_active("deepseek", "deepseek-chat")

    with pytest.raises(SecretNotFound):
        await service.resolve_target()


async def test_resolve_target_requires_an_active_selection(
    service: SettingsService,
) -> None:
    with pytest.raises(NotConfiguredError):
        await service.resolve_target()


async def test_settings_rows_never_contain_the_key(
    service: SettingsService,
    secrets: SecretStore,
    session_factory: async_sessionmaker[AsyncSession],
    migrated_settings: AppSettings,
) -> None:
    secrets.save_api_key("deepseek", CANARY_KEY)
    await service.set_active("deepseek", "deepseek-chat")
    await service.set_base_url("deepseek", "https://api.deepseek.com")

    async with session_factory() as session:
        rows = (await session.scalars(select(AppSetting))).all()

    serialized = "\n".join(f"{row.key}={row.value}" for row in rows)
    assert CANARY_KEY not in serialized
    assert CANARY_KEY.encode() not in migrated_settings.database_path.read_bytes()


def test_credential_path_is_not_created_by_settings(
    service: SettingsService, secrets: SecretStore
) -> None:
    assert not secrets.credential_path("deepseek").exists()
    assert not Path(secrets.providers_dir).exists()

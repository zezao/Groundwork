"""Non-secret application settings (spec §8, §10.1, §11).

SQLite is the source of truth for the active provider and model, the optional
evaluation-model override, and per-provider base URLs. Whether a provider is
configured is deliberately *not* stored here: it is derived from the existence
of a valid credential file in :mod:`groundwork.secrets`.

``resolve_target`` is the one place that combines a stored selection with a
credential read. The key is fetched at call time, passed to the gateway in a
``ModelTarget`` whose ``repr``/dump exclude it, and never written back.
"""

from __future__ import annotations

from collections.abc import Sequence
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from groundwork.llm_gateway import ModelTarget
from groundwork.llm_gateway.registry import ProviderEntry, ProviderRegistry
from groundwork.models import AppSetting, utcnow
from groundwork.secrets import SecretStore

_ACTIVE_PROVIDER_KEY = "llm.active_provider_id"
_ACTIVE_MODEL_KEY = "llm.active_model"
_EVALUATION_PROVIDER_KEY = "llm.evaluation_provider_id"
_EVALUATION_MODEL_KEY = "llm.evaluation_model"
_BASE_URL_PREFIX = "llm.base_url."


class SettingsError(Exception):
    """A safe settings failure. Messages never contain a credential."""


class InvalidSettingsValue(SettingsError):
    """A provider, model, or base URL that the registry does not allow."""


class NotConfiguredError(SettingsError):
    """No active provider/model is selected yet."""


class LLMSettings(BaseModel):
    """The persisted, non-secret LLM selection."""

    model_config = ConfigDict(frozen=True)

    active_provider_id: str | None = None
    active_model: str | None = None
    evaluation_provider_id: str | None = None
    evaluation_model: str | None = None
    base_urls: dict[str, str] = Field(default_factory=dict)

    @property
    def has_active_selection(self) -> bool:
        return bool(self.active_provider_id and self.active_model)

    @property
    def has_evaluation_override(self) -> bool:
        return bool(self.evaluation_model)


class ProviderStatus(BaseModel):
    """Display-safe provider state for the CLI (and the future Settings screen)."""

    model_config = ConfigDict(frozen=True)

    provider_id: str
    display_name: str
    configured: bool
    is_custom: bool
    base_url: str | None
    models: tuple[str, ...]

    @property
    def endpoint(self) -> str | None:
        return self.base_url


class SettingsService:
    """Async read/write access to the non-secret LLM settings."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        registry: ProviderRegistry,
        secrets: SecretStore,
    ) -> None:
        self._session_factory = session_factory
        self._registry = registry
        self._secrets = secrets

    async def get(self) -> LLMSettings:
        values = await self._read_values()
        base_urls = {
            key[len(_BASE_URL_PREFIX) :]: value
            for key, value in values.items()
            if key.startswith(_BASE_URL_PREFIX) and value
        }
        return LLMSettings(
            active_provider_id=values.get(_ACTIVE_PROVIDER_KEY),
            active_model=values.get(_ACTIVE_MODEL_KEY),
            evaluation_provider_id=values.get(_EVALUATION_PROVIDER_KEY),
            evaluation_model=values.get(_EVALUATION_MODEL_KEY),
            base_urls=base_urls,
        )

    async def set_active(self, provider_id: str, model: str) -> None:
        provider = self._require_provider(provider_id)
        validated_model = self._validate_model(provider, model)
        async with self._session_factory() as session:
            await self._write(
                session,
                {
                    _ACTIVE_PROVIDER_KEY: provider.provider_id,
                    _ACTIVE_MODEL_KEY: validated_model,
                },
            )
            await session.commit()

    async def set_evaluation_override(
        self, provider_id: str | None, model: str | None
    ) -> None:
        if provider_id is None and model is None:
            async with self._session_factory() as session:
                await self._remove(
                    session, (_EVALUATION_PROVIDER_KEY, _EVALUATION_MODEL_KEY)
                )
                await session.commit()
            return
        if model is None or not model.strip():
            raise InvalidSettingsValue(
                "the evaluation override needs a model, or clear it entirely"
            )

        if provider_id is None:
            provider = self._require_active_provider(await self.get())
            values = {_EVALUATION_MODEL_KEY: self._validate_model(provider, model)}
            clear_provider = True
        else:
            provider = self._require_provider(provider_id)
            values = {
                _EVALUATION_PROVIDER_KEY: provider.provider_id,
                _EVALUATION_MODEL_KEY: self._validate_model(provider, model),
            }
            clear_provider = False

        async with self._session_factory() as session:
            await self._write(session, values)
            if clear_provider:
                await self._remove(session, (_EVALUATION_PROVIDER_KEY,))
            await session.commit()

    async def set_base_url(self, provider_id: str, base_url: str | None) -> None:
        provider = self._require_provider(provider_id)
        if not provider.allow_custom_base_url:
            raise InvalidSettingsValue(
                f"provider {provider.provider_id!r} does not allow a custom base URL"
            )
        key = f"{_BASE_URL_PREFIX}{provider.provider_id}"
        async with self._session_factory() as session:
            if base_url is None:
                await self._remove(session, (key,))
            else:
                await self._write(
                    session, {key: _validated_base_url(base_url)}
                )
            await session.commit()

    def is_configured(self, provider_id: str) -> bool:
        return self._secrets.is_configured(provider_id)

    async def status(self) -> list[ProviderStatus]:
        settings = await self.get()
        result: list[ProviderStatus] = []
        for provider in self._registry.providers:
            if not provider.enabled:
                continue
            result.append(
                ProviderStatus(
                    provider_id=provider.provider_id,
                    display_name=provider.display_name,
                    configured=self._secrets.is_configured(provider.provider_id),
                    is_custom=provider.is_custom,
                    base_url=self._effective_base_url(provider, settings),
                    models=tuple(model.model_id for model in provider.models),
                )
            )
        return result

    async def resolve_target(
        self,
        *,
        for_evaluation: bool = False,
        provider_id: str | None = None,
        model: str | None = None,
    ) -> ModelTarget:
        """Resolve a provider, model, base URL, and per-call credential.

        The key is loaded last, directly from the provider's credential file.
        It is never stored on the service instance.
        """

        if (provider_id is None) != (model is None):
            raise InvalidSettingsValue(
                "provider and model must be supplied together"
            )

        settings = await self.get()
        if provider_id is None or model is None:
            provider_id, model = self._selected_pair(settings, for_evaluation)

        provider = self._require_provider(provider_id)
        validated_model = self._validate_model(provider, model)
        api_key = self._secrets.load_api_key(provider.provider_id)
        return ModelTarget(
            provider_id=provider.provider_id,
            model=validated_model,
            api_key=api_key,
            base_url=self._effective_base_url(provider, settings),
        )

    @staticmethod
    def _selected_pair(
        settings: LLMSettings, for_evaluation: bool
    ) -> tuple[str, str]:
        if for_evaluation and settings.evaluation_model:
            provider_id = settings.evaluation_provider_id or settings.active_provider_id
            if provider_id:
                return provider_id, settings.evaluation_model
        if settings.active_provider_id and settings.active_model:
            return settings.active_provider_id, settings.active_model
        raise NotConfiguredError(
            "no active provider and model are configured; run the settings CLI"
        )

    def _require_active_provider(self, settings: LLMSettings) -> ProviderEntry:
        if not settings.active_provider_id:
            raise NotConfiguredError(
                "no active provider is configured; run the settings CLI"
            )
        return self._require_provider(settings.active_provider_id)

    def _require_provider(self, provider_id: str) -> ProviderEntry:
        provider = self._registry.find(provider_id)
        if provider is None:
            raise InvalidSettingsValue(f"unknown provider {provider_id!r}")
        if not provider.enabled:
            raise InvalidSettingsValue(f"provider {provider_id!r} is disabled")
        return provider

    @staticmethod
    def _validate_model(provider: ProviderEntry, model: str) -> str:
        if not isinstance(model, str) or not model.strip():
            raise InvalidSettingsValue("model must be non-empty text")
        candidate = model.strip()
        prefix = provider.litellm_model_prefix
        if not provider.is_custom and prefix and candidate.startswith(prefix):
            candidate = candidate[len(prefix) :]
        if not candidate:
            raise InvalidSettingsValue("model must be non-empty text")
        if not provider.is_custom:
            known = {entry.model_id for entry in provider.models}
            if candidate not in known:
                raise InvalidSettingsValue(
                    f"model {candidate!r} is not in the registry for provider "
                    f"{provider.provider_id!r}"
                )
        return candidate

    def _effective_base_url(
        self, provider: ProviderEntry, settings: LLMSettings
    ) -> str | None:
        if provider.allow_custom_base_url:
            override = settings.base_urls.get(provider.provider_id)
            if override:
                return override
        return provider.default_base_url

    async def _read_values(self) -> dict[str, str]:
        async with self._session_factory() as session:
            rows = await session.scalars(
                select(AppSetting).where(AppSetting.key.like("llm.%"))
            )
            return {
                row.key: row.value
                for row in rows
                if row.value is not None
            }

    @staticmethod
    async def _write(session: AsyncSession, values: dict[str, str]) -> None:
        for key, value in values.items():
            statement = (
                sqlite_insert(AppSetting)
                .values(key=key, value=value, updated_at=utcnow())
                .on_conflict_do_update(
                    index_elements=[AppSetting.key],
                    set_={"value": value, "updated_at": utcnow()},
                )
            )
            await session.execute(statement)

    @staticmethod
    async def _remove(session: AsyncSession, keys: Sequence[str]) -> None:
        await session.execute(delete(AppSetting).where(AppSetting.key.in_(keys)))


def _validated_base_url(base_url: str) -> str:
    if not isinstance(base_url, str) or not base_url.strip():
        raise InvalidSettingsValue("base URL must be non-empty text")
    candidate = base_url.strip()
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise InvalidSettingsValue(
            "base URL must be an absolute http or https URL with a host"
        )
    return candidate

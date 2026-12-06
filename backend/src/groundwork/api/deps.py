"""Shared HTTP dependencies: database, LLM gateway, and interview service."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import cast

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from groundwork.config import AppSettings
from groundwork.db import create_engine, create_sessionmaker
from groundwork.deep_dives.errors import DeepDiveNotConfiguredError
from groundwork.deep_dives.service import DeepDiveService
from groundwork.interview.errors import ClarificationNotConfiguredError
from groundwork.interview.service import InterviewService
from groundwork.llm_gateway import LiteLLMTransport, LLMGateway, ModelTarget, get_registry
from groundwork.secrets import SecretStore, SecretStoreError
from groundwork.settings import SettingsError, SettingsService

TargetResolver = Callable[[], Awaitable[ModelTarget]]


def _engine_for(request: Request) -> AsyncEngine:
    app = request.app
    engine = getattr(app.state, "engine", None)
    if engine is None:
        engine = create_engine(app.state.settings)
        app.state.engine = engine
        app.state.sessionmaker = create_sessionmaker(engine)
    return cast(AsyncEngine, engine)


def sessionmaker_for(request: Request) -> async_sessionmaker[AsyncSession]:
    _engine_for(request)
    return cast(async_sessionmaker[AsyncSession], request.app.state.sessionmaker)


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    factory = sessionmaker_for(request)
    async with factory() as session:
        yield session


def _settings_for(request: Request) -> AppSettings:
    return cast(AppSettings, request.app.state.settings)


def get_llm_gateway(request: Request) -> LLMGateway:
    """Return the app's gateway, creating the real LiteLLM transport lazily.

    Tests inject a gateway built on the canned transport through ``create_app``;
    the running application gets the real transport here and nowhere else.
    """

    gateway = getattr(request.app.state, "llm_gateway", None)
    if gateway is None:
        gateway = LLMGateway(LiteLLMTransport())
        request.app.state.llm_gateway = gateway
    return cast(LLMGateway, gateway)


def get_clarification_target_resolver(request: Request) -> TargetResolver:
    """Resolve the active interviewer provider/model/key for one request."""

    injected = getattr(request.app.state, "clarification_target_resolver", None)
    if injected is not None:
        return cast(TargetResolver, injected)

    async def resolve() -> ModelTarget:
        service = SettingsService(
            sessionmaker_for(request),
            get_registry(),
            SecretStore(_settings_for(request).secrets_dir),
        )
        try:
            return await service.resolve_target()
        except (SettingsError, SecretStoreError) as exc:
            raise ClarificationNotConfiguredError(str(exc)) from None

    return resolve


def get_interview_service(request: Request) -> InterviewService:
    return InterviewService(
        get_llm_gateway(request),
        get_clarification_target_resolver(request),
    )


def get_deep_dive_target_resolver(request: Request) -> TargetResolver:
    """Resolve the active interviewer provider/model/key for a Deep Dive."""

    injected = getattr(request.app.state, "deep_dive_target_resolver", None)
    if injected is not None:
        return cast(TargetResolver, injected)

    async def resolve() -> ModelTarget:
        service = SettingsService(
            sessionmaker_for(request),
            get_registry(),
            SecretStore(_settings_for(request).secrets_dir),
        )
        try:
            return await service.resolve_target()
        except (SettingsError, SecretStoreError) as exc:
            raise DeepDiveNotConfiguredError(str(exc)) from None

    return resolve


def get_deep_dive_service(request: Request) -> DeepDiveService:
    return DeepDiveService(
        get_llm_gateway(request),
        get_deep_dive_target_resolver(request),
    )

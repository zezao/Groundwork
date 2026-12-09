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
from groundwork.evaluation.errors import EvaluationNotConfiguredError
from groundwork.evaluation.judge import JudgeRunner
from groundwork.evaluation.service import EvaluatorPreview, build_evaluator_preview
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


def get_evaluation_target_resolver(request: Request) -> TargetResolver:
    """Resolve the configured evaluation provider/model/key for one request.

    The optional evaluation-model override is honored here; the credential is
    read at call time and never stored on the gateway or the service.
    """

    injected = getattr(request.app.state, "evaluation_target_resolver", None)
    if injected is not None:
        return cast(TargetResolver, injected)

    async def resolve() -> ModelTarget:
        service = SettingsService(
            sessionmaker_for(request),
            get_registry(),
            SecretStore(_settings_for(request).secrets_dir),
        )
        try:
            return await service.resolve_target(for_evaluation=True)
        except (SettingsError, SecretStoreError) as exc:
            raise EvaluationNotConfiguredError(str(exc)) from None

    return resolve


def get_judge_runner(request: Request) -> JudgeRunner:
    return JudgeRunner(
        get_llm_gateway(request),
        get_evaluation_target_resolver(request),
    )


async def get_evaluator_preview(request: Request) -> EvaluatorPreview:
    """Describe the configured evaluator without loading a credential."""

    injected = getattr(request.app.state, "evaluator_preview", None)
    if injected is not None:
        return cast(EvaluatorPreview, injected)

    service = SettingsService(
        sessionmaker_for(request),
        get_registry(),
        SecretStore(_settings_for(request).secrets_dir),
    )
    try:
        settings = await service.get()
    except SettingsError:
        return build_evaluator_preview(
            provider_id=None, model=None, capability_tier=None, base_url=None
        )
    provider_id = settings.evaluation_provider_id or settings.active_provider_id
    model = settings.evaluation_model or settings.active_model
    provider = get_registry().find(provider_id) if provider_id else None
    if provider is None or not model or not service.is_configured(provider.provider_id):
        return build_evaluator_preview(
            provider_id=None, model=None, capability_tier=None, base_url=None
        )
    base_url = settings.base_urls.get(provider.provider_id) or provider.default_base_url
    return build_evaluator_preview(
        provider_id=provider.provider_id,
        model=model,
        capability_tier=provider.capability_tier(model).value,
        base_url=base_url,
    )

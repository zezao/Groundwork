"""Manual real-provider smoke call for the Phase 1 clarification operation.

CI never contacts a provider (spec §15). This command is the thin real-provider
path for Milestone 1: it creates (or reuses) a URL Shortener session, asks one
grounded clarification question through :class:`InterviewService`, and prints
the provider, model, capability tier, grounding state, and a redacted answer. It
never prints the API key or the prompt.
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable

from sqlalchemy import select

from groundwork.catalog import get_problem
from groundwork.cli._common import build_settings_service
from groundwork.config import AppSettings, get_settings
from groundwork.db import create_sessionmaker
from groundwork.interview.service import InterviewService
from groundwork.llm_gateway import (
    GatewayError,
    LiteLLMTransport,
    LLMGateway,
    ModelTransport,
    redact,
)
from groundwork.llm_gateway.registry import ProviderRegistry, get_registry
from groundwork.models import InterviewSession, utcnow
from groundwork.secrets import SecretStoreError
from groundwork.settings import SettingsError

DEFAULT_QUESTION = "How long are the short codes, and what characters may they use?"


async def run_smoke(
    app_settings: AppSettings,
    transport: ModelTransport | None = None,
    *,
    question: str = DEFAULT_QUESTION,
    registry: ProviderRegistry | None = None,
    out: Callable[[str], None] = print,
    err: Callable[[str], None] = print,
) -> int:
    """Run one real (or injected) grounded clarification and return a status."""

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
            err(f"clarification smoke failed: {exc}")
            return 2

        sessionmaker = create_sessionmaker(engine)
        async with sessionmaker() as db:
            session = await _session_for(db)
            interview = InterviewService(gateway, service.resolve_target)
            try:
                result, _status = await interview.answer_clarification(
                    db, session.id, question
                )
            except GatewayError as exc:
                err(
                    "clarification smoke failed: "
                    f"{exc.public_message} (category={exc.category.value})"
                )
                return 1
            except Exception as exc:  # noqa: BLE001 - CLI boundary
                err(f"clarification smoke failed: {_safe_message(exc)}")
                return 1

        answer = redact(result.answer, (target.api_key,))
        out(
            "provider="
            f"{result.provider} model={result.model} "
            f"tier={result.capability_tier} grounded={result.grounded}"
        )
        out(f"answer={answer}")
        out(f"supporting_fact_ids={','.join(result.supporting_fact_ids) or '(none)'}")
        return 0
    finally:
        await engine.dispose()


async def _session_for(db: object) -> InterviewSession:
    """Return an existing session or create a fresh URL Shortener session."""

    from sqlalchemy.ext.asyncio import AsyncSession

    assert isinstance(db, AsyncSession)
    existing = await db.scalar(
        select(InterviewSession).order_by(InterviewSession.updated_at.desc())
    )
    if existing is not None:
        return existing

    profile = get_problem("url-shortener")
    now = utcnow()
    session = InterviewSession(
        id=f"smoke-{now.timestamp():.0f}",
        problem_id=profile.problem_id,
        problem_version=profile.problem_version,
        knowledge_profile_id=profile.knowledge_profile_id,
        knowledge_profile_version=profile.knowledge_profile_version,
        rubric_id=profile.rubric_id,
        rubric_version=profile.rubric_version,
        interviewer_profile_id=profile.interviewer_profile_id,
        interviewer_profile_version=profile.interviewer_profile_version,
        current_phase=1,
        revision=0,
        created_at=now,
        updated_at=now,
    )
    db.add(session)
    await db.commit()
    return session


def _safe_message(exc: BaseException) -> str:
    from groundwork.interview.errors import InterviewError

    if isinstance(exc, InterviewError):
        return str(exc)
    return "an unexpected local error occurred"


def main() -> int:
    return asyncio.run(run_smoke(get_settings()))


if __name__ == "__main__":
    sys.exit(main())

"""Manual real-provider smoke call for the Deep Dive backend.

CI never contacts a provider (spec §15). This command is the thin real-provider
path for Milestone 1: it seeds (or reuses) a URL Shortener session with a small
design, starts a Deep Dive probe through :class:`DeepDiveService`, submits one
candidate response, and prints the sanitized outcome. It never prints the API
key, a prompt, or an unfiltered provider payload.
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import Callable

from sqlalchemy import select

from groundwork.catalog import get_problem
from groundwork.cli._common import build_settings_service
from groundwork.config import AppSettings, get_settings
from groundwork.contracts import (
    ApiInterfaceType,
    ApiOperation,
    EdgeProtocol,
    Entity,
    EntityField,
    FunctionalRequirement,
    GraphDocument,
    GraphEdge,
    GraphLayout,
    GraphNode,
    InteractionPattern,
    NodePosition,
    NodeRole,
    NonFunctionalRequirement,
    Priority,
    ProtocolKind,
    SnapshotArtifacts,
)
from groundwork.db import create_sessionmaker
from groundwork.deep_dives import DeepDiveError, DeepDiveService
from groundwork.llm_gateway import (
    GatewayError,
    LiteLLMTransport,
    LLMGateway,
    ModelTransport,
    redact,
)
from groundwork.llm_gateway.registry import ProviderRegistry, get_registry
from groundwork.models import DeepDiveProbeRecord, InterviewSession, utcnow
from groundwork.secrets import SecretStoreError
from groundwork.sessions.schemas import SaveArtifactsRequest, SaveGraphRequest
from groundwork.sessions.service import save_artifacts, save_graph
from groundwork.settings import SettingsError

DEFAULT_CANDIDATE_RESPONSE = (
    "The cache serves the hot key, but on a miss I would use single-flight so "
    "only one request loads the link store and the rest wait. I would also keep "
    "a short-lived local cache per redirect node so one Redis key or shard is "
    "not the only path for that code."
)


async def run_smoke(
    app_settings: AppSettings,
    transport: ModelTransport | None = None,
    *,
    candidate_response: str = DEFAULT_CANDIDATE_RESPONSE,
    registry: ProviderRegistry | None = None,
    out: Callable[[str], None] = print,
    err: Callable[[str], None] = print,
) -> int:
    """Run one real (or injected) probe and follow-up, returning a status."""

    registry = registry or get_registry()
    engine, settings_service = build_settings_service(app_settings)
    gateway = LLMGateway(
        transport if transport is not None else LiteLLMTransport(),
        registry,
        max_transport_attempts=1,
    )
    try:
        try:
            target = await settings_service.resolve_target()
        except (SettingsError, SecretStoreError) as exc:
            err(f"deep dive smoke failed: {exc}")
            return 2

        sessionmaker = create_sessionmaker(engine)
        async with sessionmaker() as db:
            session = await _session_for(db)
            await _seed_if_empty(db, session)
            deep_dives = DeepDiveService(gateway, settings_service.resolve_target)
            try:
                state, _status = await deep_dives.generate_probe(db, session.id)
                active_id = state.active_probe_id
                if active_id is None:
                    out(f"status={state.status} probe=(none)")
                    return 0
                probe = next(
                    item for item in state.probes if item.probe_id == active_id
                )
                record = await db.scalar(
                    select(DeepDiveProbeRecord).where(
                        DeepDiveProbeRecord.probe_id == active_id
                    )
                )
                versions = (
                    json.loads(record.versions_json) if record is not None else {}
                )
                out(
                    f"provider={versions.get('provider', target.provider_id)} "
                    f"model={versions.get('model', target.model)} "
                    f"status={state.status} "
                    f"tier={versions.get('gateway_capability_tier', 'unknown')}"
                )
                out(
                    f"probe concern={probe.concern_id} category={probe.category} "
                    f"hypothetical={probe.is_hypothetical}"
                )
                out(f"question={_safe(probe.question_text, target.api_key)}")

                state, _status = await deep_dives.submit_turn(
                    db, session.id, active_id, candidate_response
                )
            except (GatewayError, DeepDiveError) as exc:
                err(f"deep dive smoke failed: {_safe_message(exc)}")
                return 1
            except Exception as exc:  # noqa: BLE001 - CLI boundary
                err(f"deep dive smoke failed: {_safe_message(exc)}")
                return 1

        closed = next(
            item for item in state.probes if item.probe_id == active_id
        ).status.value == "completed"
        if closed:
            out("action=close_probe")
        else:
            follow_up = [
                turn
                for turn in state.turns
                if turn.probe_id == active_id and turn.operation.value == "follow_up"
            ]
            out("action=follow_up")
            if follow_up:
                out(f"follow_up={_safe(follow_up[-1].content, target.api_key)}")
        return 0
    finally:
        await engine.dispose()


async def _session_for(db: object) -> InterviewSession:
    """Return an existing URL Shortener session or create one."""

    from sqlalchemy.ext.asyncio import AsyncSession

    assert isinstance(db, AsyncSession)
    existing = await db.scalar(
        select(InterviewSession)
        .where(InterviewSession.problem_id == "url-shortener")
        .order_by(InterviewSession.updated_at.desc())
    )
    if existing is not None:
        return existing

    profile = get_problem("url-shortener")
    now = utcnow()
    session = InterviewSession(
        id=f"smoke-deep-dive-{now.timestamp():.0f}",
        problem_id=profile.problem_id,
        problem_version=profile.problem_version,
        knowledge_profile_id=profile.knowledge_profile_id,
        knowledge_profile_version=profile.knowledge_profile_version,
        rubric_id=profile.rubric_id,
        rubric_version=profile.rubric_version,
        interviewer_profile_id=profile.interviewer_profile_id,
        interviewer_profile_version=profile.interviewer_profile_version,
        current_phase=3,
        revision=0,
        created_at=now,
        updated_at=now,
    )
    db.add(session)
    await db.commit()
    return session


async def _seed_if_empty(db: object, session: InterviewSession) -> None:
    from sqlalchemy.ext.asyncio import AsyncSession

    assert isinstance(db, AsyncSession)
    document = GraphDocument.model_validate_json(session.graph_document_json)
    if document.nodes:
        return
    await save_artifacts(
        db, session.id, SaveArtifactsRequest(artifacts=_smoke_artifacts())
    )
    await save_graph(
        db,
        session.id,
        SaveGraphRequest(document=_smoke_graph(), layout=_smoke_layout()),
    )


def _smoke_artifacts() -> SnapshotArtifacts:
    return SnapshotArtifacts(
        functional_requirements=[
            FunctionalRequirement(
                id="fr_create",
                priority=Priority.P0,
                text="Users can create a short link from a long URL.",
            ),
            FunctionalRequirement(
                id="fr_redirect",
                priority=Priority.P0,
                text="Visitors are redirected to the original URL.",
            ),
        ],
        non_functional_requirements=[
            NonFunctionalRequirement(
                id="nfr_latency", text="p99 redirect latency stays under 100 ms."
            )
        ],
        entities=[
            Entity(
                id="link",
                name="Link",
                fields=[EntityField(name="code", type="string")],
                keys=["code"],
            )
        ],
        api_operations=[
            ApiOperation(
                id="api_get_code",
                interface_type=ApiInterfaceType.REST,
                method="GET",
                path_or_name="/{code}",
                supports_requirement_ids=["fr_redirect"],
            )
        ],
    )


def _smoke_graph() -> GraphDocument:
    return GraphDocument(
        nodes=[
            GraphNode(id="client", role=NodeRole.CLIENT, label="Browser"),
            GraphNode(
                id="redirect_service", role=NodeRole.SERVICE, label="Redirect Service"
            ),
            GraphNode(
                id="redirect_cache",
                role=NodeRole.CACHE,
                label="Redirect Cache",
                technology="Redis",
                annotations=["Cache-aside lookup for each code"],
            ),
            GraphNode(
                id="link_store",
                role=NodeRole.DATABASE,
                label="Link Store",
                annotations=["Unique code primary key"],
            ),
        ],
        edges=[
            GraphEdge(
                id="client_to_service",
                source_node_id="client",
                target_node_id="redirect_service",
                protocol=EdgeProtocol(kind=ProtocolKind.HTTP_REST),
                interaction_pattern=InteractionPattern.SYNCHRONOUS,
            ),
            GraphEdge(
                id="service_to_cache",
                source_node_id="redirect_service",
                target_node_id="redirect_cache",
                protocol=EdgeProtocol(kind=ProtocolKind.REDIS),
                interaction_pattern=InteractionPattern.SYNCHRONOUS,
            ),
            GraphEdge(
                id="service_to_store",
                source_node_id="redirect_service",
                target_node_id="link_store",
                protocol=EdgeProtocol(kind=ProtocolKind.SQL),
                interaction_pattern=InteractionPattern.SYNCHRONOUS,
            ),
        ],
    )


def _smoke_layout() -> GraphLayout:
    return GraphLayout(
        positions={
            "client": NodePosition(x=0.0, y=0.0),
            "redirect_service": NodePosition(x=220.0, y=0.0),
            "redirect_cache": NodePosition(x=440.0, y=-80.0),
            "link_store": NodePosition(x=440.0, y=80.0),
        }
    )


def _safe(text: str, api_key: str) -> str:
    return redact(text, (api_key,))


def _safe_message(exc: BaseException) -> str:
    if isinstance(exc, DeepDiveError):
        return str(exc)
    if isinstance(exc, GatewayError):
        return exc.public_message
    return "an unexpected local error occurred"


def main() -> int:
    return asyncio.run(run_smoke(get_settings()))


if __name__ == "__main__":
    sys.exit(main())

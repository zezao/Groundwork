"""FastAPI application factory.

The single-container deployment builds the frontend to static assets and serves
them from this application (spec §7). In development the Vite dev server runs
separately and proxies ``/api`` here.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .api.deps import TargetResolver
from .api.health import router as health_router
from .catalog.api import router as catalog_router
from .config import AppSettings, get_settings
from .deep_dives.api import router as deep_dives_router
from .interview.api import router as interview_router
from .llm_gateway import LLMGateway
from .sessions.api import router as sessions_router


def _frontend_dist(settings: AppSettings) -> Path:
    if settings.frontend_dist is not None:
        return settings.frontend_dist
    repo_root = Path(__file__).resolve().parents[3]
    return repo_root / "frontend" / "dist"


def create_app(
    settings: AppSettings | None = None,
    *,
    llm_gateway: LLMGateway | None = None,
    clarification_target_resolver: TargetResolver | None = None,
    deep_dive_target_resolver: TargetResolver | None = None,
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        settings.ensure_directories()
        yield
        engine = getattr(_app.state, "engine", None)
        if engine is not None:
            await engine.dispose()

    app = FastAPI(
        title="Groundwork",
        version="0.1.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.llm_gateway = llm_gateway
    app.state.clarification_target_resolver = clarification_target_resolver
    app.state.deep_dive_target_resolver = deep_dive_target_resolver
    app.include_router(health_router)
    app.include_router(catalog_router)
    app.include_router(sessions_router)
    app.include_router(interview_router)
    app.include_router(deep_dives_router)

    dist = _frontend_dist(settings)
    index = dist / "index.html"
    if index.is_file():
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False, response_model=None)
        async def serve_frontend(full_path: str) -> Response:
            if full_path.startswith("api/"):
                return JSONResponse({"detail": "Not Found"}, status_code=404)
            candidate = (dist / full_path).resolve()
            if full_path and candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(index)

    return app


app = create_app()

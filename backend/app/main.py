from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import applications, companies, exports, jobs, meta, platforms, searches, sessions
from .api import settings as settings_routes
from .config import Settings, get_settings
from .db import create_engine, create_sessionmaker
from .logging_config import setup_logging
from .scrapers import BrowserManager, build_adapters
from .services.broker import EventBroker
from .services.fts import ensure_fts_async
from .services.login import LoginManager
from .services.maintenance import mark_interrupted_runs
from .services.orchestrator import RunManager

VERSION = "0.1.0"


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    settings.ensure_dirs()
    setup_logging(settings)

    engine = create_engine(settings)
    sessionmaker = create_sessionmaker(engine)
    broker = EventBroker()
    browser = BrowserManager(settings)
    adapters = build_adapters(settings, browser)
    logins = LoginManager(settings)
    runs = RunManager(
        sessionmaker=sessionmaker,
        broker=broker,
        settings=settings,
        adapters=adapters,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await mark_interrupted_runs(sessionmaker)
        await ensure_fts_async(engine)
        try:
            yield
        finally:
            await runs.shutdown()
            await logins.shutdown()
            await browser.stop()
            await engine.dispose()

    app = FastAPI(
        title="TalentLink",
        description="Local-only job discovery. No applications are submitted.",
        version=VERSION,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    app.state.broker = broker
    app.state.browser = browser
    app.state.adapters = adapters
    app.state.runs = runs
    app.state.logins = logins

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for module in (
        meta,
        applications,
        companies,
        searches,
        jobs,
        platforms,
        sessions,
        settings_routes,
        exports,
    ):
        app.include_router(module.router, prefix="/api")

    _mount_frontend(app, settings)
    return app


def _mount_frontend(app: FastAPI, settings: Settings) -> None:
    dist = settings.frontend_dist
    if not dist.is_dir():
        return
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    root = dist.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        index = dist / "index.html"
        if not index.is_file():
            raise HTTPException(status_code=404, detail="Frontend build not found")
        return FileResponse(index)


app = create_app()

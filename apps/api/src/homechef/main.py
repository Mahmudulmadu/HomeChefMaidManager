"""FastAPI app factory. Run: uvicorn homechef.main:app"""

from __future__ import annotations

import logging
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session
from starlette.concurrency import run_in_threadpool

from . import __version__, cosmos_store, db
from .allowance import DailyAllowance, set_allowance
from .api import brief, budget, chat, core, demo, events, kitchen, memory, sathi, staff, tasks
from .config import Settings, set_settings
from .demo_state import DemoState, get_state, set_state
from .errors import ServiceError
from .llm import client as llm_client
from .llm.spend import SpendMeter, store_for
from .security import limiter
from .seed import seed

log = logging.getLogger("homechef")


def _fresh_cache_url(settings: Settings) -> str:
    """The Cosmos-mode working copy: a SQLite file recreated at every start."""
    path = Path(settings.cosmos_cache_path or Path(tempfile.gettempdir()) / "homechef-cosmos-cache.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        Path(f"{path}{suffix}").unlink(missing_ok=True)
    return f"sqlite:///{path.as_posix()}"


def create_app(settings: Settings | None = None, cosmos_container: Any | None = None) -> FastAPI:
    """Build the app. With COSMOS_ENDPOINT (or an injected container, in tests) Cosmos DB is the store."""
    settings = settings or Settings.from_env()
    set_settings(settings)
    use_cosmos = settings.use_cosmos or cosmos_container is not None
    cosmos_store.disable()
    db.init_engine(_fresh_cache_url(settings) if use_cosmos else settings.database_url)
    llm_client.reset(settings.daily_call_cap)
    limiter.reset()
    set_allowance(None)
    set_state(None)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        db.create_tables()
        if use_cosmos:
            container = cosmos_container or cosmos_store.connect(
                settings.cosmos_endpoint, settings.cosmos_key, settings.cosmos_database, settings.cosmos_container)
            cosmos_store.enable(container)
            with Session(db.get_engine()) as session:
                count = cosmos_store.load_into(session)
            log.info("loaded %d documents from Cosmos DB", count)
        meter = SpendMeter(settings.budget_usd, store_for(settings.database_url, use_cosmos))
        meter.load()  # the saved total: restarts and redeploys never reset the AI budget
        llm_client.set_meter(meter)
        log.info("AI budget: %.4f of %.2f USD used", meter.spent_usd, meter.budget_usd)
        visitors = DailyAllowance(store_for(settings.database_url, use_cosmos, name="llm-daily-usage"))
        visitors.load()  # saved too: scaling to zero does not give anyone a new allowance
        set_allowance(visitors)
        state = DemoState(store_for(settings.database_url, use_cosmos, name="demo-state"))
        state.load()
        set_state(state)
        with Session(db.get_engine()) as session:
            seeded = seed(session)
        if seeded or not state.seeded_on:
            log.info("seeded the demo household" if seeded else "demo data date recorded")
            state.mark_seeded()
        elif state.refresh_if_stale():
            log.info("fresh demo data for today")
        yield

    app = FastAPI(title="HomeChef API", version=__version__, lifespan=lifespan,
                  description="HomeChef AI API. Author: Md. Mahmudul Hasan.")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                       allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def _fresh_demo_day(request: Request, call_next: Any) -> Response:
        # DEMO_DAILY_RESET: the first API request of a new day starts from fresh sample data.
        if settings.demo_daily_reset and request.url.path.startswith("/api/") and get_state().is_stale():
            try:
                await run_in_threadpool(get_state().refresh_if_stale)
            except Exception:  # noqa: BLE001 - the request goes on with yesterday's data
                log.exception("daily demo refresh failed")
        return await call_next(request)

    @app.exception_handler(ServiceError)
    async def _service_error(_request: Request, exc: ServiceError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(cosmos_store.StoreWriteError)
    async def _store_error(_request: Request, _exc: cosmos_store.StoreWriteError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "The database is busy. Please try again."})

    @app.exception_handler(Exception)
    async def _unexpected(_request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error", exc_info=exc)
        return JSONResponse(status_code=500, content={"detail": "internal_error"})

    api = APIRouter(prefix="/api")
    api.include_router(core.public)
    api.include_router(core.router)
    api.include_router(kitchen.router)
    api.include_router(chat.router)
    api.include_router(staff.router)
    api.include_router(tasks.router)
    api.include_router(memory.router)
    api.include_router(events.router)
    api.include_router(budget.router)
    api.include_router(brief.router)
    api.include_router(sathi.router)
    api.include_router(demo.router)

    @api.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    def _api_not_found(path: str) -> None:
        raise HTTPException(status_code=404, detail="not_found")

    app.include_router(api)

    static_dir = Path(settings.static_dir)
    if static_dir.is_dir():
        # Mounted after the API routes; html=True serves index.html per folder and 404.html when missing.
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")
    else:
        log.info("static site not found at %s; serving the API only", static_dir)
    return app


app = create_app()

"""FastAPI application factory and process entry point."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ..adapters.cli.adapter import CLIAdapter
from ..adapters.mcp.adapter import MCPAdapter
from ..audit import AuditLog
from ..auth import Authenticator
from ..config import ConfigStore
from ..demo import router as demo_router
from ..errors import ToolOpsError
from ..evals.worker import Evaluator, drift_cycle
from ..policy import RateLimiter
from ..registry.db import Database
from ..registry.store import Registry
from ..settings import Settings
from .routes import Deps, router

log = logging.getLogger("toolops")


async def _probe_loop(app: FastAPI, interval: int) -> None:
    while True:
        await asyncio.sleep(interval)
        try:
            deps = app.state.deps
            findings = await drift_cycle(
                registry=deps.registry, evaluator=deps.evaluator
            )
            if findings:
                log.warning("drift findings recorded: %d", len(findings))
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # keep the sampler alive; never log payloads
            log.warning("periodic probe cycle failed: %s", type(exc).__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings.from_env()
    db = Database(settings.db_path)
    registry = Registry(db)
    config = ConfigStore(settings)
    adapters = {"mcp": MCPAdapter(config), "cli": CLIAdapter(config)}
    deps = Deps(
        registry=registry,
        config=config,
        adapters=adapters,
        evaluator=Evaluator(registry=registry, config=config, adapters=adapters),
        authenticator=Authenticator(settings.tokens_path),
        audit=AuditLog(settings.audit_key_path),
        limiter=RateLimiter(),
    )
    app.state.deps = deps
    app.state.settings = settings
    task = None
    if settings.probe_interval_seconds > 0:
        task = asyncio.create_task(_probe_loop(app, settings.probe_interval_seconds))
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        db.close()


app = FastAPI(
    title="Tool Ops gateway",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.include_router(router)
app.include_router(demo_router)


@app.exception_handler(ToolOpsError)
async def toolops_error_handler(request: Request, exc: ToolOpsError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
    return JSONResponse(
        status_code=exc.status, content=exc.envelope(exc.request_id), headers=headers
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    issues = [
        {"loc": ".".join(str(part) for part in err["loc"]), "msg": err["msg"]}
        for err in exc.errors()[:10]
    ]
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "invalid_request", "message": "request body is invalid", "detail": {"issues": issues}}},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    log.error("unhandled error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error", "message": "internal error"}},
    )


def main() -> None:
    import uvicorn

    settings = Settings.from_env()
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(app, host=settings.host, port=settings.port)

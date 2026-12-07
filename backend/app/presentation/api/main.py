"""FastAPI composition root for the local-only Painter/Critic application."""

import logging
import os
import re
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from fastapi import Path as PathParam
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field

from app.application.metrics import run_metrics
from app.application.run_tasks import RunTaskOwner
from app.application.runs import ActiveRunError, RunService
from app.config import ConfigurationError, Settings, load_run_request, load_settings
from app.domain.painting import MAX_ROUNDS, RunRequest
from app.infrastructure.agents.workflow import AdkPaintingEngine
from app.infrastructure.persistence.export import ExportNotReady, build_export
from app.infrastructure.persistence.seed import initialize_seed_store
from app.infrastructure.persistence.sqlite import CONVERSATION_KINDS, TERMINAL, SQLiteRunStore
from app.presentation.api.stream import image_url, stream_events

logger = logging.getLogger(__name__)
DEFAULT_OUTPUT = Path(__file__).resolve().parents[4] / "data" / "runs"
RunId = Annotated[str, PathParam(pattern=r"^[0-9a-f]{32}$")]
RoundNumber = Annotated[int, PathParam(ge=1, le=MAX_ROUNDS)]
MAX_CURSOR = 2**63 - 1
LOCAL_HOSTS = ("127.0.0.1", "localhost", "backend")


def local_browser_origin(origin):
    """Permit only loopback HTTP(S) browser origins, including the future Vite proxy."""
    try:
        parsed = urlsplit(origin)
        return (
            parsed.scheme in ("http", "https")
            and parsed.hostname in ("127.0.0.1", "localhost", "::1")
            and parsed.username is None
            and parsed.password is None
            and not parsed.path
            and not parsed.query
            and not parsed.fragment
            and (parsed.port is None or 1 <= parsed.port <= 65535)
            and origin == f"{parsed.scheme}://{parsed.netloc}"
        )
    except ValueError:
        return False


class LocalRequests:
    """Pure ASGI guard: do not wrap or buffer the SSE body."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def no_cache(message):
            if message["type"] == "http.response.start":
                headers = [
                    (key, value)
                    for key, value in message.get("headers", [])
                    if key.lower() != b"cache-control"
                ]
                message = {
                    **message,
                    "headers": [*headers, (b"cache-control", b"no-store")],
                }
            await send(message)

        headers = Request(scope).headers
        origins = headers.getlist("origin")
        if (
            len(origins) > 1
            or (origins and not local_browser_origin(origins[0]))
            or headers.get("sec-fetch-site") == "cross-site"
        ):
            response = JSONResponse({"detail": "Cross-site request rejected."}, status_code=403)
            await response(scope, receive, no_cache)
            return

        await self.app(scope, receive, no_cache)


class StartRun(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    subject: str = Field(min_length=1, max_length=2000)


class SafeRoute(APIRoute):
    """Return sanitized errors without reflecting provider exceptions or request input."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def route(request):
            try:
                return await handler(request)
            except (HTTPException, RequestValidationError):
                raise
            except KeyError:
                return JSONResponse({"detail": "Unknown run or round."}, status_code=404)
            except (ActiveRunError, ExportNotReady):
                return JSONResponse({"detail": "Run or export is not available."}, status_code=409)
            except Exception:
                logger.warning("Local API operation failed.")
                return JSONResponse(
                    {"detail": "Internal storage or execution error."}, status_code=500
                )

        return route


def public_round(row):
    return {
        **row,
        "image_url": image_url(row["run_id"], row["round_number"])
        if row["image_path"] and row["status"] != "error"
        else None,
    }


def parse_cursor(header, query, high_water):
    value = header if header is not None else query
    if value is None:
        return 0
    if not re.fullmatch(r"[0-9]{1,19}", value):
        raise HTTPException(422, "Invalid event cursor.")
    number = int(value)
    if number > MAX_CURSOR or number > high_water:
        raise HTTPException(422, "Event cursor is beyond the durable history.")
    return number


def create_app(
    *,
    settings: Settings | None = None,
    output_root: Path = DEFAULT_OUTPUT,
    seed_root: Path | None = None,
    allowed_hosts: tuple[str, ...] = LOCAL_HOSTS,
):
    @asynccontextmanager
    async def lifespan(app):
        configured = settings
        config_error = None
        execution_config_error = None
        try:
            app.state.run_defaults = load_run_request()
        except ConfigurationError as exc:
            app.state.run_defaults = RunRequest()
            config_error = execution_config_error = str(exc)
        if configured is None:
            try:
                configured = load_settings()
            except ConfigurationError as exc:
                name = exc.missing_setting
                if name in ("LEHMUS_API_KEY", "MODEL_ID", "API_BASE"):
                    config_error = config_error or f"Set {name} in the root .env or environment."
                else:
                    config_error = config_error or "Model configuration is unavailable."
        app.state.config_error = config_error
        app.state.execution_config_error = execution_config_error
        if config_error and config_error != "Model configuration is unavailable.":
            app.state.execution_config_error = config_error
        configured_seed = seed_root
        if configured_seed is None and os.environ.get("PAINTER_SEED_DATA_DIR"):
            configured_seed = Path(os.environ["PAINTER_SEED_DATA_DIR"])
        if configured_seed is not None:
            initialize_seed_store(output_root, configured_seed)
        store = SQLiteRunStore(output_root, configured.api_key if configured else "")
        try:
            store.reconcile()
        except ActiveRunError:
            # A CLI process may own the store. Read access is still supported.
            store.list_runs(limit=1)
        app.state.store = store
        app.state.owner = (
            RunTaskOwner(RunService(AdkPaintingEngine(configured, store.root), store))
            if configured and config_error is None
            else None
        )
        try:
            yield
        finally:
            if app.state.owner is not None:
                await app.state.owner.close()

    app = FastAPI(title="Agentic Painter", version="1.0", lifespan=lifespan)
    app.router.route_class = SafeRoute
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(allowed_hosts))

    app.add_middleware(LocalRequests)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, _exc):
        return JSONResponse({"detail": "Invalid request."}, status_code=422)

    @app.get("/api/health")
    def health():
        app.state.store.list_runs(limit=1)
        result = {"status": "ok", "model_configured": app.state.owner is not None}
        if app.state.execution_config_error is not None:
            result["configuration_error"] = app.state.execution_config_error
        return result

    @app.post("/api/v1/runs", status_code=202)
    async def start_run(body: StartRun, request: Request):
        if (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            raise HTTPException(415, "Use application/json.")
        try:
            run_request = replace(app.state.run_defaults, subject=body.subject)
        except ValueError:
            raise HTTPException(422, "Invalid subject.") from None
        if app.state.owner is None:
            raise HTTPException(
                503, app.state.config_error or "Model configuration is unavailable."
            )
        run_id = await app.state.owner.start(run_request)
        return {"run_id": run_id, "status": "queued", "max_rounds": MAX_ROUNDS}

    @app.post("/api/v1/runs/{run_id}/cancel", status_code=202)
    async def cancel_run(run_id: RunId):
        # Existence/status from storage; only the local API owner may cancel.
        run = app.state.store.get_run(run_id)
        if run["status"] in TERMINAL or app.state.owner is None:
            raise HTTPException(409, "Run is not cancellable.")
        app.state.owner.cancel(run_id)
        return {"run_id": run_id, "cancellation_requested": True}

    @app.get("/api/v1/runs")
    def list_runs(
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        offset: Annotated[int, Query(ge=0, le=MAX_CURSOR)] = 0,
    ):
        return {
            "items": app.state.store.list_runs(limit=limit, offset=offset),
            "limit": limit,
            "offset": offset,
        }

    @app.get("/api/v1/runs/{run_id}")
    def get_run(run_id: RunId):
        return app.state.store.get_run(run_id)

    @app.get("/api/v1/runs/{run_id}/rounds")
    def list_rounds(run_id: RunId):
        return [public_round(row) for row in app.state.store.list_rounds(run_id)]

    @app.get("/api/v1/runs/{run_id}/rounds/{number}")
    def get_round(run_id: RunId, number: RoundNumber):
        for row in app.state.store.list_rounds(run_id):
            if row["round_number"] == number:
                return public_round(row)
        raise HTTPException(404, "Unknown round.")

    @app.get(
        "/api/v1/runs/{run_id}/rounds/{number}/image",
        response_class=Response,
        responses={
            200: {"content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}}
        },
    )
    def get_image(run_id: RunId, number: RoundNumber):
        png = app.state.store.read_image(run_id, number)
        return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.get(
        "/api/v1/runs/{run_id}/events",
        response_class=StreamingResponse,
        responses={
            200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}},
            204: {"description": "Terminal event history is already drained."},
        },
    )
    async def events(
        run_id: RunId,
        request: Request,
        last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
        after: Annotated[str | None, Query()] = None,
    ):
        store = app.state.store
        status, high_water = store.event_window(run_id)
        cursor = parse_cursor(last_event_id, after, high_water)
        if status in TERMINAL and cursor == high_water:
            # HTTP 204 tells EventSource not to reconnect an already drained stream.
            return Response(status_code=204)
        return StreamingResponse(
            stream_events(store, run_id, cursor, request.is_disconnected),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/v1/runs/{run_id}/conversation")
    def conversation(run_id: RunId):
        return [
            event
            for event in app.state.store.raw_events(run_id)
            if event["kind"] in CONVERSATION_KINDS
        ]

    @app.get("/api/v1/runs/{run_id}/metrics")
    def metrics(run_id: RunId):
        store = app.state.store
        return run_metrics(*store.read_snapshot(run_id))

    @app.get(
        "/api/v1/runs/{run_id}/export",
        response_class=Response,
        responses={
            200: {
                "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}}
            }
        },
    )
    def export(run_id: RunId):
        data = build_export(app.state.store, run_id)
        return Response(
            data,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="painting-{run_id}.zip"',
                "Cache-Control": "no-store",
            },
        )

    return app


app = create_app()

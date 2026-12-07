# HTTP and event-stream interface

`main.py` creates the local FastAPI application and owns the shared store/task service in lifespan. `stream.py` streams durable event pages with stable cursors, heartbeats, reconnect and terminal draining. The API does not orchestrate turns directly.

Start from `backend/`:

```bash
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10 --no-access-log
```

Interactive OpenAPI: http://127.0.0.1:8000/docs. All endpoints are detailed in the [API reference](../../../../docs/API.md).

```bash
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS http://127.0.0.1:8000/api/v1/runs
```

A POST starts a real run only after durable allocation. A missing model configuration yields 503 for starts, not history reads; one active run per store yields 409 for conflicting starts. SSE replay uses Last-Event-ID and never fabricates model activity. Browser disconnect is independent from task lifetime. The explicit cancellation endpoint targets only the matching active task owned by this process.

The API is unauthenticated and local-only; keep Host/origin protections and loopback exposure. See [deployment](../../../../docs/DEPLOYMENT.md), [application](../../application/README.md) and [data model](../../../../docs/DATA_MODEL.md).

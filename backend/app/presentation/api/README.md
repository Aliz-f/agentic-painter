# HTTP and event-stream interface

**The local FastAPI service used by the browser.** It manages the shared store and background run tasks but leaves agent turn ordering to ADK.

## Contents

[1. Run the API](#1-run-the-api) · [2. Source files](#2-source-files) · [3. Run and stream behavior](#3-run-and-stream-behavior) · [4. Local security](#4-local-security)

---

<a name="run-the-api"></a>

## 1. Run the API

From `backend/`:

```bash
uv run --locked uvicorn app.presentation.api.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-graceful-shutdown 10 --no-access-log
```

Open http://127.0.0.1:8000/docs for interactive OpenAPI documentation.

### 1.1. Check the API

```bash
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS http://127.0.0.1:8000/api/v1/runs
```

See the [full API reference](../../../../docs/API.md).

---

<a name="source-files"></a>

## 2. Source files

| File | Purpose |
|---|---|
| `main.py` | FastAPI application, lifespan, shared store and task service |
| `stream.py` | Committed event pages, stable cursors, heartbeats, reconnection and terminal draining |

---

<a name="run-and-stream-behavior"></a>

## 3. Run and stream behavior

A POST allocates a durable run before starting real inference. Missing model configuration returns 503 for new starts, not history reads. Conflicting starts return 409.

SSE replays committed events using Last-Event-ID. It never invents activity. Browser disconnects do not stop the task. The cancellation endpoint targets only the matching active task owned by this process.

---

<a name="local-security"></a>

## 4. Local security

> [!IMPORTANT]
> The API is unauthenticated and local-only. Preserve Host/origin protections and loopback exposure.

See [deployment](../../../../docs/DEPLOYMENT.md), [application](../../application/README.md) and [data model](../../../../docs/DATA_MODEL.md).

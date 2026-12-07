# Local Docker Compose deployment

The application uses a two-service design in [ADR-005](decisions/ADR-005-local-docker-deployment.md) and [ADR-006](decisions/ADR-006-no-nginx.md). This is a local workstation application, not an Internet-facing production deployment.

```mermaid
flowchart LR
  B[Browser localhost 5173] --> F[Vite built UI and proxy]
  F -->|REST and SSE backend:8000| A[FastAPI Uvicorn]
  A --> D[Host data bind mount]
  A --> L[Lehmus via campus or VPN]
```

## Prerequisites and setup

Docker Engine with current Compose v2 plugin, and permission to run Docker. Use a current Engine release (28+ recommended for loopback port isolation). On Linux, ensure the existing repository data directory is writable by your user; stop any old native backend/frontend before using Compose. Do not copy a live SQLite database without its WAL or run two separate stores as if they were one.

From repository root:

```sh
mkdir -p data
# Only create .env if it does not exist. Never overwrite an existing secret.
test -f .env || cp .env.example .env
sh scripts/start.sh
docker compose ps
```

The startup script sets host UID/GID defaults (export explicit overrides if needed), starts Compose with `--wait`, and prints browser/API addresses only on success. Direct `docker compose up --build -d --wait` remains available with the usual Compose output, but does not print the custom banner. Open http://127.0.0.1:5173. For reading history no API key is required; leave the key blank for read-only mode. To generate actual artwork, configure a valid credential in the ignored root .env, connect to the campus network/VPN, and recreate the backend. The default model is Gemma 4 31B at the Lehmus API base. Compatible alternatives can be set locally if they support vision and tools. Never paste secrets into commands or share docker inspect/config output containing them. Compose interpolation uses exported environment variables first. Only the backend gets these settings; no key is baked into images or passed to frontend. The frontend is served as a built application by Vite preview, used only for local deployment.

The UID/GID override defaults to 1000:1000. The startup script defaults to your current user IDs; for direct Compose use, export `PAINTER_UID` and `PAINTER_GID` to match your host IDs; you may persist the non-secret values in .env. The startup script resolves these overrides and the data directory through Compose's interpolation environment, without sourcing .env as shell code or printing its contents. Do not run as root to bypass permission issues; fix ownership of your own data directory deliberately. The bind mount refuses to create a missing host path, preventing Docker from silently creating a root-owned data directory. On Docker Desktop check file-sharing permissions. Existing history is not migrated or copied: the default bind maps the same ./data directory to /app/data (database and runs). Docker mounts the committed `examples/seed-data/` read-only at `/app/seed-data`. Only a new store with no database or existing run files receives these examples. An existing empty database also counts as an existing store and is preserved. Optional PAINTER_DATA_DIR changes the complete store location, not only the PNG path.

## Operations

```sh
docker compose logs -f backend frontend
docker compose restart backend
docker compose up -d --force-recreate backend
docker compose down
```

Use restart for a process restart, recreate after environment changes. Stop/down may interrupt an active run, retaining committed evidence; use the UI Stop generation first when possible. A browser disconnect does not cancel. No automatic resume. Down removes containers/network, not host data; do not delete data/ unless deliberately deleting local history. Back up the entire data directory with both native and container processes stopped. The same store lock prevents simultaneous CLI/web execution.

To run the native CLI inside the same image, with the backend stopped or idle and valid model configuration:

```sh
docker compose run --rm --no-deps backend python -m app.main --subject "A friendly blue robot portrait"
```

This **starts real inference**, so use only when explicitly ready. Existing strict evidence verifiers can run without inference:

```sh
docker compose exec backend python -m app.verify_run /app/data/runs/RUN_ID --require-current-source --require-assignment
docker compose exec backend python -m app.validate_backend --run-id RUN_ID
```

Use a completed current-source reference-model run for strict validation. Older runs remain readable even when the source or reference configuration checks fail. The backend is not published to the host; host HTTP reads go through port 5173.

## Health, networking and troubleshooting

```sh
curl -fsS http://127.0.0.1:5173/api/health
docker compose ps
```

Healthy means local storage and API/proxy respond; model_configured only means configuration is present, not that credentials, VPN or remote model availability are valid. Check container DNS and TLS reachability without sending an inference request:

```sh
docker compose exec backend python -c "import socket; print(socket.getaddrinfo('api.lehmus-ai.oulu.fi', 443, type=socket.SOCK_STREAM))"
docker compose exec backend python -c "import socket, ssl; s=socket.create_connection(('api.lehmus-ai.oulu.fi',443),timeout=10); t=ssl.create_default_context().wrap_socket(s,server_hostname='api.lehmus-ai.oulu.fi'); print(t.version()); t.close()"
```

If these fail with VPN active, compare host DNS/routing with container routing; campus/VPN may not forward Docker bridge traffic. Use the existing native local launch as a fallback; do not expose the backend or disable TLS verification. Port 5173 conflict: stop old Vite or other local service. Backend unhealthy: inspect backend logs for data permission/configuration errors without posting secrets. No automatic model access in health checks.

## Validation

CI runs [Compose smoke test](../scripts/compose_smoke.py) on a fresh isolated temporary store. It checks automatic historical example initialization and the API's original images, conversation, metrics, events and exports without a model key. A separate local test-only backend then adds one offline fixture to the shared store. The Compose proxy must deliver the first live Critic review before the test releases the next model turn, then replay identical durable events after completion. It checks container health, exact host exposure, runtime dependency pins, source provenance, REST/SSE, original artifact downloads, no-key behavior and persistence without duplicate imports across down/up. Do not run the smoke test against your own data directory. The test harness assumes a free local port 5173 and Linux Docker Engine. No live model call is made; validate real VPN connectivity and model capabilities separately. Base images use explicit major/minor OS tags and pinned uv; dependency locks are exact, but base image tags may receive security updates rather than being digest-pinned.

## Execution settings

The root `.env` and exported environment configure the CLI and web API. Explicit CLI flags override their matching settings; exported variables override the file; unset values use domain defaults. Compose forwards every setting below to the backend only. Recreate the backend after changes; the API takes a configuration snapshot at startup, and invalid settings disable starts without removing read-only access. The 30-round cap and actual image requirements are fixed. The run-wide and per-turn budgets still interrupt or hand off according to existing policy.

The committed `.env.example` explicitly uses the maximum supported per-turn call limits (40/40/10). If these keys are omitted, native/Compose fallback limits remain 12/8/5. These are caps, not required numbers of calls; time, tool and handoff limits still apply. The other example values match the fallback defaults.

| Variable | Fallback if unset | Purpose |
|---|---:|---|
| `MAX_LLM_CALLS` | 900 | 1–3000; logical requests and separately total transport attempts |
| `RUN_TIMEOUT_SECONDS` | 1800 | 1–86400; total run |
| `ENABLE_BATCH` | true | true/false or 1/0 |
| `MAX_PAINTER_CALLS` | 12 | 1–40; initial Painter turn |
| `MAX_REFINEMENT_CALLS` | 8 | 1–40; refinement turn |
| `MAX_CRITIC_CALLS` | 5 | 1–10; Critic turn |
| `PAINTER_TURN_SECONDS` | 600 | 1–3600; initial Painter soft budget |
| `REFINEMENT_TURN_SECONDS` | 540 | 1–3600; refinement soft budget |
| `CRITIC_TURN_SECONDS` | 540 | 1–3600; Critic budget |
| `MODEL_REQUEST_SECONDS` | 510 | 1–3000; total logical request including retries/backoff |
| `MAX_PAINTER_TOOLS` | 80 | 1–300; outer tool calls per turn |
| `MAX_PAINTER_PRIMITIVES` | 100 | 1–300; initial turn primitives |
| `MAX_REFINEMENT_PRIMITIVES` | 50 | 1–300; refinement turn primitives |
| `MAX_REFINEMENT_CHANGE` | 0.25 | greater than 0, at most 1; changed pixel fraction |
| `MAX_MODEL_RETRIES` | 3 | 0–3 additional attempts |
| `MODEL_RETRY_BACKOFF_SECONDS` | 2 | 1–30; exponential backoff base |
| `MODEL_ATTEMPT_SECONDS` | 120 | 1–600; individual attempt, clipped to effective remaining deadline |

Timeouts are seconds. Retry settings bound the transport work, not the native agent loop. See [workflow](WORKFLOW.md) for retry semantics and validation.

All time values are seconds. The 510-second logical budget and fresh 120-second attempt limit fit one initial attempt and three retries, including 2/4/8-second backoff (494 seconds if every attempt times out). Configuration validation requires the full attempt and backoff sum plus at least one second of margin; each configured turn and run budget must be at least the logical request limit. This check is applied after resolving CLI/environment/file precedence. Inconsistent settings are rejected with an actionable setting name instead of silently preventing configured retries. Existing explicit values are not automatically replaced; update your local .env to use this profile. In an ongoing turn the remaining deadline can still shorten later requests. The Painter's existing-artwork preflight reserves one full attempt rather than the entire 510-second worst-case sequence, and can hand off earlier under other existing safeguards. This allows useful normal calls within the 10/9-minute turn targets without guaranteeing all retries for every late-turn request. A shorter attempt setting can interrupt otherwise successful slow inference. Backoff and Retry-After consume the same deadline; the earliest run/turn/request limit wins. The hard 30-round cap and 60-second turn grace remain fixed.

Check `/api/health` for invalid execution setting names and the Activity/Metrics inspector for provider attempts, retry decisions and errors. Configuration changes require backend recreation, not just a container restart. Provider authentication/authorization errors require credential/access correction; connectivity errors (including a remote disconnect) require host/container VPN, DNS and TLS checks; HTTP 408/429/500/502/503/504 and other classified transient connection/timeouts may recover if budget remains. Use one active run at a time; no automatic restart of a failed painting. Never paste the credential or raw environment output into logs or issue reports.

## First-call failure diagnosis

When no first Painter response arrives, do not immediately start another run. Check whether the configured model is available and supports image input and tool calling. Stop the active run if necessary; inspect the saved attempt events and terminal reason. Existing .env values override the new defaults, so edit only these settings if your file contains old values (preserve the key):

```dotenv
MAX_PAINTER_CALLS=40
MAX_REFINEMENT_CALLS=40
MAX_CRITIC_CALLS=10
MODEL_REQUEST_SECONDS=510
MODEL_ATTEMPT_SECONDS=120
PAINTER_TURN_SECONDS=600
REFINEMENT_TURN_SECONDS=540
CRITIC_TURN_SECONDS=540
RUN_TIMEOUT_SECONDS=1800
MAX_MODEL_RETRIES=3
MODEL_RETRY_BACKOFF_SECONDS=2
```

Connect to campus VPN and recreate the backend with `sh scripts/start.sh`. With a valid credential configured, explicitly run the no-completion metadata diagnostic inside Docker:

```sh
docker compose exec backend python -m app.connectivity
```

Or from backend/ in native mode: `uv run --locked python -m app.connectivity`. It checks DNS, TCP, certificate-verified TLS and authenticated GET /models. It sends no completion or painting request and never prints credentials or provider response bodies. It intentionally tests the direct network path; proxy-only configurations and providers without /models can fail this diagnostic even when inference is possible. A successful metadata response does not prove model inference, quota, vision or tool support. The existing `python -m app.probe` is an explicit real text inference diagnostic using the same four-attempt policy and safe attempt reporting as the workflow. It can consume provider quota and may run until the configured logical deadline; use after checking metadata and understanding any metadata-only endpoint limitation. The new timeout defaults are engineering safeguards, not measured optimums.

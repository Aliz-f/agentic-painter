# Operational scripts

| Script | Usage from repository root |
|---|---|
| `start.sh` | `sh scripts/start.sh` — resolve Compose settings, set host ownership defaults, create data directory, build/start both containers, wait for health checks and print local addresses |
| `check_docs.py` | `python3 scripts/check_docs.py` — documentation presence, local links, conflict markers and accidental credential checks |
| `test_startup.py` | `python3 scripts/test_startup.py` — isolated startup and failure-propagation tests |
| `compose_smoke.py` | From `backend/`: `PYTHONPATH="$PWD" uv run --locked python ../scripts/compose_smoke.py` — isolated Compose/HTTP/SSE/persistence verification |

Compose smoke testing requires Docker, free local port 5173 and the locked backend environment. It uses a fresh temporary store and offline completion fixtures. Stop existing containers before the smoke test to avoid port conflicts. Never point it at personal run data. See [deployment](../docs/DEPLOYMENT.md) and [development](../docs/DEVELOPMENT.md).

# Operational scripts

**Small helpers for local startup, documentation checks and isolated testing.**

## Contents

[1. Start the project](#1-start-the-project) · [2. Check and test](#2-check-and-test)

---

<a name="start-the-project"></a>

## 1. Start the project

From the repository root:

```bash
sh scripts/start.sh
```

The script resolves Compose settings, sets host ownership defaults, creates the data directory, builds and starts both containers, waits for health checks and prints local addresses. See [deployment](../docs/DEPLOYMENT.md).

---

<a name="check-and-test"></a>

## 2. Check and test

| Script | Command and purpose |
|---|---|
| `check_docs.py` | `python3 scripts/check_docs.py` — required docs, links, conflicts, Mermaid sequence separators and accidental credentials |
| `test_startup.py` | `python3 scripts/test_startup.py` — isolated startup and failure-propagation tests |
| `compose_smoke.py` | From `backend/`: `PYTHONPATH="$PWD" uv run --locked python ../scripts/compose_smoke.py` — isolated Compose/HTTP/SSE/persistence verification |

> [!IMPORTANT]
> Compose smoke testing needs Docker, free local port 5173 and the locked backend environment. Stop existing containers to avoid conflicts. It uses a fresh temporary store and offline completion fixtures; never point it at personal run data.

See [development](../docs/DEVELOPMENT.md).

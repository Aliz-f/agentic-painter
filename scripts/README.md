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

## 3. Historical examples and delivery

The selection helper works only on the committed example bundle, not `data/`. The source archive is made from the exact clean checked-out Git commit, not the working directory. Release preparation does not invoke models or publish anything. Review raw logs, SQLite content and the original evidence for private information before approving distribution. The release-only README template is outside the runtime in `submission/README.md`.

From `backend/`:

```bash
uv run --locked python ../scripts/select_submission_seed.py
# Apply the explicitly displayed eight-run selection to the committed example directory:
uv run --locked python ../scripts/select_submission_seed.py --apply
```

Review and commit the selected snapshot, run tests and obtain review/CI approval before packaging the verified commit. Then, only after inspecting the private-data audit:

```bash
uv run --locked python ../scripts/prepare_submission.py --approve-data
```

The package is written outside the repository by default. Existing output directories are refused; no release is published. SHA256SUMS covers the source ZIP, all raw result files and the separate submission README.

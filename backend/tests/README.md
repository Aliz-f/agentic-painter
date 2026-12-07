# Backend tests

**Offline checks for the backend, including the actual native ADK workflow.** No test calls the remote model.

## Contents

[1. Run the tests](#1-run-the-tests) · [2. Test coverage](#2-test-coverage) · [3. How tests work](#3-how-tests-work)

---

<a name="run-the-tests"></a>

## 1. Run the tests

From `backend/` after `uv sync --locked`:

```bash
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
```

---

<a name="test-coverage"></a>

## 2. Test coverage

| Coverage | Test modules |
|---|---|
| Configuration, CLI, pinned dependencies | `test_config.py`, `test_run_configuration.py`, `test_main.py`, `test_model.py` |
| Canvas, drawing tools, batch validation | `test_canvas*.py`, `test_batch*.py`, geometry/replay tests |
| Agent instructions, tools and image binding | `test_painter.py`, `test_critic.py`, `test_vision.py`, demo and probe tests |
| Actual native loop, feedback, STOP and cap | `test_workflow.py`, `test_turn_policy.py`, `test_painter_quality.py` |
| Retry policy and real local adapter | `test_model_reliability.py`, `test_provider_http.py`, `test_provider_compatibility.py`, `test_connectivity.py` |
| Durable artifacts, crash recovery and verification | `test_persistence.py`, `test_evidence.py` |
| Local API, TCP/SSE, cancellation and export | `test_api.py`, `test_backend_tcp.py`, `test_backend_acceptance.py` |

---

<a name="how-tests-work"></a>

## 3. How tests work

Fixtures isolate environment variables and temporary stores. Native ADK tests replace external completions, not the native loop. The local HTTP adapter test sends only loopback traffic. Recorded tool payloads reproduce earlier failures without new provider calls.

Test-generated drawings are never presented as real model artwork. CI also verifies the preserved robot example.

See [testing](../../docs/TESTING.md) and [evidence validation](../../docs/BACKEND_VALIDATION.md).

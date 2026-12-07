# Backend tests

Run from `backend/` after `uv sync --locked`:

```bash
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
```

| Coverage | Test modules |
|---|---|
| Configuration, CLI, pinned dependencies | `test_config.py`, `test_run_configuration.py`, `test_main.py`, `test_model.py` |
| Canvas, drawing tools, batch validation | `test_canvas*.py`, `test_batch*.py`, geometry/replay tests |
| Agent instructions, tools and image binding | `test_painter.py`, `test_critic.py`, `test_vision.py`, demo and probe tests |
| Actual native loop, feedback, STOP and cap | `test_workflow.py`, `test_turn_policy.py`, `test_painter_quality.py` |
| Retry policy and real local adapter | `test_model_reliability.py`, `test_provider_http.py`, `test_provider_compatibility.py`, `test_connectivity.py` |
| Durable artifacts, crash recovery and verification | `test_persistence.py`, `test_evidence.py` |
| Local API, TCP/SSE, cancellation and export | `test_api.py`, `test_backend_tcp.py`, `test_backend_acceptance.py` |

Fixtures isolate environment variables and temporary stores. Native ADK tests replace external completion, not the native loop. The local HTTP adapter test sends only loopback traffic. Recorded tool payload fixtures reproduce concrete earlier failures without new provider calls. No test-generated drawing is presented as real model artwork.

The preserved robot example is independently checked by CI. See [testing](../../docs/TESTING.md) and [evidence validation](../../docs/BACKEND_VALIDATION.md).

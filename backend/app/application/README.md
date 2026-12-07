# Application services

The application layer coordinates run ownership and use cases independently of FastAPI and concrete agent implementation.

| File | Role |
|---|---|
| `painting.py` | Shared painting use case and engine contract |
| `runs.py` | Run service, durable queued reservation and exclusive owner lifetime |
| `run_tasks.py` | Asynchronous API-owned task, cancellation and shutdown cleanup |
| `metrics.py` | Observed counters and per-round metrics projected from committed data |

A run reserves its store before calling the engine. A duplicate start in that store conflicts; the owner releases the lock only after terminal cleanup. The browser can disconnect without interrupting execution. A cancellation is exceptional and non-successful, not an alternate Critic approval path.

```mermaid
flowchart LR
  A[CLI or API] --> R[Run service]
  R --> S[Store reservation]
  S --> E[Painting engine]
  E --> J[Durable journal]
  J --> M[Read-side metrics]
```

The application delegates actual turn ordering to the [agent workflow](../infrastructure/agents/README.md). See [persistence](../infrastructure/persistence/README.md) and [API](../presentation/api/README.md). Tests exercise the native CLI/API use cases, duplicate ownership, cancellation and recovery.

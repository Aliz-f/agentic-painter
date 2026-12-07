# Application services

**Coordinates painting runs without depending on the web framework or a particular agent implementation.**

## Contents

[1. What this layer does](#1-what-this-layer-does) · [2. How it works](#2-how-it-works) · [3. Source files](#3-source-files) · [4. Testing and related guides](#4-testing-and-related-guides)

---

<a name="what-this-layer-does"></a>

## 1. What this layer does

A run reserves the local store before calling the painting engine. A second start in the same store is rejected. The owner releases the lock after terminal cleanup.

The browser can disconnect without stopping the run. Cancellation interrupts execution; it does not count as Critic approval.

---

<a name="how-it-works"></a>

## 2. How it works

```mermaid
flowchart LR
  A[CLI or API] --> R[Run service]
  R --> S[Store reservation]
  S --> E[Painting engine]
  E --> J[Durable journal]
  J --> M[Read-side metrics]
```

The [agent workflow](../infrastructure/agents/README.md) controls the actual turn order.

---

<a name="source-files"></a>

## 3. Source files

| File | Role |
|---|---|
| `painting.py` | Shared painting use case and engine contract |
| `runs.py` | Run service, durable queued reservation and exclusive owner lifetime |
| `run_tasks.py` | Asynchronous API-owned task, cancellation and shutdown cleanup |
| `metrics.py` | Observed counters and per-round metrics projected from committed data |

---

<a name="testing-and-related-guides"></a>

## 4. Testing and related guides

Tests cover CLI and API execution, duplicate starts, cancellation and recovery.

See [persistence](../infrastructure/persistence/README.md) and [API](../presentation/api/README.md).

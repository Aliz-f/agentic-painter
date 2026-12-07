# Functional and operational contracts

These are the implementation guarantees and their verification points.

| Capability | Contract | Validation |
|---|---|---|
| Agent roles | Two distinct native ADK LlmAgents with separate instructions and same configured model | Agent factories, native integration tests |
| Canvas | Persistent run-local 200×200 RGB image | Canvas and workflow tests |
| Drawing | Fourteen generic primitives plus bounded atomic batch, model selects operations | Tool schema, geometry, batch and native replay tests |
| Multimodal | Actual fresh image to Painter; exact saved PNG to Critic | Inline-data adapter and exact-byte/hash tests |
| Feedback | Structured strengths, issues, suggestions, decision; optional score | Review schema and next-turn context tests |
| Orchestration | ADK LoopAgent, Painter then Critic, validated Critic STOP or 30 rounds | Native STOP, CONTINUE, cap and ordering tests |
| Artifacts | Immutable numbered images and reviews, full visible conversation and ordered events | Evidence verifier, export and integrity tests |
| Standalone CLI | Subject/style/configuration, progress, distinct exit status | CLI and configuration tests |
| Local API | Start/read/cancel, ordered SSE and replay, original image and terminal ZIP | HTTP, TCP, process and API tests |
| Browser | Actual saved images, reviews, history, logs, metrics, scores, comparison | Typecheck, unit and offline browser acceptance |
| Failure semantics | No fabricated approval or successful cancellation/timeout | Retry, interruption, recovery and guard tests |
| Reproducibility | Python ≥3.11, ADK 2.14.1, LiteLLM 1.109.1, locked runtime requirements | Dependency and lock/export verification |

Operational boundaries: credentials remain local; one active run per store; local-only loopback access; durable restart recovery; no automatic resume or whole-turn retries; bounded transport and drawing limits; CI never performs remote inference.

```mermaid
flowchart LR
  C[Functional contracts] --> U[Unit tests]
  C --> N[Native ADK integration]
  C --> H[HTTP and browser tests]
  C --> V[Original artifact verification]
  V --> O[Manual visual observation]
```

Offline verification demonstrates software behavior, not real provider availability or objective artistic quality. See [testing](TESTING.md) and [evaluation](EVALUATION.md).

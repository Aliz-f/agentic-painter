# Agent infrastructure

The native Google ADK implementation. Both role factories create distinct `LlmAgent` instances sharing the configured LiteLLM model. The complete engine uses one ordered `LoopAgent` and one Runner invocation; standalone demos reuse the factories for isolated diagnostics.

| File | Responsibility |
|---|---|
| `model.py` | Build configured ADK LiteLlm instance |
| `painter.py` | Painter factory, bound tool adapter, validated drawing calls and corrections |
| `critic.py` | Immutable CriticInput, structured review validation, native STOP escalation |
| `workflow.py` | Run-local canvas/session, ordered loop, callbacks, deadlines and genuine review binding |
| `vision.py` | Strict actual 200×200 RGB PNG validation and inline image injection |
| `batch.py` | Scalar JSON batch decoding, narrow compatibility repair, allowlisted operations |
| `clipping.py` | Bounded geometric compatibility for eligible overflowing paths |
| `turn_policy.py` | Progress, repetition, drawing/reset and refinement pixel-change safeguards |
| `demo_context.py` | Standalone demo context and request-only history compaction |
| `reliability.py` | Deadline-bounded transport attempts, error categories, retry delay and safe reports |
| `trace.py` | Safe visible events, usage and secret redaction helpers |
| `workflow_journal.py` | Numbered artifacts, summaries and durable event publication |
| `evidence.py` | Internal verification, source/lock/prompt fingerprints and reference configuration checks |

```mermaid
sequenceDiagram
  participant L as Native ADK loop
  participant P as Painter
  participant X as Canvas
  participant C as Critic
  L->>P: Subject, feedback, fresh actual PNG
  P->>X: Validated tool calls
  X-->>P: Result and updated image
  P->>X: Save numbered PNG
  L->>C: Exact saved PNG
  C->>L: Validated CONTINUE or STOP
```

Drawing tools mutate only the run-local canvas. Reviews bind to the saved PNG hash and store feedback before requesting native exit. The reliability client retries a failed nonstreaming transport call only before ADK sees a response. Previously committed drawing operations are never replayed automatically. The earliest remaining deadline controls transport; successful model responses restore the enclosing watchdog.

Detailed references: [agent design](../../../../docs/AGENTS.md), [Painter](../../../../docs/PAINTER.md), [Critic](../../../../docs/CRITIC.md), [vision](../../../../docs/VISION.md), [workflow](../../../../docs/WORKFLOW.md), [configuration](../../../../docs/DEPLOYMENT.md). Role instructions are under [prompts](../../../prompts/README.md).

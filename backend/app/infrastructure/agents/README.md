# Agent infrastructure

**The native ADK agents and their painting workflow.** Both roles use distinct `LlmAgent` instances with the same configured LiteLLM model. Standalone demos reuse the factories for isolated checks.

## Contents

[1. How the agents work](#1-how-the-agents-work) · [2. Execution safeguards](#2-execution-safeguards) · [3. Source files](#3-source-files) · [4. Related guides](#4-related-guides)

---

<a name="how-the-agents-work"></a>

## 1. How the agents work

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

One native `LoopAgent` runs Painter then Critic, through one Runner invocation. The Painter modifies only its own run's canvas. The Critic reviews the exact saved PNG, and its feedback is tied to that image's hash. Feedback is stored before native STOP escalation.

---

<a name="execution-safeguards"></a>

## 2. Execution safeguards

The reliability client retries eligible failed nonstreaming transport calls before ADK sees a response. It never automatically repeats committed drawing operations.

The earliest remaining deadline controls transport. A successful response restores the enclosing watchdog. Drawing and refinement guards limit repeated operations, destructive resets and broad pixel changes.

---

<a name="source-files"></a>

## 3. Source files

| File | Responsibility |
|---|---|
| `model.py` | Build configured ADK LiteLlm instance |
| `painter.py` | Painter factory, bound tool adapter, validated drawing calls and corrections |
| `critic.py` | Immutable image input, validated reviews and native STOP |
| `workflow.py` | Run-local canvas/session, ordered loop, callbacks, deadlines and genuine review binding |
| `vision.py` | Strict actual 200×200 RGB PNG validation and inline image injection |
| `batch.py` | Read JSON batches, correct limited input errors and allow only supported operations |
| `clipping.py` | Limited clipping of eligible paths outside the canvas |
| `turn_policy.py` | Progress, repetition, drawing/reset and refinement pixel-change safeguards |
| `demo_context.py` | Standalone demo context and request-only history compaction |
| `reliability.py` | Attempt timeouts, error categories, retry delays and safe reports |
| `trace.py` | Safe visible events, usage and secret redaction helpers |
| `workflow_journal.py` | Numbered artifacts, summaries and durable event publication |
| `evidence.py` | Internal verification, source/lock/prompt fingerprints and reference configuration checks |

---

<a name="related-guides"></a>

## 4. Related guides

[Agent design](../../../../docs/AGENTS.md) · [Painter](../../../../docs/PAINTER.md) · [Critic](../../../../docs/CRITIC.md) · [Vision](../../../../docs/VISION.md) · [Workflow](../../../../docs/WORKFLOW.md) · [Configuration](../../../../docs/DEPLOYMENT.md) · [Role instructions](../../../prompts/README.md)

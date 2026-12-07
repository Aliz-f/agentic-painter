# Behavioral specification

Agentic Painter provides autonomous iterative digital drawing. A user supplies a subject (and optional style via CLI). Both agents use the same configured multimodal tool-capable model through Google ADK 2.14.1 and LiteLLM 1.109.1. The default model is Gemma 4 31B at the Lehmus OpenAI-compatible endpoint.

## Normal workflow

1. Create a fresh white 200×200 RGB canvas and run-local session.
2. Native ADK invokes the Painter, which receives the actual canvas image and calls generic drawing tools.
3. Save one immutable numbered PNG after the successful Painter turn.
4. Native ADK invokes the Critic with exactly those saved image bytes. Store structured feedback bound to its hash.
5. On CONTINUE, use latest feedback and the persistent canvas in the next Painter turn. On validated STOP, request native ADK exit.
6. If STOP never occurs, complete at 30 full Painter–Critic rounds.

```mermaid
flowchart TD
  I[Subject and fresh canvas] --> P[Painter tools]
  P --> S[Save round PNG]
  S --> C[Critic sees saved image]
  C --> D{Valid review}
  D -->|STOP| E[Completed: critic approved]
  D -->|CONTINUE at round 30| F[Completed: max rounds]
  D -->|CONTINUE before cap| P
  D -->|Unrecoverable error or limit| X[Unsuccessful terminal state]
```

There is no normal user approval, manual agent loop, minimum-round requirement, or score-triggered stop. The explicit cancellation control is an interruption. Timeout, invalid unrecovered review, call limit, lost session or storage failure is not successful completion.

## Execution and evidence

CLI and web share validated execution settings and the native engine. Four transport attempts at most per fresh nonstreaming request, with retryable failures only and bounded backoff; actual remaining deadlines take precedence. Previously committed drawing operations are not replayed. The Painter can hand off existing artwork to genuine Critic evaluation under bounded guards; no valid review may be fabricated.

The engine saves original PNGs, complete validated round reviews, visible conversation, ordered event records and summary. The persisted state, round number, saved hash, request image identity, review and terminal reason must agree. Older original records remain readable under their recorded schema; a current-source check is a separate stricter gate.

## User interfaces and scope

The standalone CLI is fully functional without the browser. The optional local web studio provides subject entry, history, live progress, selected-round image and feedback, conversation/metrics, subjective scores, same-run comparison, PNG/ZIP export and explicit cancellation. Local Compose uses frontend and backend only. No public hosting, authentication, separate DB server, manual drawing, automatic resume or arbitrary code execution by tools.

[Functional contracts](REQUIREMENTS.md) · [Architecture](ARCHITECTURE.md) · [Workflow](WORKFLOW.md) · [Configuration](DEPLOYMENT.md#execution-settings)

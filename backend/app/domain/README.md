# Domain contracts

**The shared rules and data types for a painting run.** `painting.py` is independent of ADK, storage and the UI.

## Contents

[1. Main contracts](#1-main-contracts) · [2. Validation](#2-validation) · [3. Successful results](#3-successful-results)

---

<a name="main-contracts"></a>

## 1. Main contracts

| Contract | Purpose |
|---|---|
| `RunRequest` | Immutable subject, style and execution settings |
| `RunResult` | Output directory, completed round count and successful stop reason |

The domain defines the fixed 30-round cap, default subject and fallback settings.

---

<a name="validation"></a>

## 2. Validation

`RunRequest` checks nonblank UTF-8 subjects, style length, booleans, integer limits, retries, backoff and the refinement fraction. Its `minimum_retry_seconds` adds the full attempts, exponential waits and one second of scheduling margin.

`load_run_request` in [config.py](../config.py) resolves settings and checks that request, turn and run deadlines work together.

---

<a name="successful-results"></a>

## 3. Successful results

Only `critic_approved` and `max_rounds` are successful reasons. Interruptions are recorded separately and raise instead of returning a successful result.

Use the shared CLI and API entry points rather than creating agents here. See [configuration](../../../docs/DEPLOYMENT.md#execution-settings) and [workflow](../../../docs/WORKFLOW.md).

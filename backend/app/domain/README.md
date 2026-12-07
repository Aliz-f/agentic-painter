# Domain contracts

`painting.py` defines the immutable framework-independent `RunRequest` and `RunResult`. The domain owns the 30-round constant, default subject, scalar validation and execution fallback values, not transport or UI logic.

- `RunRequest` validates nonblank UTF-8 subject, style length, booleans, integer limits, retry count/backoff and the refinement fraction. Its `minimum_retry_seconds` computes full attempts + exponential waits + one second scheduling margin.
- `load_run_request` in [config.py](../config.py) resolves user settings and enforces the cross-field request/turn/run deadline relationships.
- `RunResult` identifies the output directory, completed round count and successful reason (`critic_approved` or `max_rounds`). Interruptions are recorded separately and raise rather than masquerade as success.

Use the shared CLI and API entry points instead of creating agents here. See [configuration](../../../docs/DEPLOYMENT.md#execution-settings) and [workflow](../../../docs/WORKFLOW.md).

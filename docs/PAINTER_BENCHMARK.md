# Standalone Painter benchmarks

These opt-in diagnostics isolate the Painter's actual tool use, image input and rendering efficiency. They use the same role factory as the complete workflow but no Critic or multi-round loop. They make real model requests; run individually and inspect the output before retrying.

From `backend/` with provider access configured:

```bash
uv run --locked python -m app.painter_demo --subject "A red circle on a blue background" --snapshots
uv run --locked python -m app.painter_demo --subject "A mountain landscape at sunset with a reflective lake, pine trees and birds" --snapshots
uv run --locked python -m app.painter_demo --subject "A Japanese garden with a red arched bridge, cherry blossoms, a koi pond and bamboo" --snapshots
```

The default standalone budgets are 30 prepared model calls, 100 attempted outer tool calls and 300 seconds. Inspect `--help` for valid overrides; these are independent of the complete workflow's coordinated deadlines. `--no-batch` provides a primitive-only comparison. `--style` and `--feedback` provide optional explicit guidance. Do not compare timings if subjects, models, budgets or settings differ.

Outputs are under `data/painter-demos/<run_id>/`: original final painting on success, partial image on unsuccessful execution, visible conversation JSONL, summary and optional revision PNGs. Record terminal reason, elapsed time, model/tool counts, committed primitives, repeated operations, errors, correction count, available usage reports and image hashes. A completed single-agent demo does not establish Critic feedback-driven improvement; use `app.main` for that.

```mermaid
flowchart LR
  S[Subject] --> A[Native Painter diagnostic]
  A --> T[Validated drawing tools]
  T --> I[Observed PNG snapshots]
  A --> M[Actual timing and tool metrics]
  I --> R[Visual assessment]
  M --> R
```

See [Painter](PAINTER.md), [canvas](CANVAS.md) and [full workflow evaluation](EVALUATION.md).

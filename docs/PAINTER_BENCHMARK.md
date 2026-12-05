# Phase 05 — Final Painter quality benchmark

Run three single-agent diagnostics with the same configured course model and merged Phase 05 implementation (or its reviewed PR head). Do not modify the prompt or drawing engine between runs. Run sequentially, not concurrently. These are local provider calls and may consume quota. All commands below run from backend/ after uv sync --locked and campus/VPN connection. Batch stays enabled. No real provider requests in CI.

```mermaid
flowchart LR
  A[Pull Phase 05 and run offline checks] --> B[Easy geometry]
  B --> C[Medium sunset]
  C --> D[Hard Japanese garden]
  D --> E[Inspect final PNG and summary]
  E --> F{Technical and visual review}
  F -->|Accept| G[Record benchmark evidence]
  F -->|Issue| H[Targeted fix and repeat affected test]
```

## Easy — exact geometry and batch

    uv run --locked python -m app.painter_demo --subject "A red circle on a blue background" --style "Use draw_batch with a JSON array string containing two ordered operations" --max-llm-calls 12 --max-tool-calls 30 --timeout 120 --snapshots

Target: blue background, one filled red circle centered on the canvas, crisp or smooth edge, no unnecessary elements. Expect one successful batch with at least two committed operations (the model chooses exact geometry), natural completion, no errors. Compare to the previous simple diagnostic (14.92 seconds, one batch, two primitives).

## Medium — layered mountain sunset

    uv run --locked python -m app.painter_demo --subject "Create a beautiful mountain landscape at sunset. Include a large orange sun partially hidden behind distant mountains, a sky transitioning from deep purple at the top to warm orange near the horizon, three layers of mountains with different colors to create depth, a calm lake reflecting the sunset, dark pine trees in the foreground, and small birds flying across the sky." --style "A polished minimalist digital illustration with smooth gradients, harmonious warm colors, clean silhouettes, atmospheric perspective and balanced composition. Use filled shapes rather than excessive individual lines. Prefer ordered batch operations and inspect the canvas between batches." --max-llm-calls 40 --max-tool-calls 100 --timeout 400 --snapshots

Same prompt and limits as the previous completed sunset. Check all requested elements, distinct mountain layers, readable foreground, reflected colors and intentional silhouettes. Prior baseline: 6/6 outer tools, 5/5 batches, 24 batch primitives plus one individual primitive, 7 prepared requests, 101.9 seconds.

## Hard — Japanese garden

    uv run --locked python -m app.painter_demo --subject "Paint a peaceful Japanese garden during spring. A large cherry blossom tree stands on the left with a curved dark trunk, spreading branches and abundant pink blossoms. A traditional red arched wooden bridge crosses a turquoise koi pond in the center. Include two orange and white koi fish beneath the bridge, floating lily pads, scattered flower petals on the water, rounded stones along the pond, green grass, distant bamboo and soft morning sunlight. Create natural reflections of the bridge and tree in the pond." --style "Detailed stylized digital painting with elegant curved shapes, soft pastel colors, layered foliage, subtle shadows, smooth anti-aliased edges and atmospheric lighting. Establish the background and major objects first, then add highlights and small decorative details. Use efficient ordered batches wherever appropriate. Preserve previously successful elements while refining the scene." --max-llm-calls 60 --max-tool-calls 150 --timeout 600 --snapshots

Same prompt and limits as the earlier garden checkpoint. Check visibility of bridge and tree, contrasting foliage, fish and pond, reflections, depth and controlled lighting. Earlier partial checkpoint: 4/4 successful batches, 39 committed operations, 5 prepared requests, 161.6 seconds; image was washed out by late gradient. Compare visuals, not elapsed time against an incomplete run.

## Acceptance and evidence

For every run require final status completed / finished_turn, a changed PNG, readable summary, no unexpected exceptions, matching image/snapshot hashes, and a trace consistent with reported counts. Prefer zero tool errors, successful batches and no fallback; diagnose any errors rather than treating a recovery as a failure by itself. Verify progress snapshots and metrics; tokens may be unavailable from the provider. Compare prepared model calls, completed response timing, outer calls, committed primitive operations, corrections, unchanged tools, context characters and reported tokens where available. Do not confuse outer-call savings with token savings. Review subject coverage, composition, depth where relevant, silhouette clarity, palette, contrast, controlled lighting and omissions. Score each 0..2 if a repeatable manual rubric is useful (0 absent/poor, 1 partial, 2 good); don't score a simple geometry task on landscape depth. A completed run does not establish visual quality. One sample per difficulty is a smoke benchmark, not statistical proof of improvement. The future Critic performs independent visual evaluation. Keep the final painting.png, summary.json, conversation.jsonl and optional snapshots locally; share sanitized files for review. Do not commit credentials or raw model request data. Record final results in project state after review.

## Most recent baseline before the edge/efficiency fixes

| Test | Status | Outer tools | Batches | Committed primitives | Elapsed seconds | Reported total tokens |
|---|---|---:|---:|---:|---:|---:|
| Easy | completed | 1/1 | 1/1 | 2 | 15.922 | 7766 |
| Medium | completed | 10/12 | 8/10 | 39 | 274.032 | 74648 |
| Hard | running checkpoint | 11/11 | 11/11 | 105 | 386.42 | 82753 |

Two medium batches failed with polygon vertices 215 and 205; the adapter now handles these as bounded convex edge intersections. Hard checkpoint showed repeated redraws and poorly recognizable bridge geometry despite no tool errors. All three started within 18 seconds and overlapped, so sequential re-testing is particularly important; do not compare a running checkpoint's time against a completed run. Repeat the exact commands above with snapshots and batch enabled; wait for each terminal result before starting the next. Inspect correction_details for geometric clipping, repeated_primitive_operations, history_compaction_requests, max_omitted_tool_exchanges and original/sent history text sizes. A successful correction is not a tool failure. The goal is zero rejected batches for the observed edge geometry, more purposeful drawing, readable main objects and natural completion within limits. Do not expect a deterministic image, guaranteed token reduction or universal error-free tool selection. Current geometry and efficiency fixes benefit from further live evaluation; the owner authorized Phase 05 closure using existing completed live runs and passing regression tests.

Latest hard checkpoint (not terminal): 9/10 successful batches, 92 committed operations, 31 repeated operations, 496.115 s. Rejected batch 2 operation 3 contained polyline endpoint [-10,40]; targeted endpoint clipping now computes [0,35] without changing the engine bounds. The next batch recovered. Context compaction and finish_now guidance were observed; final outcome is unknown. Re-test the hard prompt after the targeted fix; use the actual terminal summary rather than a running checkpoint. Do not require all future malformed tool arguments to succeed.

Closure review: the full hard-run terminal outcome and a live replay of the final endpoint adapter are still outstanding. They are follow-up validation, not a mandatory merge gate for Phase 05. Existing successful live Painter and batch runs remain the basis for closure. Continue independent visual quality work in Phase 06/07.

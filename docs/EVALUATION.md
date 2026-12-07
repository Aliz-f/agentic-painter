# Artwork evaluation and limitations

## Reproducible real example

The bundled [friendly blue robot portrait](../examples/robot-portrait/README.md) is a completed real-model run recorded with `openai/jwwqblcgkizlhxjjbkcp`, ADK 2.14.1 and LiteLLM 1.109.1. The original exact subject, PNGs, reviews, full visible conversation, event trace and summary are in its directory.

| Observation | Round 1 | Round 2 |
|---|---|---|
| Image | ![Initial robot](../examples/robot-portrait/round_001.png) | ![Refined robot](../examples/robot-portrait/round_002.png) |
| Critic decision | CONTINUE | STOP |
| Subjective score | 6 | 10 |
| Painter tool invocations | 4 | 1 |
| Committed primitives | 18 | 2 |
| Painter elapsed seconds | 58.928 | 12.999 |
| Critic elapsed seconds | 8.957 | 8.346 |

Total recorded run time: 89.582 seconds; nine logical requests, two reviewed rounds, five drawing-tool invocations, 20 committed primitives. The final refinement changed 272 significant pixels (0.68% of the 40,000-pixel canvas). Review one requested a thicker curved mouth and clearer antenna. The actual second PNG shows the thicker curved smile and prominent antenna stem while preserving the original face, eyes, highlights and shadow. The correction is meaningful but small. The final image is a stylized geometric portrait, not a highly detailed illustration, and the Critic's score does not objectively certify quality.

The historical source fingerprint differs from the current backend and lacks newer endpoint/lock and attempt instrumentation fields. Its original artifacts are not altered. Offline internal verification passes; strict current-source/reference configuration checks are not claimed for this example. No historical retry counts are inferred from absent data.

## Observations from earlier experiments

Recorded results from earlier local real-model experiments (2026-12-05–06) illustrate how subject complexity affects execution. These figures come from earlier saved summaries, logs and recorded visual observations, not new runs on the current checkout. The original directories are not bundled here; unlike the robot example, they cannot all be independently re-verified from this repository.

| Subject / recorded run | Result | Reviewed rounds | Logical requests | Elapsed |
|---|---|---:|---:|---:|
| Red circle on blue, `276bb358709147b0925c79a47a9da1dc` | STOP/10 | 1 | 3 | 16.836 s |
| Mountain sunset, `c3fb31bf2c9a4eb69c25b6af1b8ddc0b` | CONTINUE/6 → STOP/9 | 2 | 22 | 289.014 s |
| Japanese garden, `fcf2eeb6ce85422598959f5f41fdda1c` | STOP/9 | 10 | 63 | 1230.836 s |
| Mountain sunset, `6e3a4b0d2c8b4d6893d28c734ac96012` | Interrupted, request timeout | 3 | 15 | 743.094 s |
| Japanese garden, `0cfc3b61c88f4ff7b1e2a740d315769b` | Interrupted, turn timeout | 2 | 17 | 656.702 s |

- The simple subject was quickly recognizable; a one-round STOP cannot demonstrate feedback-driven refinement.
- In the two-round landscape, foreground trees became tall dark masses and birds remained unclear despite a higher Critic score. Significant pixel change was recorded as 18.46%, below the 35% refinement limit. A pixel cap does not guarantee semantic improvement.
- In the ten-round garden, malformed/out-of-range operations were rejected atomically and an incomplete STOP review was recovered. Earlier original-bundle verification was recorded for this run, but its files are not included here. The final bridge, fish and reflections were visually simplified despite STOP/9.
- The interrupted runs show real execution costs and incomplete outcomes; they are not successful paintings. Original PNG bytes were unavailable for some earlier preview-based observations.

Broad opaque refinement could obscure previously successful features; multi-image previous/current context could cause the Critic to assess the wrong image; malformed batches and out-of-range points could waste requests. The runtime now binds the Critic to one current saved PNG, applies strict atomic tool validation with limited compatibility recovery, and bounds broad refinement. These safeguards cannot guarantee artistic judgment or model availability. Do not compare recorded timings as a controlled experiment: source revisions, settings, workloads and provider conditions differ.

## Run new experiments

Use a valid private credential and a model that supports actual image input and tool calling. For comparison with the bundled reference model, use the default model ID and endpoint. Alternate-model results should identify the actual model, not be labeled as reference-model runs. Check direct network/metadata access with `app.connectivity`, text response with `app.probe` and visual input with `app.vision_probe`. All except the metadata check consume inference quota.

Use the [12 example painting prompts](../examples/prompts.md) (four easy, four medium and four hard) in the Docker browser studio, or pass their exact text to `uv run --locked python -m app.main --subject "PROMPT"` from `backend/`. Run sequentially, not concurrently.

These prompts are a repeatable evaluation protocol, not claims that new runs have been executed. Keep exact subject/style/settings and record actual results. A simple subject may be approved in a single round; use a genuinely multi-round result to demonstrate refinement.

```mermaid
flowchart LR
  P[Exact prompt and configuration] --> R[Real completed run]
  R --> V[Original-file and HTTP verification]
  R --> I[Inspect every original image and review]
  V --> E[Measured evaluation]
  I --> E
```

For each run, record model, source fingerprint, terminal reason, number of rounds, actual elapsed time, logical requests, measured provider attempts/retries where available, tool counts/errors, Critic feedback and specific changes visible in subsequent PNGs. Evaluate completeness, visual clarity, composition, preservation of earlier strengths and actual application of feedback. Note regressions and discrepancies between subjective score and the pixels. Interrupted or failed runs can expose reliability limits but are not successful paintings.

Use [verification](BACKEND_VALIDATION.md). Preserve original files and never fabricate, redraw, or modify evidence. Current-source and reference-configuration verification are independent of artistic assessment.

## Additional historical subject experiments

The [preloaded history](../examples/README.md#4-preloaded-history) preserves original Muse-Glimmer experiments, including failed and interrupted executions. The eight distinct subjects include three one-round STOP results and five unsuccessful multi-round attempts. The original source fingerprint and older 35% refinement limit remain recorded. A separate submission guide presents the measured results and actual round comparisons; neither these records nor offline verification establishes successful final-source reference-model execution. The original curated Gemma robot example remains separate.

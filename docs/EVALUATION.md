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

Earlier recorded live landscape and garden experiments identified practical limitations: broad opaque refinement could obscure previously successful features; multi-image previous/current context could cause the Critic to assess the wrong image; malformed batches or out-of-range points could waste requests; and complex subjects sometimes received optimistic STOP scores despite ambiguous objects or reflections. The runtime now binds the Critic to a single current saved PNG, applies strict atomic tool validation with limited compatibility recovery, and bounds broad refinement. These protections improve software behavior, but cannot ensure artistic judgment or a successful response from a specific provider. Those earlier experimental directories are not bundled here, so their observations are contextual rather than independently re-verifiable examples.

## Run new experiments

Use a valid private credential and a model that supports actual image input and tool calling. For comparison with the bundled reference model, use the default model ID and endpoint. Alternate-model results should identify the actual model, not be labeled as reference-model runs. Check direct network/metadata access with `app.connectivity`, text response with `app.probe` and visual input with `app.vision_probe`. All except the metadata check consume inference quota.

From `backend/`, run sequentially, not concurrently:

```bash
uv run --locked python -m app.main --subject "A red circle on a blue background."
uv run --locked python -m app.main --subject "A mountain landscape at sunset with layered mountains, an orange sun, a reflective lake, pine trees and birds."
uv run --locked python -m app.main --subject "A peaceful Japanese garden with cherry blossoms, a red arched wooden bridge, a turquoise koi pond, fish, lily pads, stones, bamboo and reflections."
```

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

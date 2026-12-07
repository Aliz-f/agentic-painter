# Examples

## Painting prompts

See [12 example painting prompts](prompts.md) for four easy, four medium and four hard subjects to use in the CLI or browser studio. These are reusable inputs, separate from recorded artwork.

## Recorded example

The [robot portrait](robot-portrait/README.md) is a preserved real-model two-round run. Its original PNGs, structured feedback, conversation, events and summary are included. No generated test artifacts are mixed into this directory.

| Example | Round count | Outcome |
|---|---:|---|
| [Friendly blue robot](robot-portrait/README.md) | 2 | Critic STOP; smile and antenna strengthened |

To verify the original bundle from `backend/`:

```bash
uv run --locked python -m app.verify_run ../examples/robot-portrait
```

The original example is from an earlier source revision, so ordinary internal verification is appropriate; strict current-source/reference configuration checks are intended for new matching runs. See [evaluation](../docs/EVALUATION.md) for observations and additional experiment prompts. Do not edit historical PNGs, reviews or provenance to make a run appear current.

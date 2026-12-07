# Examples

**Reusable painting subjects and preserved real-model artwork.** Prompts are inputs, not generated results.

## Contents

[1. Painting prompts](#1-painting-prompts) · [2. Recorded example](#2-recorded-example) · [3. Verify the example](#3-verify-the-example)

---

<a name="painting-prompts"></a>

## 1. Painting prompts

Choose from [12 example painting prompts](prompts.md), grouped into four easy, four medium and four hard subjects. Use any prompt in the CLI or browser studio.

See [how to run the project](../README.md#3-run-the-project).

---

<a name="recorded-example"></a>

## 2. Recorded example

The [robot portrait](robot-portrait/README.md) preserves a real two-round run, including original PNGs, structured feedback, conversation, events and summary. No generated test artifacts are mixed into this directory.

| Example | Round count | Outcome |
|---|---:|---|
| [Friendly blue robot](robot-portrait/README.md) | 2 | Critic STOP; smile and antenna strengthened |

---

<a name="verify-the-example"></a>

## 3. Verify the example

From `backend/`:

```bash
uv run --locked python -m app.verify_run ../examples/robot-portrait
```

The original run predates the current source, so ordinary internal verification is appropriate. Strict current-source and reference-configuration checks are for new matching runs. Never change historical PNGs, reviews or provenance to make a run appear current.

See [evaluation](../docs/EVALUATION.md).

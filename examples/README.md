# Examples

**Reusable painting subjects and preserved real-model artwork.** Prompts are inputs, not generated results.

## Contents

[1. Painting prompts](#1-painting-prompts) · [2. Recorded example](#2-recorded-example) · [3. Verify the example](#3-verify-the-example) · [4. Preloaded history](#4-preloaded-history)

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

---

## 4. Preloaded history

`seed-data/manifest.json` identifies the recorded terminal runs and every original file by size and SHA-256. Eight primary subjects were selected in chronological order: geometric shapes, house, sailboat, robot, mountain sunset, owl, cactus and lighthouse. The initial delivery-branch snapshot also contained two later repeat experiments; the submission selection tool retains the eight primary runs in the distributable snapshot without touching personal runtime data or the earlier Git commit. The manifest is authoritative for the actual installed inventory.

All eight primary runs used the recorded `openai/Muse-Glimmer-30B-NVFP4` model and the earlier 35% refinement limit. This differs from the current default reference model and source. Three were completed, four interrupted and one failed; all retain their actual status and evidence. They are historical experiments, not proof of final-source reference-model acceptance. The separately curated Gemma robot example above is not one of these eight.

A fresh Docker store imports the validated snapshot automatically; users may view History, compare saved rounds and export terminal evidence without API access. Existing stores are preserved. To try the examples separately, use a new `PAINTER_DATA_DIR` and an unused local port environment (stop the existing Compose deployment first). Do not reset or delete your personal store.

From `backend/`, verify the bundled snapshot without inference:

```bash
uv run --locked python -c 'from pathlib import Path; from app.infrastructure.persistence.seed import validate_seed_store; print(len(validate_seed_store(Path("../examples/seed-data"))["runs"]))'
```

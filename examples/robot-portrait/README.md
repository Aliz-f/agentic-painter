# Friendly blue robot portrait

**A preserved two-round real-model run from an earlier source revision.** Run ID: `265395db76a742dcb500fd8d4e5e7ad9`.

## Contents

[1. Original subject](#1-original-subject) · [2. Artwork and feedback](#2-artwork-and-feedback) · [3. Recorded metrics and files](#3-recorded-metrics-and-files) · [4. Verification and limitations](#4-verification-and-limitations)

---

<a name="original-subject"></a>

## 1. Original subject

> A friendly blue robot portrait centered on a pale gray background, with a rounded square head, two glowing yellow eyes, a small top antenna, a smiling mouth, circular ear bolts, darker blue panel lines, metallic highlights, and a soft shadow.

---

<a name="artwork-and-feedback"></a>

## 2. Artwork and feedback

| Round 1 | Round 2 |
|---|---|
| ![Round 1](round_001.png) | ![Round 2](round_002.png) |
| CONTINUE, 6/10 | STOP, 10/10 |

```mermaid
flowchart LR
  R1[Round 1: initial portrait] --> C[Critic CONTINUE]
  C --> R2[Round 2: smile and antenna repair]
  R2 --> S[Critic STOP]
```

The first image establishes the robot silhouette, highlights, panel lines and yellow eyes. The mouth is weak against the horizontal panel line, and the antenna is small. The Critic requests a thicker curved smile and clearer antenna stem.

In round two, one successful batch adds a line and an arc. Both features visibly strengthen, while other parts are preserved. The change is localized: 272 significantly changed pixels (0.68%). The final score is subjective; the geometric portrait is intentionally simple.

---

<a name="recorded-metrics-and-files"></a>

## 3. Recorded metrics and files

| Recorded metric | Value |
|---|---:|
| Runtime | 89.582 seconds |
| Prepared model requests | 9 |
| Reviewed rounds | 2 |
| Successful drawing tool invocations | 5 |
| Committed primitives | 20 |

Original files: [first review](review_001.json), [second review](review_002.json), [conversation](conversation.log), [ordered events](events.jsonl), [summary](summary.json) and both 200×200 RGB PNGs above.

---

<a name="verification-and-limitations"></a>

## 4. Verification and limitations

Verify without credentials or network from `backend/`:

```bash
uv run --locked python -m app.verify_run ../examples/robot-portrait
```

The recorded model is `openai/jwwqblcgkizlhxjjbkcp`, with ADK 2.14.1 and LiteLLM 1.109.1. This is an authentic preserved earlier run, not a new experiment on current source. It predates newer endpoint/lock and transport evidence fields. Strict configuration/current-source checks are expected to reject it with the current checkout.

Internal verification checks consistency, not external provider authenticity or the subjective score. CI checks the original bundle without modifying it.

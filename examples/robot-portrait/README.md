# Curated robot portrait evidence

Run ID: `265395db76a742dcb500fd8d4e5e7ad9`

Subject: a friendly blue robot portrait with yellow eyes, antenna, smiling mouth, ear bolts, panel lines, highlights and shadow.

```mermaid
flowchart LR
  R1[Round 1: weak smile and antenna] --> C[Critic CONTINUE]
  C --> R2[Round 2: local smile and antenna repair]
  R2 --> S[Critic STOP]
```

Round 1 established every requested feature, but the mouth was a weak line and the antenna looked like a dot. Round 2 made those two localized changes while preserving the head, eyes, bolts, panel lines, highlights and shadow. The directory contains both original 200x200 RGB PNGs, validated reviews, full visible conversation, ordered event trace and summary.

Verify from `backend/` without credentials or network access:

    uv run --locked python -m app.verify_run ../examples/robot-portrait

The verifier confirms internal consistency. The bundle's fingerprint matched readiness source revision `8868b37`; `--require-current-source` succeeds at that revision but intentionally rejects the later offline-only batch compatibility delta. It does not certify external provider authenticity or make the subjective score objective.

CI checks this historical bundle with the ordinary offline verifier. The later `--require-assignment` option deliberately rejects it because the original run predates endpoint and lock metadata; do not modify those original records. It remains valid engineering-readiness evidence, not final-current-source delivery evidence. A new final delivery run must satisfy both strict flags and manual visual inspection.

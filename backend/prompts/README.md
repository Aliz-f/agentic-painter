# Agent instructions

**Separate instructions define what each agent can do and how they collaborate.**

## Contents

[1. Painter](#1-painter) · [2. Critic](#2-critic) · [3. Context and changes](#3-context-and-changes)

---

<a name="painter"></a>

## 1. Painter

[painter.txt](painter.txt) tells the Painter to inspect the actual canvas, choose generic multi-pixel tools, respect pixel geometry, apply the latest feedback, preserve useful content and finish with a concise visible summary.

The Painter can draw, but cannot end the whole loop successfully.

---

<a name="critic"></a>

## 2. Critic

[critic.txt](critic.txt) tells the Critic to evaluate the actual saved PNG against the subject, identify strengths and remaining issues, suggest achievable improvements and submit a validated STOP or CONTINUE decision.

The Critic can approve or request refinement, but cannot draw.

---

<a name="context-and-changes"></a>

## 3. Context and changes

Native ADK callbacks add run-specific context and actual PNGs. Source and effective instruction fingerprints are recorded in run provenance, so changes to these text files affect current-source verification.

Do not put secrets, subject-specific drawing recipes or invented results in these files. See [agent design](../../docs/AGENTS.md).

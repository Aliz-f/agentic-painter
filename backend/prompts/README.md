# Agent instructions

- [painter.txt](painter.txt): instructs the Painter to inspect the actual canvas, choose generic multi-pixel tools autonomously, respect pixel geometry, preserve successful content, apply the latest feedback, and finish a concise turn summary.
- [critic.txt](critic.txt): instructs the Critic to evaluate the actual saved image against the subject, identify strengths and remaining issues, propose specific achievable refinements, and submit a validated STOP or CONTINUE decision.

The roles are intentionally separate. The Painter has no loop-exit authority; the Critic has no drawing tools. The application adds run-specific context and actual PNGs through native ADK callbacks. Source and effective instruction fingerprints are recorded in run provenance, so changes to these text files affect current-source verification. Avoid embedding secrets, subject-specific drawing recipes, or invented visual results. See [agent design](../../docs/AGENTS.md).

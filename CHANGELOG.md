# Changelog

Notable changes are grouped by product capability.

## Unreleased

### Documentation
- Explain every environment setting, its accepted range or format, fallback and related execution constraints directly in the example configuration.
- Standardize all component README guides with plain language, numbered sections, dividers and consistent navigation while preserving commands and original run evidence.
- Illustrate the browser studio with seven original Figma design previews and explain the actual Activity, Feedback, Logs, Metrics, history, comparison and export behavior.
- Simplify the main guide and explain the nested execution hierarchy, timeout examples, and normal versus unsuccessful stopping conditions while retaining architecture decisions and all execution modes.
- Add twelve reusable example painting prompts grouped by visual complexity, with links from the main guide and evaluation methodology.
- Reorganize the root guide and illustrate system, layered backend, native agent loop, multimodal drawing, persistence, REST/SSE, deployment and termination behavior. Explain each accepted architecture decision and distinguish successful completion from runtime handoff and interruption.

### Added
- Validated first-start historical example initialization for Docker, with original artifacts, SQLite snapshot, no-key history access and preservation of existing stores.
- Reproducible release preparation helpers and a separate submission guide; historical experiment provenance remains unchanged.
- Native ADK Painter–Critic drawing with a persistent 200×200 RGB canvas, distinct role prompts, actual PNG input to both agents and validated feedback.
- Fourteen generic drawing primitives and atomic batching, with shape/effect controls and strict validation.
- Standalone CLI, text/vision probes, Painter/Critic diagnostics and original-file/HTTP evidence verification.
- Durable SQLite run metadata, immutable PNGs and reviews, full visible conversation, ordered events and terminal archive exports.
- Local FastAPI REST/SSE, React studio, run history, score chart, saved-round comparison, metrics, PNG downloads and explicit interruption.
- Two-container local Compose startup, health and isolated smoke checks.
- Standalone project and component documentation, configuration reference and reproducible artwork evaluation guide.

### Reliability
- Bounded tool argument recovery, current-turn context isolation, exact single-image Critic review and preservation of previous successful artwork.
- Correct the exact normalized-coordinate edge value, clarify arc direction for model tool use and tighten the default refinement pixel-change safeguard to 25% based on preserved experiment evidence.
- Independent provider-attempt timers, at most three retries, coordinated request/turn/run deadlines, safe status-aware diagnostics and durable attempt accounting.
- Validated environment precedence, configuration bounds, example/Compose consistency, process recovery and strict transport evidence checks.
- Scoreless review support and non-successful cancellation/failure semantics.
- Reproducible locked Python/npm dependencies and offline CI; preserved original robot example remains independently verifiable.

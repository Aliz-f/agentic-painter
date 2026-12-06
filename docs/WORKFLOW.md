# Phase 07 — Native Painter–Critic workflow

Scope: FR-01–11, T02–06 and T12, run-local parts of NFR-01/02/05/06/07. Phase 07 implementation in [PR #8](https://github.com/Aliz-f/agentic-painter/pull/8). Initial live runs exposed efficiency, preservation and Critic-quality weaknesses; subsequent completed multi-round runs and safeguards are recorded below. Owner authorized closure after final review and green CI; final-revision live verification remains a delivery task. No new dependencies or changes to frozen architecture. SQLite, restart recovery, REST/SSE and UI remain later phases.

```mermaid
sequenceDiagram
  participant A as Native ADK LoopAgent
  participant P as Painter
  participant J as Run journal
  participant C as Critic
  loop Up to 30 rounds
    A->>P: Current PNG and bounded feedback
    P->>P: Generic drawing tools
    P->>J: Save immutable round PNG
    A->>C: Exact saved PNG and prior feedback
    C->>J: Validated review and image hash
    alt STOP
      C->>A: Native exit_loop
    else CONTINUE
      C->>A: Finish turn
    end
  end
```

## Implementation

RunRequest and RunResult are framework-independent domain contracts. The application paint use case accepts a PaintingEngine port. AdkPaintingEngine composes fresh agents, canvas, session, and journal for each run. app.main is the CLI composition root. The root LoopAgent orders the existing Painter and Critic, max_iterations=30, and a single Runner.run_async invocation executes the workflow. Callbacks manage turn identity, snapshot creation and fresh image/context injection. Event iteration records visible output and validates persisted reviews and native escalation; it does not dispatch agent turns.

Each Painter completion saves one numbered PNG, re-reads those exact bytes and binds them to CriticInput. The complete review is validated against the current round and image hash and recorded before observing native loop exit. Latest review and bounded feedback remain in ADK state; all full reviews are saved in round artifacts. No binary image data enters textual session state. The bounded feedback copy prioritizes suggestions, then issues and strengths, then rationale, with a 4000-character maximum; full reviews are retained (subject to configured-secret redaction in artifacts). Request-only matched-tool-pair compaction targets 6000 Painter / 4000 Critic text characters, retaining at least two/one most recent eligible exchanges respectively. These are soft history targets, not hard provider token bounds; original and sent history sizes are recorded. Complete native session history and visible journal are not compacted.

The native cap is always 30, with no minimum and no score-based approval. Default run-wide model request budget is 900 and timeout is 3600 seconds; configurable limits protect against unbounded model work and are interruptions, not successful cap completion. Per-turn policy now bounds native execution. When a Painter reaches a limit with existing artwork, before_model_callback returns an explicitly runtime-authored final summary through native ADK, without another external model call. The regular after-agent callback saves the current PNG and the genuine Critic evaluates it. Forced handoff with an untouched white canvas instead interrupts as painter_no_artwork. A natural summary remains possible at any time. The Critic must produce a valid review; no runtime-generated approval or replacement review is permitted.

| Guard | Default | CLI override |
|---|---:|---|
| First Painter model requests | 12 | --painter-calls |
| Refinement Painter model requests | 8 | --refinement-calls |
| Critic model requests | 5 | --critic-calls |
| First Painter time target | 300 s | --painter-seconds |
| Refinement Painter time target | 180 s | --refinement-seconds |
| Critic time target | 150 s | --critic-seconds |
| In-flight model request / turn activity deadline | 150 s | --model-request-seconds |
| Outer drawing tool attempts per turn | 80 | --painter-tools |
| First Painter committed primitives | 100 | --painter-primitives |
| Refinement committed primitives | 50 | --refinement-primitives |
| Refinement cumulative significant pixel change | 35% | --refinement-change |

The native before-model boundary uses recent request latency to avoid starting another expensive Painter request near the turn target or the run deadline; reserves room for genuine Critic evaluation when possible. A reschedulable asyncio watchdog on the single Runner invocation enforces the earliest of global deadline, active model-request deadline and per-turn target plus 60 seconds grace. If an in-flight call or native activity hangs, cancellation interrupts the entire run (agent-specific request/turn timeout); it cannot safely resume the canceled ADK invocation. Cleanup callbacks must not overwrite the timeout, falsely save an incomplete turn or fabricate review. The watchdog is cooperative, not a guarantee against a blocked process, provider-side continued execution, or disk failure.

Five consecutive tool errors, three repeated/unchanged request-boundary image hashes or two successive repetition-heavy responses (at least half repeated committed primitives) trigger a bounded handoff. After an adapter-validation failure, the workflow temporarily removes batch from the next model request to encourage direct primitive recovery. The batch circuit breaker retains its existing two-consecutive-failure behavior. Complete, unambiguous transport envelopes can be removed or normalized before strict validation. The sole syntax-level compatibility rule restores a missing opening quote only when the token is an allowlisted drawing field name followed by `":`; strict JSON reparse, duplicate-key checks, schema validation and atomic canvas validation still follow. Unknown fields, incomplete structures and other malformed JSON remain rejected. All attempted valid-tool invocations are checked inside the existing serialized adapter. Invalid/unknown model tool attempts remain subject to model-call and time bounds. Three consecutive revisits of previously reviewed image hashes with CONTINUE interrupt as stalled_refinement after saving the current review; STOP and the native 30-round cap retain their existing priority. These are abnormal interruption policies, not additional successful termination rules.

At most two initial full-canvas base operations may precede all local drawing in round 1. Subsequent fills and near-opaque full-size rectangle/gradient resets are rejected before mutation, including in an atomic batch. During refinements, a forked canvas previews normalized operations with the same renderer; reject the whole operation/batch if the cumulative fraction of pixels with any RGB channel changed by more than 20 from the start-of-round image exceeds the configured limit. This protects broad areas, not semantic quality, and can reject a legitimate major repair; set --refinement-change 1 to disable the pixel budget for an intentional experiment (restart protection remains). The initial canvas is not subject to this pixel cap. Painter guidance now prioritizes recognizable features, small ordered batches and one or two local repairs per refinement. Critic checks requested features and relationships against actual pixels, including reflections, object legibility and scale; does not reward effort or a runtime handoff. No forced minimum rounds or score gate.

One active web run enforcement and restart reconciliation belong to Phase 08.

## Execute locally

Configure the existing root .env with course model settings and connect to university network/VPN. From backend/:

    uv sync --locked
    uv run --locked ruff check .
    uv run --locked ruff format --check .
    uv run --locked pytest
    uv run --locked python -m app.main --help
    uv run --locked python -m app.main --subject "A red circle on a blue background" --max-llm-calls 60 --timeout 600

Medium and hard live tests (run individually, inspect outputs before proceeding):

    uv run --locked python -m app.main --subject "A mountain landscape at sunset with layered mountains, an orange sun, a reflective lake, pine trees and birds."
    uv run --locked python -m app.main --subject "A peaceful Japanese garden with cherry blossoms, a red arched wooden bridge, a turquoise koi pond, fish, lily pads, stones, bamboo and reflections."

No live provider requests in hosted CI. Repeat the same prompts and style as the initial evidence below, sequentially rather than concurrently. The new defaults are engineering starting points, not experimentally validated optimal budgets. Real execution can be slow; low budgets may interrupt rather than finish. Optional --style, --output-dir and --no-batch are available. No manual interaction during normal rounds.

## Artifacts

    data/runs/<uuid>/
      round_001.png
      review_001.json
      round_002.png
      review_002.json
      conversation.log
      events.jsonl
      summary.json
      partial.png (only on running/unsuccessful runs)

Round images and reviews are immutable; summary and partial image are replaced atomically. The conversation log contains visible user data, agent text, tool calls/results and reviews as readable JSON lines. Events add monotonic sequence, UTC timestamp, round, turn lifecycle, request image hash, available usage metadata and context compaction counts. Runtime handoffs are distinct events and messages marked source=runtime_guard; summary includes active round/stage, Painter progress and per-round request counts, elapsed time, end reason, tool attempts/errors, committed primitives, repeats and significant pixel change. No hidden reasoning, raw provider requests, headers or image base64. Configured-secret redaction is targeted, not a general secret scanner; do not put unrelated secrets in task data. A normal completed status has critic_approved or max_rounds. Errors fail, timeouts/cancellation/model limits interrupt and preserve available evidence. A hard process kill or disk failure can leave running status; automatic recovery and transactional persistence are Phase 08.

## Acceptance

The deterministic test suite mocks only external LiteLLM completion and exercises actual native ADK. Verify immediate approval, two-round feedback, exact saved PNG identity, fresh Painter vision, 30 CONTINUE rounds, invalid review retry, explicit failure, budgets and timeout, run isolation and secret redaction. Initial CI passed documentation and lint but failed one journal formatting check. After correction, [code CI run 47569339686](https://github.com/Aliz-f/agentic-painter/actions/runs/47569339686) passed all jobs, including 300 tests on both uv 0.10.0 and 0.13.13 (14 new cases, 52 formatted Python files, 11 LoopAgent deprecation warnings per job). No warning suppression, pin changes or test weakening. Current-head CI must remain green before merge. Inspect first/middle/final images, feedback application, hashes, ordering, tool failures, actual latency, available token usage, preserved transcript and final reason. Record real results in this document and project state before owner-approved merge. The initial real two-agent execution has been observed; successful artistic refinement after hardening remains unverified.

## Initial live evidence (2026-12-05)

Owner provided summaries, event logs, conversation logs, reviews and WebP image previews for three actual Lehmus runs of the original Phase 07 implementation. Values below are from their files, not generated test data.

| Run ID | Subject | Terminal result | Time | Prepared model requests | Reviewed rounds |
|---|---|---|---:|---:|---:|
| 276bb358709147b0925c79a47a9da1dc | Red circle / blue | critic_approved, 10 | 16.836 s | 3 | 1 |
| 24f55975900944f2b98a9e654052841f | Mountain sunset | interrupted, timeout; last review CONTINUE/7 | 1800.037 s | 45 | 1 |
| 1ddc847abd6043d4901b501be87026c9 | Japanese garden | critic_approved, 9 | 1258.748 s | 31 | 1 |

All three reviewed-image hashes agree between summary, saved review and corresponding model-request event. Original PNG bytes were not provided (WebP previews only); do not claim independent exact PNG byte verification from these uploads. The easy run had two Painter requests, two successful tools and one Critic request. The medium run had 30 Painter requests, 31 successful outer tools/273 committed primitives (21 repeats) in round 1, then a genuine CONTINUE with actionable feedback. Round 2 had 14 prepared Painter requests, 13 tools (12 ok, one invalid polygon), 47 committed primitives (eight repeats), no second review before timeout. Preview shows excessive foreground tree enlargement and occlusion; approximately 45.6% of pixels differ by more than 20 in at least one channel between uploaded WebP round-1 and partial previews, not an exact measurement of original PNGs. The hard run had 30 Painter requests, 269 outer tools (263 ok, six batch errors), 274 committed primitives (11 repeats), five full background fills and one valid STOP review. Batch errors included malformed JSON with invented field text and trailing backticks, followed by attempts after fallback disabled batching. The Critic score of 9 appears overly generous given ambiguous fish/bridge/blossoms and weak reflections; this is a qualitative assessment, not a ground-truth score. Both complex first turns used ~30 model requests; median inter-request intervals were ~32 s (medium round 1), ~55 s (medium round 2) and ~38 s (hard), with medium round 2 maximum observed gap ~112 s. The medium and hard runs overlapped in time; cannot attribute latency to concurrency alone. Real refinement was attempted but no improved second image was reviewed. These observations motivate the new safeguards, not proof of their live effectiveness.

Hardening tests include native callback handoff, first/refinement caps, Critic invalid-retry cap, repeated/error handoff, empty canvas interruption, atomic restart and pixel budget checks, independent run state, time reserve, hung in-flight Painter/Critic cancellation and external cancellation. The 30-round harness uses distinct tiny edits so it tests the native cap independently of stagnation protection. Check current-head CI and repeat real local runs before requesting merge.


## Interim hardened retest (2026-12-06, Finnish local date)

Owner supplied terminal excerpts while medium and hard experiments were still running. Easy run 85a1206fd8314e188d1641cee874cf97 completed with one genuine STOP review after five model requests (four Painter, one Critic); two generic batch-shape errors triggered fallback. No score, timing, actual batch arguments, or PNG supplied for this run yet. Medium run 444a31d2680a432cb78a01c456bf2244 reached Painter request 10 with one malformed batch followed by eight successful batches; no terminal result supplied. Hard run 875f19dbdd014dff91b209e2a74ecf50 reached Painter request 9 after two malformed batches, successful drawing, and one blocked full-canvas restart. The restart guard behaved as designed. Do not treat these partial excerpts as completed hard/medium validation or infer the exact malformed payloads.

Targeted follow-up: distinguish empty, oversized and wrong-shape batches, report JSON parse line/column without echoing raw malformed input, and recover only a single unambiguous operation object, exact redundant operations-array wrapper or complete JSON code fence. Strict JSON decoding and atomic canvas validation are unchanged; unmatched fences, prose, malformed JSON, extra wrapper fields and oversized/empty drawing batches remain rejected. A genuinely empty array after committed net canvas progress triggers a bounded native Painter handoff for independent Critic review; it is not a successful drawing tool invocation or approval. Empty batches before any net progress remain errors with retry available. Shorter batch guidance (2–5 preferred, 1–20 supported), direct primitive recovery, explicit batch availability/latest error/progress in current request context and actionable restart rejection reduce needless retries. The two-consecutive-error fallback and all existing limits remain. [batch-fix CI run 47575130710](https://github.com/Aliz-f/agentic-painter/actions/runs/47575130710) passed 338 tests on both uv versions (13 new cases; 30 expected LoopAgent warnings). Current-head documentation CI and hardened full-run results remain required before merge. Do not restart or modify the running experiments to collect this follow-up.

## Follow-up live evidence: Critic transport failure

The owner subsequently supplied terminal output for the medium run 444a31d2680a432cb78a01c456bf2244: 12 Painter model requests, then five consecutive Critic submit_review failures (Invalid review JSON object), ending interrupted as critic_call_limit after 17 total model requests and zero valid reviews. The exact review argument text and saved PNG were not supplied; root syntax error is unknown. The hard run 875f19dbdd014dff91b209e2a74ecf50 reached round 4 with three valid CONTINUE reviews, 28 prepared model requests, two time-reserve handoffs, and recovery after one rejected out-of-range x coordinate. Terminal outcome and visual improvement are not yet established. These runs used the prior hardened version, not the subsequent batch or Critic transport fixes.

To reduce double-encoding failures, advertise the same submit_review tool with simple typed top-level fields, retain strict raw validation and legacy valid review_json transport compatibility, add syntax-location diagnostics and explicit concise retry context. No added agent/tool, altered Critic decision criteria or loosened validation. Keep the five-request hard cap; no fabricated review. Test native ADK typed declaration and both decisions, legacy compatibility, raw-type rejection and malformed-review recovery with the exact same saved image. New code CI and full owner live validation required before merge. Do not interrupt the active hard run.

## Follow-up reliability: isolated visual review context

At that follow-up, supplied evidence was the medium interruption after five malformed Critic submissions and the ongoing hard run at round 4. No new completed-run artifacts were supplied for this follow-up. Flat typed review transport and earlier batch fixes already passed 348 tests on both uv versions ([CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47575848170)). Further reduce retry contamination: Critic model requests now use only the current explicit subject/style, current round, Painter summary, bounded previous feedback, latest validation error on retry, and exact saved PNG. Prior drawing calls, older reviews and malformed review argument text are not replayed to the Critic; native ADK session and the complete visible trace remain intact. Painter context behavior is unchanged. Missing review fields have precise diagnostics; extra fields remain rejected without echoing arbitrary keys. Per-round and active-run summary report Critic request/rejection counts and last rejection, including interruption at retry cap. Model request events record the history size before this isolation. This is a conservative reliability change, not evidence that the actual provider error is solved. Keep all existing limits, exact image identity, validation and native exit conditions. Current-head CI and real retest remain required.

## Completed medium and hard live retest (owner terminal evidence)

| Run ID | Subject | Terminal result | Painter requests | Critic requests | Reviewed rounds |
|---|---|---|---:|---:|---:|
| 96ce746633154cb684f0ae3a7f4b5ad3 | Mountain sunset | critic_approved | 8 | 4 | 2 |
| 7a81199e0fa14e6c9eec89c1e9cec4dd | Japanese garden | critic_approved | 15 | 2 | 2 |

Both runs show a real CONTINUE in round 1, drawing activity in round 2, and a valid STOP in round 2. Medium had two generic review-field errors before successful retry; hard had two blocked full-canvas resets (first and eighth Painter requests), all later review submissions valid. No malformed batch JSON or hanging turns observed in these terminal excerpts. Compared with original runs, total prepared requests fell from 45 (interrupted) to 12 (completed) for medium and from 31 (one round) to 17 (two rounds) for hard. This is owner terminal evidence only, not a measured wall-time comparison or independent visual quality assessment. Scores, original PNGs, complete logs and exact malformed arguments are still missing. Medium's generic error wording predates the 352-test isolated-context revision; exact checked-out commit unknown. Do not claim the latest revision was exercised or infer missing fields from that older diagnostic.

Follow-up: add explicit background_reset_allowed to Painter's request and summary; then required a single full-canvas base first if allowed (superseded by the two-base allowance below), and prohibit resets after drawing begins or during refinement. A rejected operation now reports its one-based index, tool and reason with no mutation; no dropping/reordering operations, no weakened restart/pixel guard. Add per-request Critic submission contract listing all six required fields, optional score, exact current round and mandatory array fields even for STOP; concise retry guidance emphasizes that empty arrays must be present. All strict review validation and termination rules remain. Synthetic missing-array regression is a representative failure mode, not a replay of the unknown live arguments. Current-head CI and local image/log verification are required. Prior isolated-context CI passed 352 tests ([run 47576277520](https://github.com/Aliz-f/agentic-painter/actions/runs/47576277520)).

## Latest in-progress retest and targeted recovery

Owner terminal excerpts (medium c3fb31bf2c9a4eb69c25b6af1b8ddc0b, hard 1fe9061e9a8b4cbb84a84c4ec4712302) both show one valid CONTINUE and entry into round 2. Medium had two malformed JSON batches at columns 472 and 121, followed by direct primitive fallback. Hard's first batch was rejected at operation 2 (full-size gradient after another full-canvas base), then successfully retried. Terminal status, original arguments and PNGs not yet supplied. Initial two-base allowance now permits fill then gradient before any local drawing, counts committed operations only, and rejects a third or any subsequent reset after local drawing or in refinement. Expose remaining allowance in context and diagnostics. Workflow batch recovery offers a single direct-only request after the first adapter-validation failure, then offers batch again unless the unchanged two-failure breaker has permanently disabled it. No speculative syntax repair, no partial batch execution, no relaxed canvas validation; standalone behavior unchanged. Prior CI passed 356 tests ([run 47576916626](https://github.com/Aliz-f/agentic-painter/actions/runs/47576916626)). Current-head CI and local retest pending.

## Visual-quality evidence and regression-focused follow-up

Owner uploaded full medium log/summary/reviews and WebP previews for c3fb31bf2c9a4eb69c25b6af1b8ddc0b: completed after 289.014 s, 22 requests, two reviewed rounds (CONTINUE/6 then STOP/9). Actual refinement enlarged edge trees into tall dark masses and birds remained unclear; 18.46% significant pixel change per summary was below the 35% guard. Critic overapproval is a qualitative assessment. Two malformed batches contained missing closing brackets in coordinate arrays; two additional unavailable-batch dispatch errors in round 2 were not included in adapter counters. Hard 1fe9061e9a8b4cbb84a84c4ec4712302 was still running when artifacts were exported: three reviewed rounds at 362.071 s, 22 prepared requests, scores 4/5/4, all CONTINUE; later events reach round 4 request 27 without terminal status. Branches improved in round 2 but bridge and bamboo remained unclear; round 3 introduced opaque repair patches. Actual tool arguments repeatedly used lower-half arcs (0..180) for an upward bridge, then opaque rectangles over repairs, and later out-of-range y=300/800 (rejected). All reviewed hashes match summary/review/model-request records; original PNG bytes unavailable (WebP previews). These results predate the two-background/direct-recovery change, which passed 358 tests on both uv versions ([CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47577705987)).

Follow-up: Critic receives at most one previous reviewed PNG as a clearly labeled comparison reference before the exact current PNG, never accumulated images. Check previous bytes against their accepted hash; current image remains the sole review target, hash and native STOP semantics unchanged. Record reference hash in request events. Painter receives recent review scores/decisions, last committed tool counts and current significant-change bounds as diagnostic context, not score-based stopping criteria. Prompts emphasize proportional silhouettes, open upward arcs/Bezier alternatives, preserving negative space, matching local background before replacement, and changing failed methods. Account for native dispatch errors that bypass drawing adapter; omit only pure matched failed-batch exchanges from transient Painter requests while retaining full logs and latest error. No guessing missing JSON syntax, no new tools or dependencies, no semantic guarantee or score threshold. Two-image provider compatibility and actual quality require local live verification; CI exercises native ADK with mocked external completion. Hard terminal outcome still unknown.

## Engineering closure checks

Owner's latest medium run 6e466e85d8ae43eeba2a971134df74e4 completed two reviewed rounds in 337.342 s, 22 prepared requests, 69 committed primitives, no adapter or dispatch errors, scores 5/9. Recorded events have contiguous sequence and the second Critic request includes the previous and current expected hashes. WebP previews still show weak silhouettes and unnatural reflections despite STOP/9. The original PNG bytes were not included with those uploads, so exact-byte verification cannot be claimed from them. The 360-test prior-head CI passed ([run 47578267654](https://github.com/Aliz-f/agentic-painter/actions/runs/47578267654)); the latest hard outcome was not supplied. Model-quality limitations remain distinct from demonstrated software behavior; no controlled alternative-model experiment was performed.

The closure patch records effective Painter/Critic prompt hashes, runtime Python/package versions, a source fingerprint (backend app Python sources and prompt text only), batch configuration and an evidence schema version in the run summary. Checkpoint summary at turn entry and before each model request to avoid stale active-round information. Distinguish tool invocations from admitted attempts, count blocked invocations as errors and report native dispatch error messages. Reject a first Painter turn that reports completion with no committed drawing. Distinguish watchdog expiry from a directly propagated provider timeout. The normal native STOP/30-round rules, then-current previous-image comparison, strict drawing/review validation and execution guards remained unchanged; the readiness evidence below later supersedes comparison-image use.

Before reporting success, verify exact PNG bytes, numbered artifact set, summary/review agreement, event sequence, native turn ordering, current/previous Critic request hashes, model request counts and visible transcript projection against the saved event trace. A failed verification preserves partial.png and fails the run, rather than reporting completion. For a completed original run directory, repeat the read-only verification independently from backend/ (no key, VPN or inference needed):

    uv run --locked python -m app.verify_run ../data/runs/RUN_ID --require-current-source

Exit 0 means the supplied original local files are internally consistent; exit 1 means incomplete or inconsistent evidence. Older bundles containing the required fields can also be inspected. This is not a cryptographic signature, proof of provider authenticity, artistic evaluation, or crash-safe transactional persistence. Hard-kill/disk failure recovery and SQLite belong to Phase 08. Keep original PNGs rather than chat-transcoded WebP previews. Latest CI and final local validation remain merge gates.

## Refinement budget recovery follow-up

Owner medium terminal excerpt for f507dc21694a4b7590f237f46b762814 reached round 4 after three accepted CONTINUE reviews. Round 3 rejected a batch exceeding the cumulative pixel-change budget and a batch with an out-of-bounds interior polyline vertex. Round 4 rejected a gradient exceeding the budget. These are intended atomic guard rejections, not a workflow crash; final result and exact raw operations are not supplied. Expose actual changed, remaining and allowed net pixels before each refinement request and in structured rejection details (including proposed changed pixels). Following a batch pixel-budget rejection, offer one direct-only recovery request without counting it as a batch transport failure. Improve polyline diagnostics with outside interior vertex indices and instructions for independent visible strokes. No clipping of ambiguous interior excursions, no silent operation dropping, no increase of the 35% default, and no new drawing tools. Native regression tests exercise both error types, preserved image bytes, local recovery and original evidence verification. Previous 375-test CI passed ([run 47580369601](https://github.com/Aliz-f/agentic-painter/actions/runs/47580369601)); latest CI and live retest pending.

## Closure decision (2026-12-06)

[376-test implementation CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47581637856) passed documentation and backend checks on both uv versions, 376 tests and 54 warnings per job. PR #8 then merged, and [post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47582992353) passed 378 tests and 56 expected warnings on both uv versions. Final consistency review independently validates the saved review schema in the evidence verifier and tests rejection of invalid reviews even when their recorded copies agree. Earlier sections record historical checkpoints, not current merge gates.

Subsequent local inspection found completed original bundles with 3, 5 and 7 reviewed rounds; all pass the offline internal-consistency verifier. The previously partial f507dc21694a4b7590f237f46b762814 run completed seven rounds with STOP/9, but its final image contains severe foreground occlusion and the Critic rationale overstates visual coherence. None of the three bundle source fingerprints matches current source. They remain useful failure/engineering evidence but are not final-current-source submission evidence. A fresh run using a replacement key, exact-byte verification, curated artifacts and honest README observations is an explicit pre-Phase 08 gate.

Two current-source acceptance attempts then proved that optional previous/current two-image comparison was unsafe with this provider: Critic approved a refinement that deleted the moon, then approved a later badly occluded current image while the preceding comparison was stronger. Production Critic input now contains exactly one image, the immutable current round PNG; prior feedback and strengths remain textual. Event metadata records `critic_previous_image_comparison=false` and a null previous-image hash. The standalone Critic contract retains optional comparison support for diagnostics, but assignment execution avoids ambiguous image ordering.

Final acceptance validation used compact subject run 265395db76a742dcb500fd8d4e5e7ad9. It completed two rounds and nine prepared requests with no tool or review errors. Round 1 showed the requested blue robot head, yellow eyes, bolts, panel lines, highlights and shadow; Critic returned CONTINUE/6 because the mouth was a weak line and the antenna lacked a visible stem. Round 2 made exactly those local repairs while preserving the other features, then received STOP/10. The original two PNGs, reviews, full conversation, events and summary pass the offline verifier and matched readiness source revision `8868b37`; they are curated under `examples/robot-portrait`. Visual inspection agrees that the requested repairs are present; the numerical score remains subjective.

## Post-closure low-credit batch compatibility

The owner supplied the exact round-2 `draw_batch` failure after the acceptance run. Four operation objects contained `"width":2,x1":...`, missing only the opening quote before the known `x1` field. Previously this safely failed and forced another model request with batch temporarily unavailable. The adapter now restores that allowlisted key quote, logs the correction and commits the whole batch only after the normal strict validations pass. Offline tests replay the failure through the native Painter runner and prove it completes in the original tool request plus the final response, rather than spending a recovery request. Negative tests retain byte-for-byte canvas state for unknown fields, incomplete JSON and duplicates.

No Lehmus request was made for this follow-up, at the owner's request to conserve credit. The curated robot evidence therefore remains authentic evidence for revision `8868b37`, while the compatibility delta is deterministic offline evidence. The active checkout is expected to report `source_matches_current=false` for that bundle; its internal exact-byte and transcript verification still passes. No dependency, agent architecture, tool schema, canvas rule or stop rule changed.

## Post-closure Japanese-garden replay

Owner run fcf2eeb6ce85422598959f5f41fdda1c completed with genuine Critic STOP after ten rounds, 63 prepared requests and 1230.836 seconds. The original bundle passes internal offline verification: ten 200x200 PNGs, ten reviews, ordered events and conversation agree; its source fingerprint predates this follow-up. Round 2 atomically rejected a batch with polyline points `[[20,400],[20,300],[20,200],[20,100]]`, then a direct polyline retaining y=400. Round 3 rejected three batches whose first rectangle used x values 280..720 and y values 500..710; no primitive committed and the saved round image correctly matched round 2. Round 10 rejected one otherwise valid STOP review because it omitted mandatory `suggestions`; the next request supplied `suggestions: []` and stopped normally. The `painter_stagnant_canvas` and `painter_time_reserve` handoffs are bounded native workflow behavior, not crashes: the latter uses the per-refinement time target independently of the 3600-second global timeout.

The failures were safe, but their recovery consumed requests. The adapter now reports exact scalar fields and values before canvas preview, adds explicit 200x200 metadata to every Painter request and temporarily removes batch after the rejection. Polyline diagnostics identify outside interior vertices or show the eligible terminal boundary intersection. The direct retry's literal `"#2E7D32"` color token is also handled by a narrow logged unwrapping rule that accepts only an otherwise valid hex color. Prompts prohibit switching to a 1000x1000 scale, show correct color encoding and give Critic an explicit STOP example with both empty arrays. Deterministic native-run tests verify direct-only recovery, unchanged image bytes and complete review schema; no automatic coordinate rescaling, relaxed clipping, inferred review field or provider request was added.

Visual inspection of `round_010.png` confirms a centered red bridge, turquoise pond, pink canopy, bamboo, stones and colored pond marks. The composition is readable, but the bridge remains a simple red mass around a turquoise opening, fish are flat colored slivers, reflections are weak and the blossom canopy is mostly uniform dots. STOP/9 is therefore arguably generous. This run demonstrates long-loop recovery and eventual termination, not excellent artistic quality, and does not replace the compact curated robot evidence. A value of `--max-llm-calls 400` merely allowed the 63-request run; it did not require or guarantee better output.

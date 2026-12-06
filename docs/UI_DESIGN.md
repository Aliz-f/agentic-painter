# UI design — Phase 11 wireframe and high-fidelity review

Status: owner-approved frozen design, Phase 11 merged and closed. Phase 12.3 local mock UI accepted; Phase 12.4.1–12.4.2 REST foundation implemented on draft branch. [Frontend specification](FRONTEND.md) governs behavior; [API](API.md) and [requirements](REQUIREMENTS.md) remain authoritative.

[Figma file](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f) in verified Education workspace. Creation accepted supplied folder ID; folder placement not independently confirmed.

| Review frame | Figma |
|---|---|
| Foundations | [2:55](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=2-55) |
| Component specimen | [6:262](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=6-262) |
| Desktop studio | [6:3](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=6-3) |
| Desktop live run | [6:49](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=6-49) |
| Desktop history | [6:128](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=6-128) |
| Desktop compare and scores | [6:188](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=6-188) |
| Mobile live | [7:101](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=7-101) |
| Tablet live | [7:144](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=7-144) |
| Mobile compare | [7:191](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=7-191) |
| State board | [7:214](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=7-214) |
| Mobile subject | [9:181](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=9-181) |
| Mobile feedback | [9:199](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=9-199) |

## Foundations and component mapping

Two variable collections (23 primitive + 23 semantic), five text styles (Inter and Roboto Mono). Eight variant families plus two standalone components, 28 definitions total. Main components: Button 5:3, Run status 5:12, Round item 5:23, History row 5:33, Inspector tab 5:40, Agent stage 5:45, Subject field 5:52, Notice 5:65, Activity event 5:78, Metric 5:82. Local component instances, editable text and native layout rather than screenshot layers. Future React mapping follows FRONTEND component inventory; no Code Connect yet because no frontend exists.

```mermaid
flowchart LR
  P[Primitive tokens] --> S[Semantic tokens]
  S --> C[Component variants]
  C --> W[Desktop and responsive wireframes]
  W --> R[Owner wireframe review]
  R --> H[Phase 11.3 high fidelity]
```

## Actual verification

Rendered screenshots reviewed for foundations, component specimen, desktop screens, tablet/mobile screens and state board. Oversized button/tab/status variant heights and retained instance overrides corrected (44px buttons/tabs, 28px status); desktop panel bounds fixed; comparison mock scores aligned to two reviewed rounds (6 and 10) and chart overflow corrected. Post-correction screenshots inspected for live, comparison, history, mobile live, mobile subject and feedback; geometry audit of all twelve frames returned zero overflowing direct children and zero image-filled descendants before final color-only changes. Fonts verified Inter/Roboto Mono. Representative component bindings confirmed for fills, spacing, padding, radii and text style. Screens are static editable wireframes, not functional prototypes; image placeholders and data are illustrative, not evidence.

Calculated WCAG contrast ratios for selected pairs: primary dark foreground on original purple 4.32:1, error on surface 4.13:1; revised primary #A78BFA gives 6.72:1, error #F87171 gives 5.62:1. Body text 14.13:1, muted 7.84:1, Painter 6.12:1, Critic 5.89:1, warning 7.24:1, success 6.83:1, border 3.13:1, focus 8.42:1 on surface. These calculations are limited to named pairs, not a full WCAG audit. Final color-only mutation succeeded; final visual review of all revised token instances and minimum 320px behavior remain to be checked in subsequent design/implementation review. Keyboard navigation, actual responsive reflow, full component state coverage, accessible chart interactions and runtime semantics require Phase 12 tests. Desktop feedback/logs/metrics tab contents and polished states will be expanded in Phase 11.3. No new model requests, paid Figma generation or runtime modifications.

## Review gate

Owner reviews structure, component hierarchy, dark palette, three-panel desktop, responsive layout, score chart and same-run compare. Phase 11.3 may start only after owner approval. Do not merge draft PR until final design review and final-head CI. Credential rotation and final strict evidence remain separate delivery requirements.

## Phase 11.3 — High-fidelity review (2026-12-06)

Owner approved Phase 11.2 wireframes. Prior revision CI passed ([run 47670210099](https://github.com/Aliz-f/agentic-painter/actions/runs/47670210099)). Reopened existing file, read revised primary/error primitive values and visually inspected the foundations, component specimen, desktop activity and state board after color changes. Existing 4 pages and wireframe IDs preserved. Added two pages, 05 — High-fidelity desktop and 06 — High-fidelity responsive and states. No new variable or component definitions; reuse existing ten families. The 320px minimum is verified as a static reference frame, not browser reflow.

| High-fidelity review frame | Figma |
|---|---|
| Desktop studio | [13:101](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-101) |
| Desktop live activity | [13:177](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-177) |
| Desktop completed feedback | [13:283](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-283) |
| Desktop conversation/tools | [13:387](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-387) |
| Desktop metrics | [13:489](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-489) |
| Desktop history | [13:598](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-598) |
| Desktop comparison and scores | [13:683](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-683) |
| Mobile studio | [15:178](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=15-178) |
| Mobile activity | [15:211](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=15-211) |
| Minimum 320px activity | [15:263](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=15-263) |
| Mobile feedback | [15:315](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=15-315) |
| Mobile comparison | [15:359](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=15-359) |
| Mobile history | [15:402](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=15-402) |
| Tablet workspace | [15:447](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=15-447) |
| Recovery and terminal state board | [15:499](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=15-499) |

Design choices: restrained dark application shell, typographic AP mark, centered square snapshot viewport, separate status/connection labels, full-width mobile actions, dedicated inspector views and contextual terminal export. History and live events include explicitly illustrative fixtures. Historical example metadata is sourced from [curated robot portrait](../examples/robot-portrait/README.md), review_001.json, review_002.json and summary.json (6/CONTINUE, 10/STOP, 89.582s, 9 prepared requests, 2 reviewed rounds, 18 and 2 primitives). Historical run is not final-current-source evidence. Artwork transfer from repository via network was blocked by DNS resolution in the execution environment; actual PNGs remain in repository and design slots are explicitly labeled not embedded. No fabricated artwork or substitute model-generated art. Before freeze owner may insert original PNGs into preview slots or explicitly accept slot-only handoff. No new provider or Figma AI calls.

Verification: rendered all 15 high-fidelity frames with Figma screenshots; corrected inconsistent illustrative history statuses/round counts and shortened round labels; corrected a score chart label overflow and re-rendered comparison. Final structural audit: 15 frames, 215 component instances, zero overflowing direct children of frames (1px tolerance); no image-filled nodes in these frames and fonts Inter/Roboto Mono. Screenshot checks were before final fixture-only text corrections on some desktop frames; comparison and responsive screens rendered after correction. Full final visual polish/asset review remains Phase 11.4. State board covers 12 key states, with additional specific HTTP states retained in Phase 11.2 board and specification. Runtime keyboard/focus, all tab interactions, accessibility and responsive behavior need Phase 12 verification. No functional prototype or code generated. Final design not frozen; await owner approval and Phase 11.4 checks before merge. No Phase 12 work started.

## Phase 11.4 — Final review and freeze candidate (2026-12-06)

Owner explicitly approved Phase 11.3 high-fidelity designs and authorized final review, but prohibited merge without separate authorization and prohibited Phase 12. Exact predecessor commit `54da0e0980a42de8b74d243eb80ebf6f37ef30e4` passed [CI run 47671172934](https://github.com/Aliz-f/agentic-painter/actions/runs/47671172934): Documentation, Backend (uv 0.10.0) and Backend (uv 0.13.13) all successful. Main remains `cbc217fa0e24b436b8209f951b7bf834ff545bc5`.

### Visual review

Reopened Figma and inspected the final state of all 15 high-fidelity frames using actual Figma screenshots, including all seven desktop screens after fixture corrections and all eight responsive/recovery frames. No further layout defect observed in this review at screenshot scale. The Phase 11.3 final geometry audit found zero overflowing direct children, 215 instances and a 320px reference; no visual nodes mutated in Phase 11.4, so that geometry evidence remains applicable. Historical PNG placeholders are intentionally still visible. Prior revised-color checks and selected contrast calculations remain applicable, not a full WCAG certification. Real interactions, browser reflow, full keyboard/focus and chart semantics require Phase 12. Figma folder placement remains unverified. No new Figma pages or paid generation.

### Original artwork integrity and prior import option

Retrieved exact file bytes using GitHub base64 file retrieval at verified main, decoded without modifying the source, calculated SHA-256 and checked PNG signature/IHDR (200x200, 8-bit, RGB color type 2). Both hashes matched the existing historical review digests.

| Source | Bytes | SHA-256 |
|---|---:|---|
| [round_001.png](https://github.com/Aliz-f/agentic-painter/blob/cbc217fa0e24b436b8209f951b7bf834ff545bc5/examples/robot-portrait/round_001.png) | 7157 | `0fea98f06e6205828efc7b6425ad1620a4e6c208cebefa95070ead61c9976331` |
| [round_002.png](https://github.com/Aliz-f/agentic-painter/blob/cbc217fa0e24b436b8209f951b7bf834ff545bc5/examples/robot-portrait/round_002.png) | 7675 | `a26b479c753898f1ad611d716c8a1dd00b5f1b84a5f1f66bdf403e7112ceccbc` |

Network retry failed: direct download of raw.githubusercontent.com returned curl exit 6 (could not resolve host); the execution environment also could not resolve www.figma.com. The Figma MCP asset-upload workflow requires HTTP POST of raw bytes to a supplied upload URL; no supported direct transfer path was available. No substitute artwork was generated. Inspected 12 target frames; all retain SOLID fills, not IMAGE fills.

Minimal owner-assisted import: download the two original files using the pinned GitHub links above. In Figma select the exact [Round 01 desktop comparison slot](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-726) and [Round 02 desktop comparison slot](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-736), set each frame's Fill to Image and choose the matching PNG, using Fit. Keep the existing frame and its children; the assistant can check the image fills, reuse their Figma image hashes for the other slots, and hide the placeholder text after verifying the images. Do not alter source evidence or add these files to runtime defaults.

| Round | All high-fidelity image targets |
|---|---|
| 01 | 13:726 (desktop compare), 15:376 (mobile compare) |
| 02 | 13:224, 13:330, 13:434, 13:536, 13:736, 15:227, 15:279, 15:331, 15:384, 15:460 |

When the images are in Figma, verify source identity to the extent supported (image metadata/bytes if exposed, visual comparison otherwise); apply identical square-aspect image fills without cropping, hide placeholder text, retain accessible round labels outside the image, update comparison footer and re-render all affected screens. If owner explicitly accepts slot-only handoff, document that waiver instead. Historical paintings are design examples, not current-source delivery evidence. The UI implementation must retrieve actual saved snapshots from the backend, never ship these sample images as runtime outputs.

### Freeze and merge gate

- [x] Owner approved frontend scope, wireframes, and high-fidelity layout.
- [x] Design hierarchy, responsive references, comparison/chart and states reviewed.
- [x] Original source PNG hashes verified.
- [x] Owner explicitly accepts slot-only handoff (2026-12-06); no embedded sample images required.
- [x] CI successful at exact final documentation/design handoff commit.
- [x] Final design freeze recorded.
- [x] Owner separately authorized squash merge.
- [x] Post-merge main CI verified and Phase 11 closed.
- [x] Phase 12.1–12.3 accepted; REST foundation authorized and implemented, remaining integration not authorized.

The layout is approved and frozen for handoff; Phase 11 repository closure recorded in PR #14. Figma remains editable; documentation freeze means agreed handoff, not disabling owner editing.

### Final freeze decision (2026-12-06)

Owner explicitly approved keeping the existing labeled image placeholders, without embedding sample images. This supersedes the manual import option above and closes the cosmetic artwork gate. No further Figma changes or manual import are required. The exact existing six-page Figma file and 15 high-fidelity review frame IDs above constitute the approved design reference, with the original 12 artwork slots retained. No claim of embedded artwork or browser functionality. Historical source images remain unchanged in the repository. Phase 12 must load actual immutable PNGs through the existing API, with explicit missing/pending/error states; do not hardcode the historical samples as runtime outputs. No change to frozen architecture or P0/P1 priority. Figma Make export is a later separately authorized task.

Predecessor `aa4819550b5b7990badcc90f2f65930303f5911b` passed [CI run 47671865241](https://github.com/Aliz-f/agentic-painter/actions/runs/47671865241), all three jobs. Final freeze commit requires its own CI result; no merge without separate owner approval. Main unchanged. Phase 12 not started.

## Phase 11 closure and Phase 12.1 handoff

Phase 11 closed: [PR #14](https://github.com/Aliz-f/agentic-painter/pull/14) owner-authorized and squash-merged at `faa0279a4a53e7593695a9780fa0bfca157ea1b8` after [final-head CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47672283010) passed at `03f0af302243e566cdb35704c1a15f9bf0cc0312`. [Post-merge main CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47672571168) passed all three jobs (504 tests and 89 warnings per backend job, 75 formatted Python files, 34 documentation files, historical evidence verified). PR and main trees match. Owner approved the frozen Figma file, all 15 high-fidelity frames, and retaining 12 labeled artwork preview slots without sample images. No runtime changes. See [frontend specification](FRONTEND.md) and [frozen design handoff](UI_DESIGN.md).

Phase 12.1 preparation completed; owner supplied and approved review of the Figma Make export `Agentic Painter Studio.zip` (SHA-256 `e24d4d0960c5f7faf1a6b30caa457b7a24dc7f0cdfa556c232fb308787afcf4f`), authorized Phase 12.3 cleanup/import. [PR #15](https://github.com/Aliz-f/agentic-painter/pull/15) remains draft on `feat/phase-12-frontend`, main `faa0279a4a53e7593695a9780fa0bfca157ea1b8` unchanged. [Phase 12.1 CI](https://github.com/Aliz-f/agentic-painter/actions/runs/47673555929) passed all three jobs. Imported 24 cleaned files in `15e08aef552c34870f7ea66d5bef642aed917ae1` with exact source-transfer SHA-256 checks; preserved nine UI components and original CSS, removed Figma infrastructure, external font references, Tailwind and pnpm, corrected mock run isolation, URL selection, duplicate start and form handling, added two mock service tests. Recovered and verified actual npm-generated lock (SHA-256 `ad742516d37c99c25df013a258cf0b5a1bf04af39fdbf9f30c1eb63b388e06d3`) in `dfe1d28e841ab5a7494e0f4b5c4366fc2b68453c`. [Frontend import verification](https://github.com/Aliz-f/agentic-painter/actions/runs/47681090367) passed initial dependency resolution, strict typecheck, two mock tests and build; [locked rerun](https://github.com/Aliz-f/agentic-painter/actions/runs/47681243484) passed npm ci, typecheck, both tests, Vite build. Local registry DNS blocked dependency install; mock tests passed locally. No local browser verification, full vulnerability/license review or runtime API integration yet. Mock-only in-memory adapter, loopback Vite server, no API proxy, image/ZIP downloads disabled; no actual painting or inference. Next: review the preview locally and separately authorize Phase 12.4 REST/SSE integration. No merge, backend changes, Codex or inference; Phase 13–14 not started. Credential rotation and final-current-source evidence remain open.

## Owner mock preview acceptance (2026-12-06)

The owner reported checking the UI locally and explicitly approved the mock UI. The assistant did not independently observe browser screenshots or a test checklist. Frozen design unchanged. Real mode has a temporary honest metadata-only workspace while later round, streaming, inspector and export integrations are pending; the approved mock workspace remains available explicitly. See [frontend specification](FRONTEND.md) and [Phase 12 progress](PROJECT_STATE.md).

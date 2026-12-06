# UI design — Phase 11.2 wireframe review

Status: owner-approved specification; editable wireframes prepared for owner review. Phase 11.3 high-fidelity design and Phase 12 implementation not started. [Frontend specification](FRONTEND.md) governs behavior; [API](API.md) and [requirements](REQUIREMENTS.md) remain authoritative.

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

# Studio interface design

The interface is a local painting workspace optimized for observing an autonomous run rather than manually editing pixels.

- The subject form starts a run; the canvas and round controls are the main visual focus.
- The history sidebar gives access to recent runs, while the inspector groups activity, review, conversation, metrics and comparison.
- Status, timing and interruption messages are distinct from the selected round's visual assessment.
- Narrow screens stack the canvas and inspector; controls retain accessible labels and clear feedback. The implemented interface uses local system fonts and does not request external font resources.
- Charts and comparison show actual stored values and original images only. Design prototypes may contain illustrative placeholders; production does not.

```mermaid
flowchart TD
  T[Subject and status] --> W[Studio workspace]
  W --> H[History]
  W --> C[Canvas and saved rounds]
  W --> I[Activity and inspector]
  I --> F[Feedback]
  I --> L[Logs and metrics]
  I --> P[Comparison and exports]
```

Optional [Figma design reference](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f) (access may depend on workspace permissions). The actual [React source](../frontend/src) and [frontend behavior](FRONTEND.md) define runtime behavior; Figma is not required to run the application.

## README design previews

The PNGs below are unmodified exports from the original Figma high-fidelity desktop page. They are design references with sample states and historical placeholder values, not captures of a current application session or evidence of new inference. The current frontend source defines the actual fields and behavior, including later additions such as attempt timers, paginated journal records, retry diagnostics and observed metrics.

| View | Figma node | Export |
|---|---|---|
| Studio | [13:101](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-101) | [PNG](images/frontend/studio.png) |
| Activity | [13:247](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-247) | [PNG](images/frontend/activity.png) |
| Feedback | [13:353](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-353) | [PNG](images/frontend/feedback.png) |
| Logs | [13:457](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-457) | [PNG](images/frontend/logs.png) |
| Metrics | [13:559](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-559) | [PNG](images/frontend/metrics.png) |
| History | [13:598](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-598) | [PNG](images/frontend/history.png) |
| Comparison | [13:683](https://www.figma.com/design/4fH9PdUZICxGCluTEjJz9f?node-id=13-683) | [PNG](images/frontend/comparison.png) |

The screenshots are committed so the README does not depend on temporary Figma export URLs or viewer access to Figma.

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

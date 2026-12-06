export function StudioInspector({ activeRun, availability }: { activeRun: boolean; availability?: string }) {
  return (
    <aside
      className="execution-inspector studio-inspector"
      aria-labelledby="studio-inspector-heading"
    >
      <h2 id="studio-inspector-heading">Execution inspector</h2>
      <div className="inspector-tabs" role="tablist" aria-label="Inspector views">
        <button type="button" role="tab" aria-selected="true">
          Activity
        </button>
        <button type="button" role="tab" aria-selected="false" disabled>
          Feedback
        </button>
        <button type="button" role="tab" aria-selected="false" disabled>
          Logs
        </button>
        <button type="button" role="tab" aria-selected="false" disabled>
          Metrics
        </button>
      </div>
      <div className="divider" />
      <p className="eyebrow">HOW IT WORKS</p>
      <div className="stage-card painter">
        <h3>Painter</h3>
        <p>Draws using generic drawing tools</p>
      </div>
      <div className="stage-card critic">
        <h3>Critic</h3>
        <p>Reviews the actual saved PNG</p>
      </div>
      <p className="inspector-explanation">
        The agents repeat until the Critic approves or the 30-round limit is reached. You can also interrupt an active run.
      </p>
      <div className="connection-notice">
        <strong>Info</strong>
        <span>{availability ?? (activeRun ? "A run is active" : "No active run known")}</span>
      </div>
    </aside>
  );
}

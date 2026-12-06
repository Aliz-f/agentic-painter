import type { RunDetail } from "../services/apiMappers";
import type { ReadState } from "../hooks/useRead";

function Timestamp({ value }: { value: string | null }) {
  return value ? <time dateTime={value}>{new Date(value).toLocaleString()}</time> : <>Unavailable</>;
}

export function RestRunDetail({ state, onRefresh }: { state: ReadState<RunDetail>; onRefresh: () => void }) {
  const run = state.data;
  return <>
    <section className="painting-workspace" aria-labelledby="run-subject">
      <div className="run-heading">
        <div className="subject-status">
          <h2 id="run-subject">{run?.subject ?? (state.kind === "error" && state.error.kind === "not-found" ? "Run not found" : "Run details")}</h2>
          {run && <span className={`run-status ${run.status}`}>{run.status}</span>}
        </div>
        {run && <>
          <p className="mobile-run-summary">{run.status}{run.roundLabel ? ` · ${run.roundLabel}` : ""}</p>
          <code>{run.id}</code>
        </>}
      </div>
      <div className="divider"/>
      <button className="secondary-button" type="button" onClick={onRefresh} disabled={state.kind === "loading"}>{state.kind === "loading" ? "Refreshing…" : "Refresh details"}</button>
      {state.kind === "loading" && <p role="status">{run ? "Refreshing saved metadata…" : "Loading saved run…"}</p>}
      {state.kind === "error" && <p role="alert" className="validation-message">{state.error.message}{run ? " Displaying last known metadata." : ""}</p>}
      {run && <>
        <dl className="rest-run-meta">
          <dt>Created</dt><dd><Timestamp value={run.createdAt}/></dd>
          <dt>Started</dt><dd><Timestamp value={run.startedAt}/></dd>
          <dt>Finished</dt><dd><Timestamp value={run.finishedAt}/></dd>
          <dt>Stop reason</dt><dd>{run.stopReason ?? "Unavailable"}</dd>
          <dt>Reviewed rounds (checkpoint)</dt><dd>{run.roundsReviewed ?? "Unavailable"}</dd>
        </dl>
        {(run.status === "failed" || run.status === "interrupted") && <p role="status">Incomplete execution — not a successful painting.</p>}
        {run.hasRecordedError && <p role="alert">The backend recorded an execution error.</p>}
        {run.integrityFailed && <p role="alert">Artifact integrity failure. Saved evidence may be unavailable.</p>}
        <div className="canvas-heading"><h2>Saved snapshot</h2><code>200 × 200 RGB</code></div>
        <div className="canvas-viewport"><div className="canvas-placeholder"><h3>Image viewer pending</h3><p>Round and PNG integration will be enabled in the next subphase. No sample artwork is shown.</p></div></div>
        <div className="artifact-actions">
          <button type="button" className="secondary-button" disabled>Download PNG</button>
          <button type="button" className="secondary-button" disabled>Compare rounds</button>
          <button type="button" className="secondary-button" disabled>Export ZIP</button>
        </div>
      </>}
      <p><a href="/runs">Back to history</a></p>
    </section>
    <aside className="execution-inspector" aria-label="Execution inspector">
      <h2>Execution inspector</h2>
      <div className="inspector-tabs" aria-label="Inspector views">
        {["Activity", "Feedback", "Logs", "Metrics"].map(label => <button key={label} type="button" disabled>{label}</button>)}
      </div>
      <div className="connection-notice"><strong>REST snapshot</strong><span>Live events are not connected in this subphase. Refresh details to retrieve the latest persisted status. No mock activity or metrics are displayed.</span></div>
    </aside>
  </>;
}

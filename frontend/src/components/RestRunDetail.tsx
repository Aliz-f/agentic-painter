import { useCallback, useState } from "react";
import type { RunDetail } from "../services/apiMappers";
import { useRead } from "../hooks/useRead";
import type { ReadState } from "../hooks/useRead";
import { chooseRound, excludeAffected, roundLabel, sameRoundSnapshot } from "../services/roundMappers";
import { roundService } from "../services/roundService";
import { SavedRoundImage } from "./SavedRoundImage";
import { RestRoundFeedback } from "./RestRoundFeedback";

function Timestamp({ value }: { value: string | null }) {
  return value ? <time dateTime={value}>{new Date(value).toLocaleString()}</time> : <>Unavailable</>;
}

export function RestRunDetail({ id, state, onRefresh }: { id: string; state: ReadState<RunDetail>; onRefresh: () => Promise<boolean> }) {
  const run = state.data;
  const [manual, setManual] = useState<number | null>(null);
  const [revision, setRevision] = useState(0);
  const readList = useCallback((signal: AbortSignal) => roundService.getRounds(id,signal), [id,revision]);
  const list = useRead(id + "/" + revision,readList);
  const rounds = excludeAffected(list.state.data ?? [], run?.affectedRounds ?? []);
  const selectedNumber = chooseRound(rounds,manual);
  const listed = rounds.find(r => r.number === selectedNumber);
  // Detail component is keyed by round and refresh generation. No stale feedback or pixels on selection/refresh.
  const showSelected = listed !== undefined && list.state.kind === "available" && state.kind === "available";
  const number = showSelected && listed.status !== "error" ? listed.number : null;
  const readSelected = useCallback((signal: AbortSignal) => number === null
    ? Promise.resolve(null) : roundService.getRound(id,number,signal), [id,number,revision]);
  const selected = useRead(`${id}/${number}/${revision}`, readSelected);
  const record = selected.state.kind === "available" ? selected.state.data : null;
  const changed = record !== null && listed !== undefined && !sameRoundSnapshot(listed, record);
  const selectedRound = showSelected && !changed ? (listed.status === "error" ? listed : record) : null;
  const selectedError = changed ? "Round changed during retrieval. Refresh details." :
    number !== null && selected.state.kind === "error" ? selected.state.error.message : null;
  const selectedLoading = number !== null && selected.state.kind === "loading";
  const refresh = () => { setRevision(r => r+1); void onRefresh(); };
  return <>
    <section className="painting-workspace" aria-labelledby="run-subject">
      <div className="run-heading">
        <div className="subject-status">
          <h2 id="run-subject">{run?.subject ?? (state.kind === "error" && state.error.kind === "not-found" ? "Run not found" : "Run details")}</h2>
          {run && <span className={`run-status ${run.status}`}>{run.status}</span>}
        </div>
        {run && <><p className="mobile-run-summary">{run.status}{selectedNumber !== null ? ` · Round ${String(selectedNumber).padStart(2,"0")}` : run.roundLabel ? ` · ${run.roundLabel}` : ""}</p><code>{run.id}</code></>}
      </div>
      <div className="divider"/>
      <button className="secondary-button" type="button" onClick={refresh} disabled={state.kind === "loading" || list.state.kind === "loading"}>Refresh details</button>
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
        {run.integrityFailed && <p role="alert">Artifact integrity failure. Affected rounds are unavailable.</p>}
      </>}
      <div className="canvas-heading"><h2>Saved snapshot{selectedNumber !== null ? ` · Round ${String(selectedNumber).padStart(2,"0")}` : ""}</h2><code>200 × 200 RGB</code></div>
      {list.state.kind === "loading" && <p role="status">Loading saved rounds…</p>}
      {list.state.kind === "error" && <p role="alert">{list.state.error.message}</p>}
      {showSelected ? (selectedLoading || selectedError ? <div className="canvas-viewport"><div className="canvas-placeholder"><p role={selectedError ? "alert" : "status"}>{selectedError ?? "Loading selected round…"}</p></div></div> : <SavedRoundImage round={selectedRound}/>) :
        <div className="canvas-viewport"><div className="canvas-placeholder"><h3>{manual !== null && list.state.kind === "available" && !listed ? "Selected round unavailable" : "No verified snapshot selected"}</h3><p>Refresh saved metadata or select an available round.</p></div></div>}
      <div className="timeline-heading"><h2>Painting rounds</h2><button className="secondary-button" type="button" onClick={() => setManual(null)} disabled={manual === null}>{manual === null ? "Following latest saved" : "Follow latest"}</button></div>
      <div className="round-timeline" aria-label="Persisted painting rounds">
        {rounds.map(r => <button type="button" key={r.number} className={`round-item ${selectedNumber === r.number ? "selected" : ""}`} aria-pressed={selectedNumber === r.number} onClick={() => setManual(r.number)}>
          <span>Round {String(r.number).padStart(2,"0")}</span><small>{roundLabel(r)}</small></button>)}
      </div>
      {list.state.kind === "available" && !rounds.length && <p>No persisted rounds yet.</p>}
      <div className="artifact-actions"><button type="button" className="secondary-button" disabled>Download PNG</button><button type="button" className="secondary-button" disabled>Compare rounds</button><button type="button" className="secondary-button" disabled>Export ZIP</button></div>
      <p className="artifact-note">Downloads and comparison are deferred to later subphases.</p>
      <p><a href="/runs">Back to history</a></p>
    </section>
    {showSelected ? <RestRoundFeedback round={selectedRound} loading={selectedLoading} error={selectedError}/> :
      <RestRoundFeedback round={null} loading={list.state.kind === "loading" || state.kind === "loading"} error={list.state.kind === "error" ? list.state.error.message : state.kind === "error" ? state.error.message : null}/>}
  </>;
}


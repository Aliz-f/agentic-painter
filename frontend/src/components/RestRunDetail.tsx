import {shortTitle} from "../services/presentation";
import {StopRun} from "./StopRun";
import { useCallback, useState } from "react";
import type { useLiveRun } from "../hooks/useLiveRun";
import { useRead } from "../hooks/useRead";
import { chooseRound, excludeAffected, roundLabel, sameRoundSnapshot } from "../services/roundMappers";
import { roundService } from "../services/roundService";
import { SavedRoundImage } from "./SavedRoundImage";
import { RestRoundFeedback } from "./RestRoundFeedback";
import { ArtifactActions } from "./ArtifactActions";
import {RealScoreChart} from "./RealScoreChart";
import {RealComparison} from "./RealComparison";
import {comparisonOptions,initialPair} from "../services/comparison";
import {imageIdentity,localUnverifiedRounds,updateImageChecks,combineAffected} from "../services/integrationState";

function Timestamp({ value }: { value: string | null }) {
  return value ? <time dateTime={value}>{new Date(value).toLocaleString()}</time> : <>Unavailable</>;
}

export function RestRunDetail({ id, live }: { id:string;live:ReturnType<typeof useLiveRun> }) {
  const {snapshot:state,refreshing,projection,connection,reconnect,request}=live;
  const run=state.data?.run;
  const [manual, setManual] = useState<number | null>(null);
  const [revision, setRevision] = useState(0);
  const [pair,setPair]=useState<[number,number]|null>(null);
  const [checks,setChecks]=useState<Record<string,boolean>>({});
  const onVerified=useCallback((identity:string,valid:boolean)=>setChecks(old=>updateImageChecks(old,identity,valid)),[]);
  const observedMetrics=live.inspector.metrics.state.data;
  const affected=combineAffected(state.data?.rounds??[],observedMetrics?.rounds??[],run?.affectedRounds??[],projection.affectedRounds,observedMetrics?.affectedRounds??[]);
  const rounds = excludeAffected(state.data?.rounds ?? [], affected);
  const locallyBlocked=localUnverifiedRounds(rounds,checks);
  const scoreAffected=[...affected,...locallyBlocked];
  const selectedNumber = chooseRound(rounds,manual);
  const compareOptions=comparisonOptions(id,rounds,affected);
  const listed = rounds.find(r => r.number === selectedNumber);
  // Detail component is keyed by round and refresh generation. No stale feedback or pixels on selection/refresh.
  const showSelected = listed !== undefined && state.data !== undefined;
  const number = showSelected && listed.status !== "error" ? listed.number : null;
  const identity=listed ? `${listed.status}/${listed.imageSha256}/${listed.reviewSha256}` : "";
  const readSelected = useCallback((signal: AbortSignal) => number === null
    ? Promise.resolve(null) : roundService.getRound(id,number,signal), [id,number,revision,identity]);
  const selected = useRead(`${id}/${number}/${revision}/${identity}`, readSelected);
  const record = selected.state.kind === "available" ? selected.state.data : null;
  const changed = record !== null && listed !== undefined && !sameRoundSnapshot(listed, record);
  const selectedRound = showSelected && !changed ? (listed.status === "error" ? listed : record) : null;
  const localFailure=selectedRound!==null&&checks[imageIdentity(selectedRound)]===false;
  const feedbackRound=localFailure&&selectedRound?{...selectedRound,feedback:null}:selectedRound;
  const selectedError = changed ? "Round changed during retrieval. Refresh details." :
    number !== null && selected.state.kind === "error" ? selected.state.error.message : null;
  const selectedLoading = number !== null && selected.state.kind === "loading";
  const refresh = () => { setRevision(r => r+1); request(); if(connection.status==="drained"||connection.status==="disconnected")reconnect(); };
  const failureRecorded=affected.length>0||projection.terminal==="failed"||observedMetrics?.integrityFailed===true||observedMetrics?.status==="failed";
  const visibleStatus=failureRecorded&&run?.status!=="failed"?"Failure recorded — reconciling":run?.status;
  return <>
    <section className="painting-workspace real-run-workspace" aria-labelledby="run-subject">
      <div className="run-heading">
        <div className="subject-status">
          <h2 id="run-subject">{run?shortTitle(run.subject,76):(state.kind === "error" && state.error.kind === "not-found" ? "Run not found" : "Run details")}</h2>
          {run && <span className={`run-status ${failureRecorded?"failed":run.status}`}>{visibleStatus}</span>}
        </div>
        {run && <><p className="mobile-run-summary">{visibleStatus}{selectedNumber !== null ? ` · Round ${String(selectedNumber).padStart(2,"0")}` : run.roundLabel ? ` · ${run.roundLabel}` : ""}</p><code>{run.id}</code><details className="full-prompt"><summary>Full painting prompt</summary><p>{run.subject}</p></details></>}
      </div>
      <div className="divider"/>
      <div className="run-controls"><button className="secondary-button" type="button" onClick={refresh} disabled={refreshing}>Refresh details</button>{run&&<StopRun run={run} fresh={state.kind==="available"} onReconcile={refresh}/>}</div>
      {(state.kind === "loading"||refreshing) && <p role="status">{run ? "Reconciling saved metadata…" : "Loading saved run…"}</p>}
      {state.kind === "error" && <p role="alert" className="validation-message">{state.error.message}{run ? " Displaying last known metadata." : ""}</p>}
      {run && <>
        <dl className="rest-run-meta">
          <dt>Created</dt><dd><Timestamp value={run.createdAt}/></dd>
          <dt>Started</dt><dd><Timestamp value={run.startedAt}/></dd>
          <dt>Finished</dt><dd><Timestamp value={run.finishedAt}/></dd>
          <dt>Stop reason</dt><dd>{failureRecorded&&run.status!=="failed"?"Failure recorded — awaiting updated reason":run.stopReason ?? "Unavailable"}</dd>
          <dt>Reviewed rounds (checkpoint)</dt><dd>{run.roundsReviewed ?? "Unavailable"}</dd>
        </dl>
        {(run.status === "failed" || run.status === "interrupted") && <div className="incomplete-notice" role="status"><strong>{run.stopReasonCode==="cancelled_by_user"?"Cancelled by user":"Incomplete execution"}</strong><p>Reason: {run.stopReason??"No stop reason recorded."}</p><p>Saved evidence remains available; this is not a successful painting.</p></div>}
        {run.hasRecordedError && <p role="alert">The backend recorded an execution error.</p>}
        {(run.integrityFailed||affected.length>0||observedMetrics?.integrityFailed) && <p role="alert">Artifact integrity failure. Affected rounds are unavailable.</p>}
      </>}
      <div className="canvas-heading"><h2>Saved snapshot{selectedNumber !== null ? ` · Round ${String(selectedNumber).padStart(2,"0")}` : ""}</h2><code>200 × 200 RGB</code></div>
      {showSelected ? (selectedLoading || selectedError ? <div className="canvas-viewport"><div className="canvas-placeholder"><p role={selectedError ? "alert" : "status"}>{selectedError ?? "Loading selected round…"}</p></div></div> : <SavedRoundImage round={selectedRound} onVerified={onVerified} blocked={localFailure}/>) :
        <div className="canvas-viewport"><div className="canvas-placeholder"><h3>{manual !== null && state.kind === "available" && !listed ? "Selected round unavailable" : "No verified snapshot selected"}</h3><p>Refresh saved metadata or select an available round.</p></div></div>}
      {selectedRound?.status==="incomplete"&&<p className="journal-note">Incomplete round · {run?.stopReason??"No stop reason recorded."}</p>}
      <div className="timeline-heading"><h2>Painting rounds</h2><button className="secondary-button" type="button" onClick={() => setManual(null)} disabled={manual === null}>{manual === null ? "Following latest saved" : "Follow latest"}</button></div>
      <div className="round-timeline" aria-label="Persisted painting rounds">
        {rounds.map(r => <button type="button" key={r.number} className={`round-item ${selectedNumber === r.number ? "selected" : ""}`} aria-pressed={selectedNumber === r.number} onClick={() => setManual(r.number)}>
          <span>Round {String(r.number).padStart(2,"0")}</span><small>{locallyBlocked.includes(r.number)?"Image verification unavailable":roundLabel(r)}</small></button>)}
      </div>
      {state.kind === "available" && !rounds.length && <p>No persisted rounds yet.</p>}
      {locallyBlocked.length>0&&<p role="alert">Image verification unavailable for round(s) {locallyBlocked.join(", ")}. Scores and downloads are withheld until a successful image retry.</p>}
      <ArtifactActions id={id} run={run??null} round={selectedRound} rounds={rounds} affected={scoreAffected}
        integrityFailed={!!run?.integrityFailed||scoreAffected.length>0||!!observedMetrics?.integrityFailed}
        fresh={state.kind==="available"} onReconcile={request} compareAvailable={state.kind==="available"&&compareOptions.length>=2} onCompare={()=>setPair(initialPair(compareOptions,selectedNumber))}/>
      {pair&&<RealComparison id={id} rounds={rounds} affected={affected} pair={pair} onPair={setPair} onClose={()=>setPair(null)} revision={revision} checks={checks} onVerified={onVerified}/>}
      <RealScoreChart id={id} rounds={rounds} affected={affected} unverified={locallyBlocked} selected={selectedNumber} onSelect={setManual}/>
      <p><a href="/runs">Back to history</a></p>
    </section>
    <RestRoundFeedback round={showSelected?feedbackRound:null} loading={showSelected?selectedLoading:state.kind==="loading"} error={showSelected?(localFailure?"Saved image could not be verified. Retry the image before using its review.":selectedError):state.kind==="error"?state.error.message:null} projection={projection} connection={connection} runActive={run?.status==="running"||run?.status==="queued"} onReconnect={reconnect} inspector={live.inspector} affected={affected} unverified={locallyBlocked}/>
  </>;
}


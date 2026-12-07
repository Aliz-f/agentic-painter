import {useEffect,useState} from "react";
import {RecordPager,useRecordPage} from "./RecordPager";
import type {EventProjection} from "../services/eventProjection";
import type {StreamState} from "../services/eventStream";
export function StreamNotice({connection,onReconnect}: {connection:StreamState;onReconnect:()=>void}){
  return <div className="connection-notice" role="status"><strong>{connection.status==="drained"?"History drained":connection.status}</strong><span>{connection.message}</span>
    {(connection.status==="drained"||connection.status==="disconnected")&&<button type="button" className="secondary-button" onClick={onReconnect}>Reconnect events</button>}</div>;
}
export function LiveActivity({projection,connection,runActive}:{projection:EventProjection;connection:StreamState;runActive:boolean}){
  const active=runActive?projection.activeModel:null;
  const [now,setNow]=useState(Date.now);
  useEffect(()=>{
    if(!active||connection.status!=="connected")return;
    setNow(Date.now());
    const timer=setInterval(()=>setNow(Date.now()),1000);
    return ()=>clearInterval(timer);
  },[active?.number,active?.agent,connection.status]);
  const elapsed=active?Math.max(0,Math.floor((now-Date.parse(active.startedAt))/1000)):0;
  const left=active?Math.max(0,Math.ceil(active.timeout-elapsed)):0;
  const attemptElapsed=active?.attemptStartedAt?Math.max(0,Math.floor((now-Date.parse(active.attemptStartedAt))/1000)):0;
  const page=useRecordPage(projection.records,15);
  const rows=page.rows;
  return <div className="activity-panel">
    <p className="eyebrow">COMMITTED EXECUTION ACTIVITY</p>
    <div className="stage-card painter"><h3>Painter</h3><p>{projection.painter}</p></div>
    <div className="stage-card critic"><h3>Critic</h3><p>{projection.critic}</p></div>
    {active&&<section className="stage-card" aria-label="Model request timing">
      <h3>{active.agent==="painter"?"Painter":"Critic"} · Request #{active.number}{active.roundNumber?" · Round "+active.roundNumber:""}</h3>
      <p>{connection.status!=="connected"?"Last recorded request — connection not live":active.backoff?"Retry backoff":active.attempt?"Waiting for provider response":"Request prepared"}</p>
      <p>Attempt {active.attempt||"not started"} / {active.maxAttempts} · Effective request budget {Math.ceil(active.timeout)}s</p>
      {connection.status==="connected"&&<><p>Elapsed ≈ {elapsed}s · Remaining ≈ {left}s</p><progress aria-label="Estimated request time used" max={Math.max(1,active.timeout)} value={Math.min(elapsed,active.timeout)}/></>}
      {!active.backoff&&active.attemptTimeout!==undefined&&connection.status==="connected"&&<p>Current attempt ≈ {attemptElapsed}s / {Math.ceil(active.attemptTimeout)}s</p>}
      <p className="journal-note">Estimate from recorded event time, including retry delays. The backend enforces the deadline.</p>
    </section>}
    {projection.lastModelResponseSeconds!==null&&<p className="journal-note">Last recorded provider response: {projection.lastModelResponseSeconds}s.</p>}
    {projection.lastModelError&&<p className="journal-note">Most recent transport error: {projection.lastModelError}</p>}
    {projection.terminalDiagnostic&&<p role="status" className="journal-note">{projection.terminalDiagnostic}</p>}
    <p className="journal-note">Recorded stages, separate from selected-round feedback. Cursor: <code>{projection.cursor}</code></p>
    <RecordPager {...page} label="Activity"/>
    {!rows.length&&<p>No committed events received yet.</p>}
    <div className="event-list" aria-label="Ordered execution events">{rows.map(e=><article key={e.id} className={`event-item ${e.agent}`}>
      <div className="journal-entry-header"><p className="event-source">{e.agent==="painter"?"Painter":e.agent==="critic"?"Critic":"System"}{e.roundNumber!==null?` · Round ${e.roundNumber}`:""}</p><small>#{e.id} · <time dateTime={e.timestamp}>{new Date(e.timestamp).toLocaleTimeString()}</time></small></div>
      <p>{e.message}</p><code className="event-type">{e.type}</code>
    </article>)}</div>
    <p className="journal-note">Open Logs for visible messages and recorded tool payloads, or Metrics for observed counters.</p>
  </div>;
}

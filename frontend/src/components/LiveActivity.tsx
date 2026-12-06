import {RecordPager,useRecordPage} from "./RecordPager";
import type {EventProjection} from "../services/eventProjection";
import type {StreamState} from "../services/eventStream";
export function StreamNotice({connection,onReconnect}: {connection:StreamState;onReconnect:()=>void}){
  return <div className="connection-notice" role="status"><strong>{connection.status==="drained"?"History drained":connection.status}</strong><span>{connection.message}</span>
    {(connection.status==="drained"||connection.status==="disconnected")&&<button type="button" className="secondary-button" onClick={onReconnect}>Reconnect events</button>}</div>;
}
export function LiveActivity({projection}:{projection:EventProjection}){
  const page=useRecordPage(projection.records,15);
  const rows=page.rows;
  return <div className="activity-panel">
    <p className="eyebrow">COMMITTED EXECUTION ACTIVITY</p>
    <div className="stage-card painter"><h3>Painter</h3><p>{projection.painter}</p></div>
    <div className="stage-card critic"><h3>Critic</h3><p>{projection.critic}</p></div>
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

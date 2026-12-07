import {RecordPager,useRecordPage} from "./RecordPager";
import type {ReadState} from "../hooks/useRead";
import type {JournalEntry,ObservedMetrics} from "../services/inspectorService";
import {formatObserved,maskMetricRounds} from "../services/inspectorService";

function ReadNotice<T>({state,refreshing,onRefresh}:{state:ReadState<T>;refreshing:boolean;onRefresh:()=>void}){
  return <>
    <button className="secondary-button" type="button" disabled={refreshing} onClick={onRefresh}>Refresh</button>
    {(state.kind==="loading"||refreshing)&&<p role="status">{state.data!==undefined?"Refreshing committed records…":"Loading committed records…"}</p>}
    {state.kind==="error"&&<p role="alert">{state.error.message}{state.data!==undefined?" Showing last known data.":""}</p>}
  </>;
}
function JsonDetails({label,value}:{label:string;value:Record<string,unknown>}){
  // React text nodes only; no HTML/Markdown execution or external resources.
  return <details className="tool-details"><summary>{label}</summary><div className="tool-detail-content"><pre>{JSON.stringify(value,null,2)}</pre></div></details>;
}
export function RealConversation({state,refreshing,onRefresh,affected,unverified}:{state:ReadState<JournalEntry[]>;refreshing:boolean;onRefresh:()=>void;affected:readonly number[];unverified:readonly number[]}){
  const rows=state.data??[],page=useRecordPage(rows,12),visible=page.rows;
  return <div className="conversation-panel">
    <div className="conversation-heading"><h3>Visible conversation</h3><span>Sequence order</span></div>
    <ReadNotice state={state} refreshing={refreshing} onRefresh={onRefresh}/>
    {state.kind==="available"&&!rows.length&&<p>No visible journal entries yet.</p>}
    <RecordPager {...page} label="Conversation"/>
    <div className="conversation-list" aria-label="Visible messages and tool history">
      {visible.map(e=>{
        const invalid=e.kind==="review"&&e.roundNumber!==null&&affected.includes(e.roundNumber);
        const local=e.kind==="review"&&e.roundNumber!==null&&unverified.includes(e.roundNumber);
        return <article className={`conversation-entry ${e.author}`} key={e.sequence}>
          <div className="journal-entry-header"><p className="conversation-author">{e.author.toUpperCase()} · {e.kind.replace(/_/g," ")}{e.roundNumber!==null?` · Round ${e.roundNumber}`:""}</p>
          <small>#{e.sequence} · <time dateTime={e.timestamp}>{new Date(e.timestamp).toLocaleTimeString()}</time></small></div>
          <p className="journal-message">{e.text}{e.name!==null?` · ${e.name}`:""}</p>
          {e.source!==null&&<p className="journal-note">Recorded source / reason: {e.source}</p>}
          {e.callId!==null&&<code>Call ID: {e.callId}</code>}
          {invalid?<p role="status">Historical review flagged by artifact integrity failure; not valid evidence.</p>:
            local?<p role="status">Review withheld until image verification succeeds.</p>:e.details&&<JsonDetails label={e.kind==="tool_call"?"Arguments":e.kind==="tool_result"?"Result":"Recorded review"} value={e.details}/>}
        </article>;
      })}
    </div>
    <p className="journal-note">Canonical visible journal only. Calls and results remain separate recorded entries; match their call IDs. No hidden reasoning.</p>
  </div>;
}
export function RealMetrics({state,refreshing,onRefresh,affected,unverified}:{state:ReadState<ObservedMetrics>;refreshing:boolean;onRefresh:()=>void;affected:readonly number[];unverified:readonly number[]}){
  const m=state.data;
  const usagePage=useRecordPage(m?.usageReports??[],10);
  return <div className="metrics-panel">
    <p className="eyebrow">OBSERVED EXECUTION COUNTERS</p>
    <ReadNotice state={state} refreshing={refreshing} onRefresh={onRefresh}/>
    {m&&<>
      <p className="journal-note">Committed metrics snapshot · {m.status}</p>
      <div className="metrics-grid">
        {([["Elapsed",m.elapsedSeconds," s"],["Requests",m.preparedRequests,""],["Reviewed",m.reviewedRounds,""],["Tool errors",m.toolErrors,""]] as const).map(([label,value,suffix])=><div className="metric-card" key={label}><span>{label}</span><strong>{formatObserved(value,suffix)}</strong></div>)}
      </div>
      {(m.integrityFailed||affected.length>0)&&<p role="alert">Artifact integrity failure: affected scores are unavailable. Historical counters remain observed counts, not valid-artifact counts.</p>}
      {unverified.length>0&&<p role="status">Local image verification unavailable; affected scores withheld pending retry.</p>}
      <div className="observed-details">
        <div><span>Provider attempts</span><strong>{formatObserved(m.providerAttempts??null)}</strong></div>
        <div><span>Transport retries</span><strong>{formatObserved(m.providerRetries??null)}</strong></div>
        <div><span>Observed transport errors</span><strong>{formatObserved(m.providerErrors??null)}</strong></div>
      </div>
      <h3 className="metrics-heading">Per-round summary</h3>
      <div className="round-metrics">{maskMetricRounds(m,[...affected,...unverified]).map(r=><div className="round-metric" key={r.roundNumber}>
        <span>Round {r.roundNumber} · {unverified.includes(r.roundNumber)&&!affected.includes(r.roundNumber)?"image verification unavailable":r.status.replace(/_/g," ")}</span>
        <small>{formatObserved(r.score,"/10")} · {formatObserved(r.durationMs," ms")} · {formatObserved(r.successfulPrimitives," primitives")}</small>
      </div>)}</div>
      {!m.rounds.length&&<p>No persisted round metrics yet.</p>}
      <div className="observed-details">
        {([["Completed-round events",m.completedRoundEvents],["Painter requests",m.painterRequests],["Critic requests",m.criticRequests],["Tool calls",m.toolCalls],["Tool results",m.toolResults],["Reported successful primitives",m.successfulPrimitives],["Aggregate input tokens",m.inputTokens],["Aggregate output tokens",m.outputTokens],["Aggregate total tokens",m.totalTokens]] as const).map(([label,value])=><div key={label}><span>{label}</span><strong>{formatObserved(value)}</strong></div>)}
        <div><span>Billing data</span><strong>Unavailable</strong></div>
      </div>
      <h3 className="metrics-heading">Raw usage reports ({m.usageReports.length})</h3>
      <RecordPager {...usagePage} label="Usage reports"/>
      {usagePage.rows.map(r=><JsonDetails key={r.eventId} label={`#${r.eventId} · ${r.agent}${r.roundNumber!==null?` · Round ${r.roundNumber}`:""}`} value={r.usage}/>)}
      {!m.usageReports.length&&<p>No usage reports recorded.</p>}
      <p className="metrics-disclaimer">Observed checkpoint counters, not billing data. Raw usage reports may overlap; never sum them. Scores are subjective.</p>
    </>}
  </div>;
}

import {useState} from "react";
import {LiveActivity,StreamNotice} from "./LiveActivity";
import type {EventProjection} from "../services/eventProjection";
import type {StreamState} from "../services/eventStream";
import type { SavedRound } from "../services/roundMappers";

export function RestRoundFeedback({ round, loading, error, projection, connection, onReconnect }: { round: SavedRound | null; loading: boolean; error: string | null; projection:EventProjection;connection:StreamState;onReconnect:()=>void }) {
  const feedback = round?.feedback;
  const [tab,setTab]=useState<"activity"|"feedback">("activity");
  return <aside className="execution-inspector" aria-label="Execution inspector">
    <h2>Execution inspector</h2>
    <div className="inspector-tabs" aria-label="Inspector views">
      <button type="button" aria-pressed={tab==="activity"} className={tab==="activity"?"selected":""} onClick={()=>setTab("activity")}>Activity</button>
      <button type="button" aria-pressed={tab==="feedback"} className={tab==="feedback"?"selected":""} onClick={()=>setTab("feedback")}>Feedback</button>
      <button type="button" disabled>Logs</button>
      <button type="button" disabled>Metrics</button>
    </div>
    <div className="divider"/>
    <StreamNotice connection={connection} onReconnect={onReconnect}/>
    {tab==="activity"?<LiveActivity projection={projection}/>:<div className="feedback-panel">
      <p className="eyebrow">{round ? `SELECTED ROUND · ${String(round.number).padStart(2,"0")}` : "SELECTED ROUND"}</p>
      {loading ? <p role="status">Loading selected round…</p> : error ? <p role="alert">{error}</p> :
      feedback ? <>
        <div className={`score-decision ${feedback.decision === "STOP" ? "stop" : "continue"}`}><strong>{feedback.score} / 10</strong><span>{feedback.decision}</span></div>
        <p className="subjective-note">Subjective Critic evaluation · recorded review</p>
        <div className="divider"/>
        {([["Strengths",feedback.strengths],["Issues",feedback.issues],["Suggestions",feedback.suggestions]] as const).map(([label,items]) =>
          <section className={`feedback-section ${label === "Strengths" ? "accent" : ""}`} key={label}>
            <h3>{label}</h3>{items.length ? items.map((item,i) => <p key={i}>{item}</p>) : <p>None reported.</p>}
          </section>)}
        <section className="feedback-section"><h3>Rationale</h3><p>{feedback.rationale}</p></section>
        <div className={`decision-notice ${feedback.decision === "STOP" ? "success" : "continue"}`}>
          <strong>{feedback.decision}</strong><span>{feedback.decision === "STOP" ? "Critic recorded STOP for this round; run status and image availability are shown separately." : "Critic requested another round."}</span>
        </div>
      </> : <div className="pending-review"><h3>{round?.status === "error" ? "Review unavailable" : round?.status === "incomplete" ? "Review incomplete" : round ? "Review pending" : "No round selected"}</h3>
        <p>{round?.status === "error" ? "Artifact integrity failure; historical review is not presented as valid." : round?.status === "incomplete" ? "No completed Critic review was committed." : "No saved score or decision is available."}</p></div>}
    </div>}
  </aside>;
}

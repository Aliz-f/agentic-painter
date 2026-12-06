import {useCallback} from "react";
import type {SavedRound} from "../services/roundMappers";
import {comparisonOptions,comparisonService,scoreFor,selectedPairRound,snapshotKey} from "../services/comparison";
import {useRead} from "../hooks/useRead";
import {SavedRoundImage} from "./SavedRoundImage";
import {imageIdentity} from "../services/integrationState";

function CompareSnapshot({id,listed,revision,checks,onVerified}:{id:string;listed:SavedRound;revision:number;checks:Readonly<Record<string,boolean>>;onVerified:(identity:string,valid:boolean)=>void}){
  const key=snapshotKey(listed)+"/"+revision;
  const read=useCallback((signal:AbortSignal)=>comparisonService.readRound(id,listed,signal),[id,key]);
  const {state,refresh}=useRead(key,read);
  const round=state.kind==="available"?state.data:null;
  const score=round&&checks[imageIdentity(round)]!==false?scoreFor(id,round):null;
  return <>
    {state.kind==="error"?<div className="comparison-preview"><p role="alert">{state.error.message}</p><button type="button" className="secondary-button" onClick={()=>void refresh()}>Retry metadata</button></div>:
      !round?<div className="comparison-preview"><p role="status">Loading round metadata…</p></div>:<SavedRoundImage round={round} onVerified={onVerified} blocked={checks[imageIdentity(round)]===false}/>}
    <p className="comparison-summary">Score: {score===null?"Unavailable":`${score}/10`} · {round?.status==="reviewed"&&round.feedback&&checks[imageIdentity(round)]!==false?round.feedback.decision:round?.status==="incomplete"?"Incomplete review":"Review unavailable or pending"}</p>
  </>;
}
export function RealComparison({id,rounds,affected,pair,onPair,onClose,revision,checks,onVerified}:{id:string;rounds:SavedRound[];affected:readonly number[];pair:[number,number];onPair:(pair:[number,number])=>void;onClose:()=>void;revision:number;checks:Readonly<Record<string,boolean>>;onVerified:(identity:string,valid:boolean)=>void}){
  const options=comparisonOptions(id,rounds,affected);
  return <section className="real-comparison" aria-labelledby="real-compare-title">
    <div className="real-compare-heading"><h2 id="real-compare-title">Compare saved rounds</h2><button type="button" className="secondary-button" onClick={onClose}>Close comparison</button></div>
    <p className="comparison-note">Same run · original PNGs · identical aspect ratio. Changing comparison selections does not change the main selected round.</p>
    <div className="comparison-pair">
      {pair.map((n,i)=>{
        const other=pair[1-i],listed=selectedPairRound(id,rounds,n,other,affected);
        return <article className="comparison-card" key={i}>
          <label htmlFor={`compare-round-${i}`}>{i===0?"Left / first round":"Right / second round"}</label>
          <select id={`compare-round-${i}`} className="real-compare-select" value={n} onChange={event=>{
            const next=Number(event.target.value);
            if(!selectedPairRound(id,rounds,next,other,affected))return;
            onPair(i===0?[next,other]:[other,next]);
          }}>
            {!listed&&<option value={n} disabled>Round {n} — unavailable</option>}
            {options.filter(r=>r.number!==other).map(r=><option key={r.number} value={r.number}>Round {String(r.number).padStart(2,"0")}</option>)}
          </select>
          <h3>Round {String(n).padStart(2,"0")}</h3>
          {listed?<CompareSnapshot key={snapshotKey(listed)+"/"+revision} id={id} listed={listed} revision={revision} checks={checks} onVerified={onVerified}/>:<><div className="comparison-preview"><p role="status">Selected snapshot unavailable. Choose another intact saved round.</p></div><p className="comparison-summary">Score and decision unavailable.</p></>}
        </article>;
      })}
    </div>
    {options.length<2&&<p role="status">Fewer than two intact saved snapshots remain available.</p>}
    <p className="score-disclaimer">Critic decisions and scores are subjective observations, not proof of run success.</p>
  </section>;
}

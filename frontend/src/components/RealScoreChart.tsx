import type {SavedRound} from "../services/roundMappers";
import {scorePoints} from "../services/comparison";

export function RealScoreChart({id,rounds,affected,unverified,selected,onSelect}:{id:string;rounds:SavedRound[];affected:readonly number[];unverified:readonly number[];selected:number|null;onSelect:(n:number)=>void}){
  const points=scorePoints(id,rounds,[...affected,...unverified]).map(p=>unverified.includes(p.number)&&!affected.includes(p.number)?{...p,label:"Image verification unavailable"}:p);
  const max=points.length?points[points.length-1].number:1;
  return <section className="real-score-panel" aria-labelledby="real-score-title">
    <h2 id="real-score-title">Critic score trend</h2>
    <p className="score-disclaimer">Recorded subjective scores · 0–10. Scores may decrease; missing or invalid values are not zero.</p>
    {!points.length?<p>No persisted round scores yet.</p>:<>
      <div className="chart-legend"><span><i aria-hidden="true"/> Critic score / 10</span><span>R = painting round</span><span>— = unavailable</span></div>
      <div className="real-score-scroll">
        <div className="real-score-plot" style={{minWidth:Math.max(240,64*max+34)}}>
          <div className="real-score-axis" aria-hidden="true"><span>10</span><span>5</span><span>0</span></div>
          <div className="real-score-columns" style={{gridTemplateColumns:`repeat(${max},minmax(60px,1fr))`}}>
            {points.map(p=><button type="button" className="real-score-column" key={p.number} style={{gridColumn:p.number}}
              aria-label={`Round ${p.number}: ${p.score===null?p.label:p.score+" out of 10, "+p.decision}`}
              aria-pressed={selected===p.number} disabled={p.score===null} onClick={()=>onSelect(p.number)}>
              <span className="real-score-track" aria-hidden="true">
                {p.score!==null&&<span className="real-score-bar" style={{height:`${p.score*10}%`}}><span className="real-score-dot"/><span className="score-bar-label">{p.score}</span></span>}
              </span><span className="real-score-number">R{p.number}</span>
              {p.score===null&&<span className="real-score-value">—</span>}
            </button>)}
          </div>
        </div>
      </div>
      <div className="real-score-table-wrap"><table className="real-score-table">
        <caption>Recorded values by round</caption><thead><tr><th scope="col">Round</th><th scope="col">Score / 10</th><th scope="col">Decision / state</th></tr></thead>
        <tbody>{points.map(p=><tr key={p.number}><th scope="row"><button type="button" className="secondary-button" disabled={p.score===null} aria-pressed={selected===p.number} onClick={()=>onSelect(p.number)}>Round {p.number}</button></th><td>{p.score===null?"Unavailable":p.score}</td><td>{p.decision??p.label}</td></tr>)}</tbody>
      </table></div>
    </>}
  </section>;
}

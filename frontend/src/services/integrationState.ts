import type {HistoryRun,RunStatus} from "../types/studio.ts";
import {isActive} from "./apiMappers.ts";
import type {SavedRound} from "./roundMappers.ts";
import {ApiError} from "./apiClient.ts";

// Fresh detail wins over an older history row. No inferred completion from absence.
export function knownActiveFromHistory(previous:string|null,items:readonly HistoryRun[]):string|null {
  return items.find(isActive)?.id??(previous&&items.some(r=>r.id===previous&&!isActive(r))?null:previous);
}
export function statusChanged(previous:{id:string;status:RunStatus;stopReason:string|null}|null,next:HistoryRun):boolean{
  return previous===null||previous.id!==next.id||previous.status!==next.status||previous.stopReason!==next.stopReason;
}
export function imageIdentity(r:SavedRound):string {
  return `${r.runId}/${r.number}/${r.imageSha256}`;
}
// Network/rejected/aborted reads do not establish corruption. A failed
// verification or explicit missing/failed artifact response is locally unsafe.
export function blocksImage(error:unknown):boolean{
  return error instanceof ApiError&&(error.kind==="protocol"||error.kind==="not-found"||error.status===500);
}
export function updateImageChecks(previous:Readonly<Record<string,boolean>>,identity:string,valid:boolean):Record<string,boolean>{
  if(previous[identity]===valid)return previous;
  return {...previous,[identity]:valid};
}
export function localUnverifiedRounds(rounds:readonly SavedRound[],checks:Readonly<Record<string,boolean>>):number[]{
  return rounds.filter(r=>checks[imageIdentity(r)]===false).map(r=>r.number);
}

export function combineAffected(rounds:readonly {number:number;status:string}[],metrics:readonly {roundNumber:number;status:string}[],...sources:(readonly number[])[]):number[]{
  return [...new Set([...sources.flat(),...rounds.filter(r=>r.status==="error").map(r=>r.number),...metrics.filter(r=>r.status==="error").map(r=>r.roundNumber)])].sort((a,b)=>a-b);
}

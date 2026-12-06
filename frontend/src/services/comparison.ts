import {isRunId} from "./apiMappers.ts";
import {isRoundNumber,roundImagePath,sameRoundSnapshot} from "./roundMappers.ts";
import type {SavedRound} from "./roundMappers.ts";
import {ApiError} from "./apiClient.ts";
import {roundService} from "./roundService.ts";

export function comparable(id:string,r:SavedRound|null|undefined,affected:readonly number[]=[]):r is SavedRound{
  return !!r&&isRunId(id)&&r.runId===id&&isRoundNumber(r.number)&&
    ["reviewed","snapshot_saved","incomplete"].includes(r.status)&&!affected.includes(r.number)&&
    typeof r.imageSha256==="string"&&/^[a-f0-9]{64}$/.test(r.imageSha256)&&r.imageUrl===roundImagePath(id,r.number);
}
export function scoreFor(id:string,r:SavedRound,affected:readonly number[]=[]):number|null{
  const score=r.feedback?.score;
  return comparable(id,r,affected)&&r.status==="reviewed"&&
    typeof r.reviewSha256==="string"&&/^[a-f0-9]{64}$/.test(r.reviewSha256)&&
    typeof score==="number"&&Number.isFinite(score)&&score>=0&&score<=10?score:null;
}
export interface ScorePoint {number:number;score:number|null;decision:"STOP"|"CONTINUE"|null;label:string}
export function scorePoints(id:string,rounds:readonly SavedRound[],affected:readonly number[]=[]):ScorePoint[]{
  return rounds.filter(r=>r.runId===id&&isRoundNumber(r.number)).slice().sort((a,b)=>a.number-b.number).map(r=>{
    const score=scoreFor(id,r,affected);
    return {number:r.number,score,decision:comparable(id,r,affected)&&r.status==="reviewed"&&r.reviewSha256&&/^[a-f0-9]{64}$/.test(r.reviewSha256)&&(score!==null||r.feedback?.score===null)?r.feedback!.decision:null,
      label:score!==null?"Reviewed":r.status==="error"||affected.includes(r.number)?"Artifact unavailable":
        r.status==="incomplete"?"Incomplete":r.status==="pending"?"Pending":r.status==="snapshot_saved"?"Review pending":"Score unavailable"};
  });
}
export function comparisonOptions(id:string,rounds:readonly SavedRound[],affected:readonly number[]=[]):SavedRound[]{
  return rounds.filter(r=>comparable(id,r,affected)).slice().sort((a,b)=>a.number-b.number);
}
export function initialPair(options:readonly SavedRound[],selected:number|null):[number,number]|null{
  if(options.length<2)return null;
  const last=options[options.length-1].number;
  const right=options.some(r=>r.number===selected)?selected!:last;
  const left=options.find(r=>r.number!==right)!.number;
  return [left,right];
}
export function selectedPairRound(id:string,rounds:readonly SavedRound[],number:number,other:number,affected:readonly number[]=[]):SavedRound|null{
  if(number===other)return null;
  const row=rounds.find(r=>r.number===number);
  return comparable(id,row,affected)?row:null;
}
export function snapshotKey(r:SavedRound):string{
  return `${r.runId}/${r.number}/${r.status}/${r.imageSha256}/${r.reviewSha256}`;
}
// List/detail GETs are independent. Require the exact selected saved snapshot
// before allowing the existing PNG verifier to retrieve bytes.
export function createComparisonService(service=roundService){
  return {
    async readRound(id:string,listed:SavedRound,signal?:AbortSignal):Promise<SavedRound>{
      if(!comparable(id,listed))throw new ApiError("input","Saved comparison round unavailable.");
      const detail=await service.getRound(id,listed.number,signal);
      if(signal?.aborted)throw new ApiError("aborted","Request canceled.");
      if(!comparable(id,detail)||!sameRoundSnapshot(listed,detail))throw new ApiError("conflict","Round changed during retrieval. Refresh details.");
      return detail;
    },
  };
}
export const comparisonService=createComparisonService();

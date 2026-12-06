import {ApiError,createApiClient,protocolError} from "./apiClient.ts";
import {isRunId,isActive} from "./apiMappers.ts";
import type {RunDetail} from "./apiMappers.ts";
import {isRoundNumber,roundImagePath,sameRoundSnapshot} from "./roundMappers.ts";
import type {SavedRound} from "./roundMappers.ts";
import {createRunService} from "./runService.ts";
import {createRoundService} from "./roundService.ts";

export interface DownloadArtifact {blob:Blob;filename:string}
export function pngUnavailable(id:string,round:SavedRound|null,affected:readonly number[]):string|null {
  if(!round||round.runId!==id||!isRunId(id)||!isRoundNumber(round.number))return "Select a saved painting round.";
  if(round.status==="error"||affected.includes(round.number))return "This round is unavailable for verified artifact download.";
  if(!round.imageSha256||!/^[a-f0-9]{64}$/.test(round.imageSha256)||round.imageUrl!==roundImagePath(id,round.number))return "No committed PNG is available for this round.";
  return null;
}
export function zipUnavailable(id:string,run:RunDetail|null,rounds:readonly SavedRound[],integrityFailed=false):string|null {
  if(!run||!isRunId(id)||run.id!==id)return "Run metadata is unavailable.";
  if(isActive(run))return "Evidence ZIP is available only after the run ends.";
  if(integrityFailed||run.integrityFailed||run.stopReasonCode==="artifact_integrity"||run.affectedRounds.length>0||rounds.some(r=>r.status==="error"||r.runId!==id))return "Evidence ZIP unavailable: artifact integrity or verification restriction.";
  return null;
}
function assertReady(reason:string|null){if(reason!==null)throw new ApiError("input",reason);}
function checkCanceled(signal?:AbortSignal){if(signal?.aborted)throw new ApiError("aborted","Download canceled.");}
const roundFilename=(id:string,n:number)=>`painting-${id}-round_${String(n).padStart(3,"0")}.png`;
const zipFilename=(id:string)=>`painting-${id}.zip`;

// The backend checks each registered artifact digest and builds the archive.
// This is a conservative ZIP envelope check, NOT a second extraction/CRC verifier.
export function verifyZipEnvelope(bytes:ArrayBuffer):Blob {
  const view=new DataView(bytes);
  if(view.byteLength<22||view.getUint32(0,true)!==0x04034b50)throw protocolError();
  const end=view.byteLength-22;
  // Backend ZipFile generates a single-disk archive without an archive comment.
  if(view.getUint32(end,true)!==0x06054b50||view.getUint16(end+4,true)!==0||view.getUint16(end+6,true)!==0||view.getUint16(end+20,true)!==0)throw protocolError();
  const entries=view.getUint16(end+10,true),size=view.getUint32(end+12,true),offset=view.getUint32(end+16,true);
  if(entries<3||entries>63||view.getUint16(end+8,true)!==entries||offset<30||size<46*entries||offset+size!==end||view.getUint32(offset,true)!==0x02014b50)throw protocolError();
  return new Blob([bytes],{type:"application/zip"});
}
function sameTerminal(a:RunDetail,b:RunDetail){
  return a.id===b.id&&a.status===b.status&&a.finishedAt===b.finishedAt&&a.stopReasonCode===b.stopReasonCode&&a.roundsReviewed===b.roundsReviewed;
}
export function createArtifactService(client=createApiClient()){
  const runs=createRunService(client),rounds=createRoundService(client);
  return {
    async downloadPng(id:string,selected:SavedRound,signal?:AbortSignal):Promise<DownloadArtifact>{
      assertReady(pngUnavailable(id,selected,[]));checkCanceled(signal);
      const [run,fresh]=await Promise.all([runs.getRun(id,signal),rounds.getRound(id,selected.number,signal)]);
      assertReady(pngUnavailable(id,fresh,run.affectedRounds));
      // A review can be committed after selection; unchanged original PNG identity is sufficient.
      if(fresh.imageSha256!==selected.imageSha256||fresh.imageUrl!==selected.imageUrl)throw new ApiError("conflict","Saved image changed. Refresh details and retry.");
      const blob=await rounds.getImage(fresh,signal);
      const [after,afterRound]=await Promise.all([runs.getRun(id,signal),rounds.getRound(id,selected.number,signal)]);
      assertReady(pngUnavailable(id,afterRound,after.affectedRounds));
      if(afterRound.imageSha256!==fresh.imageSha256||afterRound.imageUrl!==fresh.imageUrl)throw new ApiError("conflict","Saved image changed during download. Refresh details and retry.");
      checkCanceled(signal);
      return {blob,filename:roundFilename(id,fresh.number)};
    },
    async downloadZip(id:string,signal?:AbortSignal):Promise<DownloadArtifact>{
      if(!isRunId(id))throw new ApiError("input","Invalid run identifier.");
      checkCanceled(signal);
      const [run,rows]=await Promise.all([runs.getRun(id,signal),rounds.getRounds(id,signal)]);
      assertReady(zipUnavailable(id,run,rows));checkCanceled(signal);
      let bytes:ArrayBuffer;
      try{bytes=await client.zip(`/api/v1/runs/${id}/export`,signal);}
      catch(error){
        if(error instanceof ApiError&&error.status===409)throw new ApiError("conflict","Run is active or changed during export. Refresh details and retry.",409);
        if(error instanceof ApiError&&error.status===500)throw new ApiError("server","Backend refused the evidence ZIP. Artifact integrity or export validation may have failed. Refresh details.",500);
        throw error;
      }
      const blob=verifyZipEnvelope(bytes);
      const [after,afterRows]=await Promise.all([runs.getRun(id,signal),rounds.getRounds(id,signal)]);
      assertReady(zipUnavailable(id,after,afterRows));
      if(!sameTerminal(run,after)||rows.length!==afterRows.length||rows.some((r,i)=>!sameRoundSnapshot(r,afterRows[i])))throw new ApiError("conflict","Run evidence changed during download. Refresh details and retry.");
      checkCanceled(signal);
      return {blob,filename:zipFilename(id)};
    },
  };
}
export const artifactService=createArtifactService();

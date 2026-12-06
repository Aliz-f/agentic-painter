import {useLayoutEffect,useRef,useState} from "react";
import type {RunDetail} from "../services/apiMappers";
import type {SavedRound} from "../services/roundMappers";
import {artifactService,pngUnavailable,zipUnavailable} from "../services/artifactService";
import {initiateDownload} from "../services/browserDownload";
import {ApiError} from "../services/apiClient";

export function ArtifactActions({id,run,round,rounds,affected,integrityFailed,fresh,onReconcile,compareAvailable,onCompare}:{
  id:string;run:RunDetail|null;round:SavedRound|null;rounds:SavedRound[];affected:readonly number[];
  integrityFailed:boolean;fresh:boolean;onReconcile:()=>void;compareAvailable:boolean;onCompare:()=>void;
}){
  const pngReason=(!fresh?"Refresh current run metadata first.":null)??pngUnavailable(id,round,affected);
  const zipReason=(!fresh?"Refresh current run metadata first.":null)??zipUnavailable(id,run,rounds,integrityFailed);
  const [busy,setBusy]=useState<"png"|"zip"|null>(null);
  const [notice,setNotice]=useState<{error:boolean;text:string}|null>(null);
  const active=useRef<AbortController|null>(null);
  // A changed identity or newly known integrity restriction cancels the download
  // before stale results can launch browser navigation. Run route is keyed by id.
  const key=`${id}/${round?.number}/${round?.imageSha256}/${pngReason}/${zipReason}/${run?.status}/${run?.finishedAt}/${run?.stopReasonCode}`;
  useLayoutEffect(()=>{setBusy(null);return()=>{active.current?.abort();active.current=null;};},[key]);
  useLayoutEffect(()=>{setNotice(null);},[id,round?.number,round?.imageSha256]);
  async function download(kind:"png"|"zip"){
    if(active.current||(kind==="png"?pngReason:zipReason)!==null)return;
    const controller=new AbortController();active.current=controller;setBusy(kind);setNotice(null);
    try{
      const artifact=kind==="png"&&round?await artifactService.downloadPng(id,round,controller.signal):await artifactService.downloadZip(id,controller.signal);
      if(controller.signal.aborted||active.current!==controller)return;
      initiateDownload(artifact);
      setNotice({error:false,text:`Browser download requested: ${artifact.filename}. Check your browser downloads.`});
    }catch(error){
      if(controller.signal.aborted||active.current!==controller)return;
      setNotice({error:true,text:error instanceof ApiError?error.message:"Unable to initiate the browser download."});
      onReconcile();
    }finally{
      if(active.current===controller){active.current=null;setBusy(null);}
    }
  }
  return <>
    <div className="artifact-actions">
      <button type="button" className="secondary-button" disabled={busy!==null||pngReason!==null} onClick={()=>void download("png")}>{busy==="png"?"Retrieving PNG…":"Download PNG"}</button>
      <button type="button" className="secondary-button" disabled={!compareAvailable} onClick={onCompare}>Compare rounds</button>
      <button type="button" className="secondary-button" disabled={busy!==null||zipReason!==null} onClick={()=>void download("zip")}>{busy==="zip"?"Retrieving ZIP…":"Export ZIP"}</button>
    </div>
    {pngReason&&<p className="artifact-note">PNG: {pngReason}</p>}
    {zipReason&&<p className="artifact-note">ZIP: {zipReason}</p>}
    {run&&(run.status==="failed"||run.status==="interrupted")&&!zipReason&&<p className="artifact-note">ZIP contains available execution evidence, not proof of a successful painting.</p>}
    {notice&&<p role={notice.error?"alert":"status"} className="artifact-note">{notice.text}</p>}
    <p className="artifact-note">Original backend bytes. Compare two intact snapshots from this run.</p>
  </>;
}

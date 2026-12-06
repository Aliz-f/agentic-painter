import {useRef,useState} from "react";
import {runService} from "../services/runService";
import {isActive} from "../services/apiMappers";
import {ApiError} from "../services/apiClient";
import type {RunDetail} from "../services/apiMappers";
export function StopRun({run,fresh,onReconcile}:{run:RunDetail;fresh:boolean;onReconcile:()=>void}){
 const [confirm,setConfirm]=useState(false),[pending,setPending]=useState(false);
 const [notice,setNotice]=useState(""),[requested,setRequested]=useState(false);
 const busy=useRef(false);
 if(!isActive(run))return null;
 async function stop(){
  if(busy.current||requested||!fresh)return;
  busy.current=true;setPending(true);setConfirm(false);setNotice("");
  try{
   await runService.cancelRun(run.id);
   setRequested(true);setNotice("Stop requested. Waiting for the backend to record interruption.");
  }catch(error){
   setNotice(error instanceof ApiError&&error.kind==="conflict"?"This run is no longer cancellable by the web backend. It may have ended or be owned by the CLI.":"Stop could not be confirmed. Refresh the run before explicitly retrying.");
  }finally{busy.current=false;setPending(false);onReconcile();}
 }
 return <div className="stop-run">
   {!confirm?<button type="button" className="stop-button" disabled={!fresh||pending||requested} onClick={()=>setConfirm(true)}>{pending?"Requesting stop…":requested?"Stop requested":"Stop generation"}</button>:
   <div className="stop-confirm"><p>Interrupt this run? Saved paintings and reviews are retained. The run cannot resume.</p><button type="button" className="stop-button" onClick={()=>void stop()} disabled={!fresh||pending}>Confirm stop</button><button type="button" className="secondary-button" onClick={()=>setConfirm(false)}>Keep generating</button></div>}
   {notice&&<p role="status">{notice}</p>}
 </div>;
}

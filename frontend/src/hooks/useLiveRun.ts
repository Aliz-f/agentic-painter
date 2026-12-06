import {useCallback,useEffect,useRef,useState} from "react";
import {runService} from "../services/runService";
import {roundService} from "../services/roundService";
import type {RunDetail} from "../services/apiMappers";
import type {SavedRound} from "../services/roundMappers";
import {ApiError} from "../services/apiClient";
import {createReconciler} from "../services/reconcile";
import {consumeRunEvents} from "../services/eventStream";
import {useLiveInspector} from "./useLiveInspector";
import {invalidatesInspector} from "../services/inspectorService";
import type {StreamState} from "../services/eventStream";
import {applyEvent,emptyProjection} from "../services/eventProjection";
import type {EventProjection} from "../services/eventProjection";
import type {ReadState} from "./useRead";
interface Snapshot {run:RunDetail;rounds:SavedRound[]}
export function useLiveRun(id:string){
  const inspector=useLiveInspector(id);
  const requestInspector=inspector.request,resetInspector=inspector.reset;
  const [snapshot,setSnapshot]=useState<ReadState<Snapshot>>({kind:"loading"});
  const [refreshing,setRefreshing]=useState(false);
  const reconcile=useRef<ReturnType<typeof createReconciler<Snapshot>>|null>(null);
  const request=useCallback(()=>{void reconcile.current?.request();requestInspector();},[requestInspector]);
  const [projection,setProjection]=useState<EventProjection>(emptyProjection);
  const projectionRef=useRef<EventProjection>(emptyProjection());
  const [connection,setConnection]=useState<StreamState>({status:"checking",message:"Opening saved event journal."});
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const r=createReconciler(async signal=>{
      const [run,rounds]=await Promise.allSettled([runService.getRun(id,signal),roundService.getRounds(id,signal)]);
      if(run.status==="rejected")throw run.reason;
      if(rounds.status==="rejected")throw rounds.reason;
      return {run:run.value,rounds:rounds.value};
    },value=>setSnapshot({kind:"available",data:value}),
      error=>setSnapshot(old=>({kind:"error",error:error instanceof ApiError?error:new ApiError("network","Unable to reconcile saved run."),data:old.data})),setRefreshing);
    reconcile.current=r;void r.request();
    return()=>{r.stop();if(reconcile.current===r)reconcile.current=null;};
  },[id]);
  useEffect(()=>{
    const c=new AbortController();
    void consumeRunEvents({runId:id,cursor:projectionRef.current.cursor,signal:c.signal,
      onEvent:event=>{if(c.signal.aborted)return;const next=applyEvent(projectionRef.current,event);projectionRef.current=next;setProjection(next);if(invalidatesInspector(event.type))requestInspector();},
      onState:state=>{if(!c.signal.aborted)setConnection(state);},
      onReset:()=>{if(c.signal.aborted)return;reconcile.current?.reset();resetInspector();const next=emptyProjection();projectionRef.current=next;setProjection(next);setSnapshot({kind:"loading"});},
      onReconcile:()=>{if(!c.signal.aborted)request();},
    }).catch(()=>{if(!c.signal.aborted)setConnection({status:"disconnected",message:"Unable to open event journal. Reconnect manually."});});
    return()=>c.abort();
  },[id,attempt,request,requestInspector,resetInspector]);
  const reconnect=useCallback(()=>setAttempt(a=>a+1),[]);
  // Mounted with a run-id key by the route; none of these states cross runs.
  return {snapshot,refreshing,request,projection,connection,reconnect,inspector};
}

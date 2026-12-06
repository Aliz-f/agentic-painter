import {useCallback,useEffect,useRef,useState} from "react";
import {inspectorService} from "../services/inspectorService";
import type {JournalEntry,ObservedMetrics} from "../services/inspectorService";
import {createReconciler} from "../services/reconcile";
import {ApiError} from "../services/apiClient";
import type {ReadState} from "./useRead";

function useProjection<T>(id:string,read:(id:string,signal:AbortSignal)=>Promise<T>){
  const [state,setState]=useState<ReadState<T>>({kind:"loading"});
  const [refreshing,setRefreshing]=useState(false);
  const ref=useRef<ReturnType<typeof createReconciler<T>>|null>(null);
  useEffect(()=>{
    const r=createReconciler(signal=>read(id,signal),data=>setState({kind:"available",data}),
      error=>setState(old=>({kind:"error",error:error instanceof ApiError?error:new ApiError("network","Unable to read inspector data."),data:old.data})),setRefreshing);
    ref.current=r;void r.request();
    return()=>{r.stop();if(ref.current===r)ref.current=null;};
  },[id,read]);
  const request=useCallback(()=>{void ref.current?.request();},[]);
  const reset=useCallback(()=>{ref.current?.reset();setState({kind:"loading"});},[]);
  return {state,refreshing,request,reset};
}
export function useLiveInspector(id:string){
  const conversation=useProjection<JournalEntry[]>(id,inspectorService.getConversation);
  const metrics=useProjection<ObservedMetrics>(id,inspectorService.getMetrics);
  const requestConversation=conversation.request,requestMetrics=metrics.request;
  const resetConversation=conversation.reset,resetMetrics=metrics.reset;
  const request=useCallback(()=>{requestConversation();requestMetrics();},[requestConversation,requestMetrics]);
  const reset=useCallback(()=>{resetConversation();resetMetrics();},[resetConversation,resetMetrics]);
  return {conversation,metrics,request,reset};
}

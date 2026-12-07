import {createApiClient,ApiError,protocolError} from "./apiClient.ts";
import {isRunId} from "./apiMappers.ts";
import {isRoundNumber} from "./roundMappers.ts";
import type {RunStatus} from "../types/studio.ts";
import type {SavedRoundStatus} from "../types/api.ts";

type JsonObject=Record<string,unknown>;
const obj=(v:unknown):JsonObject=>{if(typeof v!=="object"||v===null||Array.isArray(v))throw protocolError();return v as JsonObject;};
const str=(v:unknown):string=>{if(typeof v!=="string")throw protocolError();return v;};
const count=(v:unknown,min=0):number=>{if(typeof v!=="number"||!Number.isSafeInteger(v)||v<min)throw protocolError();return v;};
const number=(v:unknown,max=Infinity):number=>{if(typeof v!=="number"||!Number.isFinite(v)||v<0||v>max)throw protocolError();return v;};
const nullableNumber=(v:unknown,max=Infinity)=>v===null?null:number(v,max);
const nullableCount=(v:unknown)=>v===null?null:count(v);
const array=(v:unknown):unknown[]=>{if(!Array.isArray(v))throw protocolError();return v;};
const round=(v:unknown):number|null=>{if(v===0||v===null)return null;if(!isRoundNumber(v))throw protocolError();return v;};
const author=(v:unknown):"user"|"painter"|"critic"|"system"=>{if(v===undefined||v===null||v==="system")return "system";if(v==="user"||v==="painter"||v==="critic")return v;throw protocolError();};
const runStatuses:RunStatus[]=["queued","running","completed","failed","interrupted"];
const roundStatuses:SavedRoundStatus[]=["pending","snapshot_saved","reviewed","incomplete","error"];
const runStatus=(v:unknown)=>{if(!runStatuses.includes(v as RunStatus))throw protocolError();return v as RunStatus;};
const roundStatus=(v:unknown)=>{if(!roundStatuses.includes(v as SavedRoundStatus))throw protocolError();return v as SavedRoundStatus;};
const kinds=["message","tool_call","tool_result","review","painter_handoff","run_end"] as const;
type Kind=typeof kinds[number];
export interface JournalEntry {
  sequence:string; timestamp:string; roundNumber:number|null; author:ReturnType<typeof author>; kind:Kind;
  text:string; source:string|null; name:string|null; callId:string|null; details:JsonObject|null;
}
export function decodeConversation(value:unknown):JournalEntry[]{
  let previous=0;
  return array(value).map(value=>{
    const row=obj(value),seq=count(row.sequence,1);
    // This projection intentionally omits non-conversation events: gaps are normal.
    // Reject unsafe JSON numeric sequences rather than silently round them.
    if(seq<=previous)throw protocolError();previous=seq;
    const timestamp=str(row.timestamp);if(!Number.isFinite(Date.parse(timestamp)))throw protocolError();
    if(!kinds.includes(row.kind as Kind))throw protocolError();
    const kind=row.kind as Kind, who=author(row.author),roundNumber=round(row.round_number);
    let text="",source:string|null=null,name:string|null=null,callId:string|null=null,details:JsonObject|null=null;
    if(kind==="message"){
      text=who==="user"?str(row.subject):str(row.text);
      source=row.source===undefined?null:str(row.source);
    }else if(kind==="tool_call"||kind==="tool_result"){
      name=str(row.name);callId=row.id===null||row.id===undefined?null:str(row.id);
      details=obj(kind==="tool_call"?row.arguments:row.result);
      text=kind==="tool_call"?"Tool call":"Tool result";
    }else if(kind==="review"){
      details=obj(row.review);if(details.round_number!==roundNumber)throw protocolError();
      text="Recorded Critic review";
    }else if(kind==="painter_handoff"){
      text=str(row.text);source=str(row.reason);
    }else{
      text=`Recorded run end: ${runStatus(row.status)}`;
      source=row.reason===undefined||row.reason===null?null:str(row.reason);
    }
    return {sequence:String(seq),timestamp,roundNumber,author:who,kind,text,source,name,callId,details};
  });
}
export interface ObservedRound {
  roundNumber:number;status:SavedRoundStatus;durationMs:number|null;score:number|null;successfulPrimitives:number|null;
}
export interface UsageReport {eventId:string;roundNumber:number|null;agent:ReturnType<typeof author>;usage:JsonObject}
export interface ObservedMetrics {
  runId:string;status:RunStatus;elapsedSeconds:number|null;reviewedRounds:number;completedRoundEvents:number;
  preparedRequests:number;painterRequests:number;criticRequests:number;toolCalls:number;toolResults:number;toolErrors:number;
  providerAttempts?:number|null;providerRetries?:number|null;providerErrors?:number|null;
  successfulPrimitives:number|null;inputTokens:null;outputTokens:null;totalTokens:null;usageReports:UsageReport[];
  rounds:ObservedRound[];integrityFailed:boolean;affectedRounds:number[];
}
export function decodeMetrics(value:unknown,expectedId:string):ObservedMetrics{
  const r=obj(value);if(!isRunId(expectedId)||r.run_id!==expectedId)throw protocolError();
  if(r.input_tokens!==null||r.output_tokens!==null||r.total_tokens!==null)throw protocolError();
  let prev=0;
  const rounds=array(r.rounds).map(value=>{
    const row=obj(value),n=row.round_number;if(!isRoundNumber(n)||n<=prev)throw protocolError();prev=n;
    const status=roundStatus(row.status),metrics=row.painter_metrics===null?null:obj(row.painter_metrics);
    const score=nullableNumber(row.critic_score,10);
    return {roundNumber:n,status,durationMs:nullableCount(row.duration_ms),score:status==="error"?null:score,
      successfulPrimitives:metrics?.successful_primitives===undefined?null:nullableCount(metrics.successful_primitives)};
  });
  const integrity=r.artifact_integrity===null?null:obj(r.artifact_integrity);
  if(integrity!==null&&integrity.status!=="failed")throw protocolError();
  const affected=integrity===null?[]:array(integrity.affected_rounds).map(n=>{if(!isRoundNumber(n))throw protocolError();return n;});
  let lastUsage=0;
  const usageReports=array(r.usage_reports).map(value=>{
    const row=obj(value),eventId=count(row.event_id,1);if(eventId<=lastUsage)throw protocolError();lastUsage=eventId;
    return {eventId:String(eventId),roundNumber:round(row.round_number),agent:author(row.agent),usage:obj(row.usage)};
  });
  return {runId:expectedId,status:runStatus(r.status),elapsedSeconds:nullableNumber(r.elapsed_seconds),
    reviewedRounds:count(r.rounds_reviewed),completedRoundEvents:count(r.rounds_completed_events),preparedRequests:count(r.model_requests_prepared),
    painterRequests:count(r.painter_model_requests),criticRequests:count(r.critic_model_requests),toolCalls:count(r.tool_calls),
    toolResults:count(r.tool_results),toolErrors:count(r.tool_errors),successfulPrimitives:nullableCount(r.reported_successful_primitives),
    ...(r.provider_attempts===undefined?{}:{providerAttempts:nullableCount(r.provider_attempts)}),
    ...(r.provider_retries===undefined?{}:{providerRetries:nullableCount(r.provider_retries)}),
    ...(r.provider_errors===undefined?{}:{providerErrors:nullableCount(r.provider_errors)}),
    inputTokens:null,outputTokens:null,totalTokens:null,usageReports,rounds,integrityFailed:integrity!==null,affectedRounds:[...new Set(affected)]};
}
export function createInspectorService(client=createApiClient()){
  function path(id:string,endpoint:"conversation"|"metrics"){
    if(!isRunId(id))throw new ApiError("input","Invalid run identifier.");
    return `/api/v1/runs/${id}/${endpoint}`;
  }
  return {
    async getConversation(id:string,signal?:AbortSignal){return client.json(path(id,"conversation"),200,decodeConversation,{signal});},
    async getMetrics(id:string,signal?:AbortSignal){return client.json(path(id,"metrics"),200,v=>decodeMetrics(v,id),{signal});},
  };
}
export const inspectorService=createInspectorService();
export const invalidatesInspector=(type:string)=>["run.started","round.started","painter.completed","critic.completed","tool.called","tool.completed","agent.message","painter.handoff","model.requested","model.result","model.usage","canvas.updated","critic.feedback","round.completed","run.completed","run.failed","run.interrupted"].includes(type);
export function formatObserved(value:number|null,suffix=""){return value===null?"Unavailable":`${value}${suffix}`;}
export function maskMetricRounds(metrics:ObservedMetrics,affected:readonly number[]):ObservedRound[]{
  const invalid=new Set([...metrics.affectedRounds,...affected]);
  return metrics.rounds.map(r=>invalid.has(r.roundNumber)?{...r,status:"error",score:null}:r);
}

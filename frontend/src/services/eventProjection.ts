import type {RunEvent} from "./eventStream.ts";
import {isRoundNumber} from "./roundMappers.ts";
export interface ActivityRecord {id:string;type:string;roundNumber:number|null;timestamp:string;agent:"painter"|"critic"|"system";message:string}
export interface ActiveModelRequest {number:number;agent:"painter"|"critic";roundNumber:number|null;startedAt:string;timeout:number;attempt:number;maxAttempts:number;backoff:boolean;attemptStartedAt?:string;attemptTimeout?:number}
export interface EventProjection {activeModel:ActiveModelRequest|null;lastModelResponseSeconds:number|null;lastModelError:string|null;terminalDiagnostic:string|null;records:ActivityRecord[];cursor:string;painter:string;critic:string;affectedRounds:number[];terminal:"completed"|"failed"|"interrupted"|null}
export const emptyProjection=():EventProjection=>({activeModel:null,lastModelResponseSeconds:null,lastModelError:null,terminalDiagnostic:null,records:[],cursor:"0",painter:"No recorded stage",critic:"No recorded stage",affectedRounds:[],terminal:null});
const labels:Record<string,string>={"run.started":"Run started","round.started":"Round started","painter.started":"Painter started","tool.called":"Tool called","tool.completed":"Tool completed","canvas.updated":"Saved PNG committed","painter.completed":"Painter turn completed","critic.started":"Critic started","critic.feedback":"Critic feedback committed","critic.completed":"Critic turn completed","round.completed":"Round completed","run.completed":"Run completed","run.failed":"Run failed","run.interrupted":"Run interrupted","model.requested":"Model request prepared","model.attempt":"Provider attempt started","model.result":"Provider attempt ended","agent.message":"Visible agent message recorded","painter.handoff":"Painter handoff recorded","model.usage":"Model usage report recorded"};
const validCount=(v:unknown,max:number):v is number=>typeof v==="number"&&Number.isInteger(v)&&v>0&&v<=max;
const validSeconds=(v:unknown):v is number=>typeof v==="number"&&Number.isFinite(v)&&v>=0&&v<=86400;
const failureLabels:Record<string,string>={
 provider_timeout:"Provider timed out; check model load, VPN and execution limits.",
 provider_connection:"Provider connection failed; check host and container DNS, VPN and TLS.",
 provider_authentication:"Provider authentication/permission failed; check the credential.",
 provider_rate_limit:"Provider rate or capacity limit.",
 provider_unavailable:"Provider gateway or service unavailable.",
 provider_request_rejected:"Provider rejected the request; check model and request compatibility.",
 provider_server_error:"Unexpected provider server error.",
 provider_unclassified:"Unclassified model client failure."
};
const terminalLabels:Record<string,string>={
 ...failureLabels,
 timeout:"Overall run deadline reached. Review RUN_TIMEOUT_SECONDS.",
 painter_request_timeout:"Painter request deadline reached. Review MODEL_REQUEST_SECONDS and check VPN and provider load.",
 critic_request_timeout:"Critic request deadline reached. Review MODEL_REQUEST_SECONDS and check VPN and provider load.",
 painter_turn_timeout:"Painter hard turn deadline reached. Review Painter and refinement turn budgets.",
 critic_turn_timeout:"Critic hard turn deadline reached. Review CRITIC_TURN_SECONDS.",
 model_call_limit:"Model request or transport attempt budget exhausted.",
 painter_no_artwork:"Painter did not commit drawing before the execution guard stopped it.",
 critic_call_limit:"Critic exhausted allowed requests without a valid review.",
 critic_turn_time_limit:"Critic exhausted its turn time without a valid review.",
 stalled_refinement:"Repeated reviewed image hashes without Critic approval.",
 cancelled_by_user:"User interruption; existing evidence is retained.",
 cancelled:"Execution cancelled; check local server or shutdown.",
 model_malformed_function_call:"Model returned malformed tool-call JSON.",
 model_token_limit:"Model response reached its output token limit.",
 model_response_error:"ADK could not process the model response.",
 process_restart:"Execution interrupted by process restart."
};
const retryLabels:Record<string,string>={not_retryable:"Not retryable.",retry_limit:"Retry limit exhausted.",attempt_budget:"Run attempt budget exhausted.",deadline_budget:"Insufficient remaining deadline.",streaming_not_retried:"Streaming responses are not retried."};
const knownFailure=(v:unknown)=>typeof v==="string"&&Object.prototype.hasOwnProperty.call(failureLabels,v)?failureLabels[v]:"Model transport failed.";
export function applyEvent(previous:EventProjection,e:RunEvent):EventProjection{
  const next={...previous,cursor:e.id};let message=Object.prototype.hasOwnProperty.call(labels,e.type)?labels[e.type]:"Unrecognized recorded event";
  if(e.type==="tool.called"||e.type==="tool.completed"){
    const name=e.payload.name;
    if(typeof name==="string"&&/^[A-Za-z0-9_.-]{1,80}$/.test(name))message+=` · ${name}`;
    const result=e.payload.result;
    if(e.type==="tool.completed"&&typeof result==="object"&&result!==null){
      if("status" in result&&typeof result.status==="string"&&/^[a-z_]{1,40}$/.test(result.status))message+=` · ${result.status}`;
      else if("error" in result)message+=" · error reported";
    }
  }
  if(e.type==="model.requested"){
    const p=e.payload;
    next.activeModel=validCount(p.number,3000)&&validSeconds(p.effective_timeout_seconds)&&validCount(p.max_attempts,4)&&e.agent
      ?{number:p.number,agent:e.agent,roundNumber:e.roundNumber,startedAt:e.timestamp,timeout:p.effective_timeout_seconds,attempt:0,maxAttempts:p.max_attempts,backoff:false}:null;
  }
  const active=next.activeModel;
  if(active&&e.agent===active.agent&&e.payload.number===active.number){
    const p=e.payload;
    if(e.type==="model.attempt"&&validCount(p.attempt,active.maxAttempts)){
      next.activeModel={...active,attempt:p.attempt,backoff:false,attemptStartedAt:e.timestamp,attemptTimeout:validSeconds(p.attempt_timeout_seconds)?p.attempt_timeout_seconds:undefined};
      message+=` · request #${active.number} · attempt ${p.attempt}/${active.maxAttempts}`;
    }
    if(e.type==="model.result"&&p.attempt===active.attempt&&validCount(p.attempt,active.maxAttempts)){
      if(p.outcome==="response_received"){
        if(validSeconds(p.elapsed_seconds))next.lastModelResponseSeconds=p.elapsed_seconds;
        next.activeModel=null;
        message="Provider response received";
      }else if(p.outcome==="error"){
        const reason=knownFailure(p.failure_kind);
        const retry=p.retrying===true&&validSeconds(p.retry_delay_seconds);
        next.lastModelError=reason;
        next.activeModel=retry?{...active,backoff:true}:null;
        message=reason+(retry?` Retry in ${p.retry_delay_seconds}s.`:typeof p.retry_decision==="string"&&Object.prototype.hasOwnProperty.call(retryLabels,p.retry_decision)?` ${retryLabels[p.retry_decision]}`:" No further retry.");
        if(typeof p.http_status==="number"&&Number.isInteger(p.http_status)&&p.http_status>=400&&p.http_status<=599)message+=` HTTP ${p.http_status}.`;
      }
      if(validSeconds(p.elapsed_seconds))message+=` Attempt duration: ${p.elapsed_seconds}s.`;
    }
  }
  if(e.type==="round.started"){next.painter="Awaiting Painter";next.critic="Awaiting Critic";}
  if(e.type==="painter.started")next.painter="Painting";
  if(e.type==="painter.completed")next.painter="Turn completed";
  if(e.type==="critic.started")next.critic="Reviewing";
  if(e.type==="critic.completed")next.critic="Turn completed";
  if(e.type==="run.completed"||e.type==="run.failed"||e.type==="run.interrupted"){next.activeModel=null;next.terminal=e.type==="run.completed"?"completed":e.type==="run.failed"?"failed":"interrupted";next.painter="Run ended";next.critic="Run ended";}
  if(e.type==="run.failed"||e.type==="run.interrupted"){
    const reason=e.payload.reason;
    next.terminalDiagnostic=typeof reason==="string"&&Object.prototype.hasOwnProperty.call(terminalLabels,reason)
      ?terminalLabels[reason]:"Inspect recorded activity, tool results and local evidence.";
    if(typeof reason==="string"&&/^[a-zA-Z][a-zA-Z0-9_]{0,79}$/.test(reason))message+=` · ${reason}`;
  }
  if(e.type==="run.failed"&&e.payload.reason==="artifact_integrity"){
    const affected=Array.isArray(e.payload.affected_rounds)?e.payload.affected_rounds.filter(isRoundNumber):[];
    next.affectedRounds=[...new Set([...previous.affectedRounds,...affected])];message="Artifact integrity failure superseded previous status";next.terminalDiagnostic="Artifact integrity failure; inspect the affected rounds."
  }
  next.records=[...previous.records,{id:e.id,type:e.type,roundNumber:e.roundNumber,timestamp:e.timestamp,agent:e.agent??"system",message}];return next;
}

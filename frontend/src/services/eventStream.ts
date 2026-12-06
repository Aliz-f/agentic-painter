import { isRunId } from "./apiMappers.ts";
import { isRoundNumber } from "./roundMappers.ts";
const MAX_CURSOR=9223372036854775807n;
const MAX_FRAME=1024*1024;
export type StreamStatus="checking"|"connected"|"reconnecting"|"disconnected"|"drained";
export interface StreamState {status:StreamStatus;message:string}
export interface RunEvent {id:string;runId:string;roundNumber:number|null;type:string;timestamp:string;agent:"painter"|"critic"|null;payload:Record<string,unknown>}
export function cursorValue(value:string):bigint {
  if(!/^(0|[1-9][0-9]{0,18})$/.test(value))throw Error("Invalid cursor.");
  const n=BigInt(value);if(n>MAX_CURSOR)throw Error("Invalid cursor.");return n;
}
export interface SseFrame {id:string;event:string;data:string}
export class SseParser {
  private line="";private skipLf=false;private id:string|null=null;private event:string|null=null;private data:string[]=[];private size=0;
  push(chunk:string,onFrame?:(frame:SseFrame)=>void):SseFrame[]{
    const frames:SseFrame[]=[];
    for(const ch of chunk){
      if(this.skipLf){this.skipLf=false;if(ch==="\n")continue;}
      if(ch==="\r"||ch==="\n"){this.acceptLine(this.line,frames,onFrame);this.line="";this.skipLf=ch==="\r";}
      else {this.line+=ch;if(this.line.length+this.size>MAX_FRAME)throw Error("Frame too large.");}
    }
    return frames;
  }
  private acceptLine(line:string,frames:SseFrame[],onFrame?:(frame:SseFrame)=>void){
    if(line===""){
      if(this.data.length){if(this.id===null||this.event===null)throw Error("Missing identity.");const frame={id:this.id,event:this.event,data:this.data.join("\n")};if(onFrame)onFrame(frame);else frames.push(frame);}
      this.id=null;this.event=null;this.data=[];this.size=0;return;
    }
    if(line.startsWith(":"))return;
    this.size+=line.length+1;if(this.size>MAX_FRAME)throw Error("Frame too large.");
    const colon=line.indexOf(":");const field=colon<0?line:line.slice(0,colon);let value=colon<0?"":line.slice(colon+1);
    if(value.startsWith(" "))value=value.slice(1);
    if(field==="id"){if(this.id!==null||value.includes("\0"))throw Error("Invalid identity.");this.id=value;}
    else if(field==="event"){if(this.event!==null)throw Error("Duplicate type.");this.event=value;}
    else if(field==="data")this.data.push(value);
  }
}
// JSON.parse validates the JSON; lexical top-level id extraction avoids rounded
// integers, nested ids and escaped strings. The SSE id is authoritative.
function exactEnvelopeId(json:string):string{
  const tokens=/"(?:[^"\\]|\\[\s\S])*"|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|[{}\[\]:,]|true|false|null/g;
  let depth=0,expectKey=false,expectId=false,found:string|null=null;
  for(const match of json.matchAll(tokens)){
    const t=match[0];
    if(expectId){if(t===":")continue;if(found!==null||!/^\d+$/.test(t))throw Error("Invalid envelope id.");found=t;expectId=false;}
    if(depth===1&&expectKey&&t.startsWith('"')){expectId=JSON.parse(t)==="id";expectKey=false;}
    if(t==="{"||t==="["){depth++;if(depth===1)expectKey=true;}
    else if(t==="}"||t==="]")depth--;
    else if(t===","&&depth===1)expectKey=true;
  }
  if(found===null)throw Error("Missing envelope id.");return found;
}
export function decodeEvent(frame:SseFrame,runId:string):RunEvent{
  if(cursorValue(frame.id)===0n)throw Error("Invalid event id.");
  const e:unknown=JSON.parse(frame.data);
  if(typeof e!=="object"||e===null||Array.isArray(e))throw Error("Invalid envelope.");
  const r=e as Record<string,unknown>;
  if(exactEnvelopeId(frame.data)!==frame.id||r.run_id!==runId||r.type!==frame.event||typeof r.type!=="string"||! /^[A-Za-z0-9_.-]{1,100}$/.test(r.type)||
     (r.round_number!==null&&!isRoundNumber(r.round_number))||typeof r.timestamp!=="string"||!Number.isFinite(Date.parse(r.timestamp))||
     (r.agent!==null&&r.agent!=="painter"&&r.agent!=="critic")||typeof r.payload!=="object"||r.payload===null||Array.isArray(r.payload))throw Error("Invalid envelope.");
  return {id:frame.id,runId,roundNumber:r.round_number,type:r.type,timestamp:r.timestamp,agent:r.agent,payload:r.payload as Record<string,unknown>};
}
export function classifyCursor(cursor:string,incoming:string):"duplicate"|"next"|"gap"{
  const a=cursorValue(cursor),b=cursorValue(incoming);return b<=a?"duplicate":b===a+1n?"next":"gap";
}
export const invalidatesSnapshot=(type:string)=>["run.started","round.started","canvas.updated","critic.feedback","round.completed","run.completed","run.failed","run.interrupted"].includes(type);
const delays=[250,500,1000,2000,4000];
function wait(ms:number,signal:AbortSignal):Promise<void>{
  return new Promise(resolve=>{if(signal.aborted){resolve();return;}const done=()=>{clearTimeout(timer);signal.removeEventListener("abort",done);resolve();};const timer=setTimeout(done,ms);signal.addEventListener("abort",done,{once:true});});
}
type Options={runId:string;cursor:string;signal:AbortSignal;onEvent:(event:RunEvent)=>void;onState:(state:StreamState)=>void;onReset:()=>void;onReconcile:()=>void;fetcher?:typeof fetch;sleep?:typeof wait;idleMs?:number;retryDelays?:readonly number[]};
export async function consumeRunEvents(o:Options):Promise<void>{
  if(!isRunId(o.runId))throw Error("Invalid run id.");cursorValue(o.cursor);
  const fetcher=o.fetcher??fetch,sleep=o.sleep??wait,schedule=o.retryDelays??delays;
  let cursor=o.cursor,failures=0,resetUsed=false;
  const state=(status:StreamStatus,message:string)=>{if(!o.signal.aborted)o.onState({status,message});};
  state("checking","Opening saved event journal.");
  while(!o.signal.aborted){
    const c=new AbortController(),abort=()=>c.abort();o.signal.addEventListener("abort",abort,{once:true});
    let idle:ReturnType<typeof setTimeout>|undefined;
    const arm=()=>{clearTimeout(idle);idle=setTimeout(abort,o.idleMs??30000);};
    let reader:ReadableStreamDefaultReader<Uint8Array>|undefined;
    const cancelReader=()=>{void reader?.cancel().catch(()=>{});};
    c.signal.addEventListener("abort",cancelReader,{once:true});
    let reason="Event stream ended; checking for remaining events.";
    try{
      if(o.signal.aborted)return;arm();
      const response=await fetcher(`/api/v1/runs/${o.runId}/events`,{method:"GET",headers:{Accept:"text/event-stream","Last-Event-ID":cursor},signal:c.signal,cache:"no-store",credentials:"same-origin",redirect:"error"});
      if(o.signal.aborted){void response.body?.cancel().catch(()=>{});return;}
      if(c.signal.aborted){void response.body?.cancel().catch(()=>{});throw Error("Idle timeout.");}
      if(response.status===204){void response.body?.cancel().catch(()=>{});o.onReconcile();state("drained","Terminal event history drained.");return;}
      if(response.status===422){
        void response.body?.cancel().catch(()=>{});
        if(!resetUsed&&cursor!=="0"){resetUsed=true;cursor="0";failures=0;o.onReset();o.onReconcile();state("reconnecting","Cursor rejected; replaying from zero.");continue;}
        state("disconnected","Event cursor rejected. Reconnect manually.");return;
      }
      if(response.status!==200||response.headers.get("content-type")?.split(";")[0].trim().toLowerCase()!=="text/event-stream"||!response.body){
        void response.body?.cancel().catch(()=>{});
        if(response.status>=400&&response.status<500&&![408,429].includes(response.status)){state("disconnected","Event stream unavailable. Reconnect manually.");return;}
        throw Error("Unexpected stream response.");
      }
      reader=response.body.getReader();
      const parser=new SseParser(),decoder=new TextDecoder("utf-8",{fatal:true});
      state("connected","Receiving committed events.");o.onReconcile();arm();
      while(!o.signal.aborted&&!c.signal.aborted){
        const {done,value}=await reader.read();if(o.signal.aborted||c.signal.aborted||done)break;arm();
        parser.push(decoder.decode(value,{stream:true}),frame=>{
          if(o.signal.aborted||c.signal.aborted)return;
          const e=decodeEvent(frame,o.runId),relation=classifyCursor(cursor,e.id);
          if(relation==="duplicate")return;if(relation==="gap")throw Error("Event gap.");
          o.onEvent(e);cursor=e.id;failures=0;if(!o.signal.aborted&&invalidatesSnapshot(e.type))o.onReconcile();
        });
      }
      if(c.signal.aborted&&!o.signal.aborted)reason="Event stream timed out.";
    }catch{reason="Event connection interrupted or invalid; replaying from last accepted event.";}
    finally{clearTimeout(idle);o.signal.removeEventListener("abort",abort);c.signal.removeEventListener("abort",cancelReader);if(reader){void reader.cancel().catch(()=>{});reader.releaseLock();}c.abort();}
    if(o.signal.aborted)return;
    if(failures>=schedule.length){state("disconnected","Reconnect attempts exhausted. Reconnect manually; the run may still be executing.");return;}
    state("reconnecting",reason);await sleep(schedule[failures++],o.signal);
  }
}

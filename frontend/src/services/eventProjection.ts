import type {RunEvent} from "./eventStream.ts";
import {isRoundNumber} from "./roundMappers.ts";
export interface ActivityRecord {id:string;type:string;roundNumber:number|null;timestamp:string;agent:"painter"|"critic"|"system";message:string}
export interface EventProjection {records:ActivityRecord[];cursor:string;painter:string;critic:string;affectedRounds:number[];terminal:"completed"|"failed"|"interrupted"|null}
export const emptyProjection=():EventProjection=>({records:[],cursor:"0",painter:"No recorded stage",critic:"No recorded stage",affectedRounds:[],terminal:null});
const labels:Record<string,string>={"run.started":"Run started","round.started":"Round started","painter.started":"Painter started","tool.called":"Tool called","tool.completed":"Tool completed","canvas.updated":"Saved PNG committed","painter.completed":"Painter turn completed","critic.started":"Critic started","critic.feedback":"Critic feedback committed","critic.completed":"Critic turn completed","round.completed":"Round completed","run.completed":"Run completed","run.failed":"Run failed","run.interrupted":"Run interrupted","model.requested":"Model request prepared","agent.message":"Visible agent message recorded","painter.handoff":"Painter handoff recorded","model.usage":"Model usage report recorded"};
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
  if(e.type==="round.started"){next.painter="Awaiting Painter";next.critic="Awaiting Critic";}
  if(e.type==="painter.started")next.painter="Painting";
  if(e.type==="painter.completed")next.painter="Turn completed";
  if(e.type==="critic.started")next.critic="Reviewing";
  if(e.type==="critic.completed")next.critic="Turn completed";
  if(e.type==="run.completed"||e.type==="run.failed"||e.type==="run.interrupted"){next.terminal=e.type==="run.completed"?"completed":e.type==="run.failed"?"failed":"interrupted";next.painter="Run ended";next.critic="Run ended";}
  if(e.type==="run.failed"&&e.payload.reason==="artifact_integrity"){
    const affected=Array.isArray(e.payload.affected_rounds)?e.payload.affected_rounds.filter(isRoundNumber):[];
    next.affectedRounds=[...new Set([...previous.affectedRounds,...affected])];message="Artifact integrity failure superseded previous status";
  }
  next.records=[...previous.records,{id:e.id,type:e.type,roundNumber:e.roundNumber,timestamp:e.timestamp,agent:e.agent??"system",message}];return next;
}

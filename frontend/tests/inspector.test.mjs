import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createApiClient} from "../src/services/apiClient.ts";
import {createInspectorService,decodeConversation,decodeMetrics,formatObserved,maskMetricRounds,invalidatesInspector} from "../src/services/inspectorService.ts";
const id="a".repeat(32);
const journal=(await readFile(new URL("../../examples/robot-portrait/events.jsonl",import.meta.url),"utf8")).trim().split("\n").map(JSON.parse);
const conversation=journal.filter(e=>["message","tool_call","tool_result","review","painter_handoff","run_end"].includes(e.kind));
const metric={run_id:id,status:"completed",elapsed_seconds:89.582,rounds_reviewed:2,rounds_completed_events:2,model_requests_prepared:9,painter_model_requests:7,critic_model_requests:2,tool_calls:7,tool_results:7,tool_errors:0,reported_successful_primitives:20,input_tokens:null,output_tokens:null,total_tokens:null,usage_reports:journal.filter(e=>e.kind==="usage").map(e=>({event_id:e.sequence,round_number:e.round_number,agent:e.author,usage:e.usage})),rounds:[{round_number:1,status:"reviewed",duration_ms:68000,critic_score:6,painter_metrics:{successful_primitives:18}},{round_number:2,status:"reviewed",duration_ms:21000,critic_score:10,painter_metrics:{successful_primitives:2}}],artifact_integrity:null};
const json=(v,status=200)=>new Response(JSON.stringify(v),{status,headers:{"content-type":"application/json"}});
function harness(fn){const calls=[];return {calls,service:createInspectorService(createApiClient(async(path,init)=>{calls.push({path,init});return fn(path,init);} ))};}
test("canonical historical conversation retains subject, sequence gaps, call and result identity",async()=>{
 const {service,calls}=harness(()=>json(conversation));
 const rows=await service.getConversation(id);
 assert.equal(rows[0].author,"user");assert.equal(rows[0].text,conversation[0].subject);assert.equal(rows[0].roundNumber,null);
 assert.deepEqual(rows.map(e=>e.sequence),conversation.map(e=>String(e.sequence)));
 const call=rows.find(e=>e.kind==="tool_call"),result=rows.find(e=>e.kind==="tool_result");
 assert.equal(call.callId,result.callId);assert.deepEqual(call.details,conversation.find(e=>e.kind==="tool_call").arguments);
 assert.deepEqual(result.details,conversation.find(e=>e.kind==="tool_result").result);
 assert.equal(rows.at(-1).kind,"run_end");assert.equal(calls[0].path,`/api/v1/runs/${id}/conversation`);assert.equal(calls[0].init.method,"GET");
});
test("visible text remains literal, handoff source remains explicit and absent tool id stays null",()=>{
 const base={sequence:1,timestamp:"2026-12-06T16:00:00Z",round_number:1,author:"painter"};
 const rows=decodeConversation([{...base,kind:"message",text:"<script>alert(1)</script>",source:"model"},{...base,sequence:3,kind:"painter_handoff",text:"Runtime handoff",reason:"limit"},{...base,sequence:4,kind:"tool_call",name:"draw_line",id:null,arguments:{}}]);
 assert.equal(rows[0].text,"<script>alert(1)</script>");assert.equal(rows[1].source,"limit");assert.equal(rows[2].callId,null);
});
test("conversation rejects duplicate, reversed, unsafe sequence and hidden/noncanonical kinds",()=>{
 for(const bad of [[conversation[0],conversation[0]],[conversation[1],conversation[0]],[{...conversation[0],sequence:9007199254740992}],[{...conversation[0],kind:"thought"}],[{...conversation[1],arguments:null}],[{...conversation[0],timestamp:"bad"}]])assert.throws(()=>decodeConversation(bad),e=>e.kind==="protocol");
 assert.deepEqual(decodeConversation([]),[]);
});
test("metrics preserves observed values, nullable aggregates and individual raw usage reports",async()=>{
 const {service,calls}=harness(()=>json(metric));const m=await service.getMetrics(id);
 assert.equal(m.elapsedSeconds,89.582);assert.equal(m.preparedRequests,9);assert.equal(m.toolErrors,0);assert.equal(m.successfulPrimitives,20);
 assert.equal(m.totalTokens,null);assert.equal(m.inputTokens,null);assert.equal(m.outputTokens,null);
 assert.deepEqual(m.usageReports.map(r=>r.usage),metric.usage_reports.map(r=>r.usage));
 assert.equal(m.rounds[0].successfulPrimitives,18);assert.equal(calls[0].path,`/api/v1/runs/${id}/metrics`);
});
test("null and zero are different, incomplete and pending rounds do not invent score",()=>{
 const m=decodeMetrics({...metric,status:"running",elapsed_seconds:null,reported_successful_primitives:null,rounds:[{round_number:1,status:"incomplete",duration_ms:null,critic_score:null,painter_metrics:null}]},id);
 assert.equal(m.elapsedSeconds,null);assert.equal(m.successfulPrimitives,null);assert.equal(m.rounds[0].score,null);assert.equal(m.rounds[0].successfulPrimitives,null);
 assert.equal(formatObserved(null," s"),"Unavailable");assert.equal(formatObserved(0," s"),"0 s");
});
test("metrics rejects wrong run, invalid counts, fabricated aggregates, unordered rounds/reports",()=>{
 for(const bad of [{...metric,run_id:"b".repeat(32)},{...metric,tool_errors:-1},{...metric,total_tokens:123},{...metric,rounds:[...metric.rounds].reverse()},{...metric,usage_reports:[...metric.usage_reports].reverse()},{...metric,rounds:[{...metric.rounds[0],critic_score:11}]}])assert.throws(()=>decodeMetrics(bad,id),e=>e.kind==="protocol");
});
test("integrity masks affected scores without changing historical observed counters",()=>{
 const m=decodeMetrics({...metric,status:"failed",artifact_integrity:{status:"failed",affected_rounds:[1],valid_reviewed_rounds:1}},id);
 assert.equal(m.integrityFailed,true);assert.equal(m.reviewedRounds,2);
 const rows=maskMetricRounds(m,[2]);assert.equal(rows[0].score,null);assert.equal(rows[1].score,null);assert.equal(rows[0].status,"error");assert.equal(m.rounds[0].score,6);
});
test("inspector invalidation includes all observed counter and conversation event types",()=>{
 for(const t of ["tool.called","tool.completed","agent.message","painter.handoff","model.requested","model.usage","painter.completed","critic.feedback","run.completed","run.failed","run.interrupted"])assert.equal(invalidatesInspector(t),true);
 assert.equal(invalidatesInspector("future.event"),false);
});
test("invalid identity, missing run, and aborted read never fall back or retry",async()=>{
 const {service,calls}=harness(()=>json({},404));
 await assert.rejects(service.getConversation("bad"),e=>e.kind==="input");assert.equal(calls.length,0);
 await assert.rejects(service.getMetrics(id),e=>e.kind==="not-found");assert.equal(calls.length,1);
 const controller=new AbortController();const h=harness((path,init)=>new Promise((resolve,reject)=>init.signal.addEventListener("abort",()=>reject(Error("abort")),{once:true})));
 const pending=h.service.getConversation(id,controller.signal);controller.abort();await assert.rejects(pending,e=>e.kind==="aborted");assert.equal(h.calls.length,1);
});

test("independent inspector reads survive the other endpoint failure; reset discards pre-reset data",async()=>{
 const {createReconciler}=await import("../src/services/reconcile.ts");
 const pending=[],published=[],errors=[],conversationReads=[];
 const metricsRead=createReconciler(signal=>new Promise(resolve=>pending.push({resolve,signal})),v=>published.push(v),e=>errors.push(e),()=>{});
 const conversationRead=createReconciler(async()=>{conversationReads.push(1);throw Error("offline fixture");},()=>assert.fail("unexpected data"),e=>errors.push(e),()=>{});
 const done=metricsRead.request();metricsRead.request();await Promise.resolve();
 await conversationRead.request();assert.equal(errors.length,1);assert.equal(conversationReads.length,1);
 metricsRead.reset();metricsRead.request();assert.equal(pending[0].signal.aborted,true);
 pending[0].resolve("obsolete");await Promise.resolve();assert.equal(pending.length,2);
 pending[1].resolve("fresh");await done;assert.deepEqual(published,["fresh"]);
 metricsRead.stop();conversationRead.stop();
});

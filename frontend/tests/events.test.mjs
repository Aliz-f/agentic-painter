import test from "node:test";
import assert from "node:assert/strict";
import {SseParser,decodeEvent,cursorValue,classifyCursor,consumeRunEvents} from "../src/services/eventStream.ts";
import {applyEvent,emptyProjection} from "../src/services/eventProjection.ts";
import {createReconciler} from "../src/services/reconcile.ts";
const id="a".repeat(32),enc=new TextEncoder();
const data=(n,type="run.started",payload={},run=id)=>`{"id":${n},"run_id":"${run}","round_number":null,"type":"${type}","timestamp":"2026-12-06T16:00:00Z","agent":null,"payload":${JSON.stringify(payload)}}`;
const frame=(n,type="run.started",payload={},run=id)=>`id: ${n}\nevent: ${type}\ndata: ${data(n,type,payload,run)}\n\n`;
const stream=(...chunks)=>new Response(new ReadableStream({start(c){for(const x of chunks)c.enqueue(typeof x==="string"?enc.encode(x):x);c.close();}}),{headers:{"content-type":"text/event-stream; charset=utf-8"}});
const drained=()=>new Response(null,{status:204});
async function harness(replies,opts={}){
 const calls=[],events=[],states=[],waits=[];let resets=0,reconciles=0;
 const ctrl=new AbortController();
 await consumeRunEvents({runId:id,cursor:"0",signal:ctrl.signal,onEvent:e=>events.push(e),onState:s=>states.push(s.status),onReset:()=>{resets++;events.length=0;},onReconcile:()=>reconciles++,fetcher:async(path,init)=>{calls.push({path,init});const reply=replies.shift();if(!reply)throw Error("No response");return typeof reply==="function"?reply():reply;},sleep:async n=>{waits.push(n);},...opts});
 return {calls,events,states,waits,resets,reconciles};
}
test("exact cursor and envelope id above safe integer, nested ids and escaped keys",()=>{
 const n="9007199254740993";
 const e=decodeEvent({id:n,event:"run.started",data:data(n,"run.started",{id:12,text:'"id": 9'})},id);
 assert.equal(e.id,n);assert.equal(classifyCursor("9007199254740992",n),"next");
 assert.equal(classifyCursor(n,"9007199254740992"),"duplicate");assert.equal(classifyCursor("0",n),"gap");
 assert.equal(cursorValue("9223372036854775807"),9223372036854775807n);
 for(const bad of ["9223372036854775808","01","-1","1.0","1e3",""])assert.throws(()=>cursorValue(bad));
 assert.throws(()=>decodeEvent({id:n,event:"run.started",data:data("9007199254740992")},id));
 assert.throws(()=>decodeEvent({id:"1",event:"run.started",data:data("1").replace('{"id":1','{"id":1,"id":1')},id));
});
test("parser handles fragmented CRLF, multiple data lines, comments and incomplete EOF",()=>{
 const parser=new SseParser();
 assert.deepEqual(parser.push(": heartbeat\r"),[]);
 assert.deepEqual(parser.push("\n\r\nid: 1\r\nevent: future.event\r\ndata: {\r\n"),[]);
 assert.deepEqual(parser.push("data: }\r\n\r"),[{id:"1",event:"future.event",data:"{\n}"}]);
 assert.deepEqual(parser.push("\nid: 2\nevent: run.started\ndata: unfinished"),[]);
});
test("terminal event does not stop replay; later integrity failure retained; 204 stops reconnect",async()=>{
 const r=await harness([stream(frame(1,"run.started")+frame(2,"run.completed")+frame(3,"run.failed",{reason:"artifact_integrity",affected_rounds:[1]})),drained()]);
 assert.deepEqual(r.events.map(e=>e.id),["1","2","3"]);assert.equal(r.calls.length,2);
 assert.equal(r.calls[1].init.headers["Last-Event-ID"],"3");assert.equal(r.states.at(-1),"drained");
 const p=r.events.reduce(applyEvent,emptyProjection());assert.equal(p.terminal,"failed");assert.deepEqual(p.affectedRounds,[1]);assert.equal(p.records.length,3);
});
test("fragmented UTF-8 bytes, duplicate replay, unknown type and heartbeat",async()=>{
 const bytes=enc.encode(frame(1,"future.event",{text:"é😀"})+frame(2,"canvas.updated"));
 const pieces=Array.from(bytes,b=>Uint8Array.of(b));
 const r=await harness([stream(": heartbeat\n\n",...pieces),stream(frame(2,"canvas.updated")+frame(3,"critic.feedback")),drained()]);
 assert.deepEqual(r.events.map(e=>e.id),["1","2","3"]);assert.equal(r.events[0].payload.text,"é😀");assert.equal(r.calls[1].init.headers["Last-Event-ID"],"2");
 assert.equal(r.events.reduce(applyEvent,emptyProjection()).records[0].message,"Unrecognized recorded event");
});
test("gap and partial frame reconnect from last accepted cursor",async()=>{
 const r=await harness([stream(frame(1)+frame(3)),stream(frame(2),frame(3).slice(0,-1)),stream(frame(3)),drained()]);
 assert.deepEqual(r.events.map(e=>e.id),["1","2","3"]);assert.deepEqual(r.calls.map(c=>c.init.headers["Last-Event-ID"]),["0","1","2","3"]);
});
test("422 resets once and replays from zero",async()=>{
 const r=await harness([new Response(null,{status:422}),stream(frame(1)),drained()],{cursor:"9"});
 assert.equal(r.resets,1);assert.deepEqual(r.calls.map(c=>c.init.headers["Last-Event-ID"]),["9","0","1"]);
 const bad=await harness([new Response(null,{status:422}),new Response(null,{status:422})],{cursor:"9"});assert.equal(bad.resets,1);assert.equal(bad.states.at(-1),"disconnected");
});
test("bounded reconnect on transport or wrong media, no fabricated terminal event",async()=>{
 const r=await harness([()=>{throw Error("offline");},new Response("html"),stream(": heartbeat\n\n")],{retryDelays:[10,20]});
 assert.deepEqual(r.waits,[10,20]);assert.equal(r.calls.length,3);assert.equal(r.events.length,0);assert.equal(r.states.at(-1),"disconnected");
});
test("foreign run or mismatched envelope cannot advance cursor",async()=>{
 const r=await harness([stream(frame(1,"run.started",{},"b".repeat(32))),stream(frame(1)),drained()]);
 assert.deepEqual(r.events.map(e=>e.id),["1"]);assert.deepEqual(r.calls.map(c=>c.init.headers["Last-Event-ID"]),["0","0","1"]);
});
test("abort stops stale callbacks and reader; no reconnect",async()=>{
 const controller=new AbortController();let cancel=0,calls=0;const received=[];
 await consumeRunEvents({runId:id,cursor:"0",signal:controller.signal,fetcher:async()=>{calls++;return new Response(new ReadableStream({start(c){c.enqueue(enc.encode(frame(1)+frame(2)));},cancel(){cancel++;}}),{headers:{"content-type":"text/event-stream"}});},onEvent:e=>{received.push(e.id);controller.abort();},onState:()=>{},onReset:()=>{},onReconcile:()=>{},sleep:async()=>{throw Error("unexpected retry");}});
 assert.deepEqual(received,["1"]);assert.equal(calls,1);assert.equal(cancel,1);
});
test("idle reader is canceled and bounded even with no events",async()=>{
 let cancel=0;const response=new Response(new ReadableStream({cancel(){cancel++;}}),{headers:{"content-type":"text/event-stream"}});
 const r=await harness([response],{idleMs:5,retryDelays:[]});assert.equal(cancel,1);assert.equal(r.states.at(-1),"disconnected");
});
test("reconciliation coalesces burst, serializes trailing read, ignores stale result on stop",async()=>{
 let calls=0;const pending=[],published=[],busy=[];
 const r=createReconciler(signal=>{calls++;return new Promise(resolve=>pending.push({resolve,signal}));},v=>published.push(v),()=>assert.fail("unexpected error"),v=>busy.push(v));
 const done=r.request();r.request();await Promise.resolve();assert.equal(calls,1);r.request();r.request();pending[0].resolve("first");await Promise.resolve();assert.equal(calls,2);pending[1].resolve("second");await done;
 assert.deepEqual(published,["first","second"]);assert.deepEqual(busy,[true,false]);
 const next=r.request();await Promise.resolve();r.stop();assert.equal(pending[2].signal.aborted,true);pending[2].resolve("stale");await next;assert.deepEqual(published,["first","second"]);
});

test("reset invalidates in-flight pre-reset snapshot and publishes only the new batch",async()=>{
 const pending=[],published=[],errors=[];
 const r=createReconciler(signal=>new Promise((resolve,reject)=>pending.push({resolve,reject,signal})),v=>published.push(v),e=>errors.push(e),()=>{});
 const done=r.request();await Promise.resolve();
 r.reset();r.request();assert.equal(pending[0].signal.aborted,true);
 pending[0].resolve("obsolete");await Promise.resolve();
 assert.equal(pending.length,2);pending[1].resolve("fresh");await done;
 assert.deepEqual(published,["fresh"]);assert.deepEqual(errors,[]);r.stop();
});
test("204 is authoritative even without any event; no extra retries",async()=>{
 const r=await harness([drained()],{cursor:"9223372036854775807"});
 assert.equal(r.calls.length,1);assert.equal(r.calls[0].init.headers["Last-Event-ID"],"9223372036854775807");
 assert.equal(r.states.at(-1),"drained");assert.equal(r.reconciles,1);assert.deepEqual(r.waits,[]);
});
test("nonretryable unknown run does not enter reconnect loop",async()=>{
 const r=await harness([new Response(null,{status:404})]);assert.equal(r.calls.length,1);assert.equal(r.states.at(-1),"disconnected");assert.deepEqual(r.waits,[]);
});

test("activity uses recorded tool name and status without exposing raw arguments or error text",()=>{
 const events=[{id:"1",runId:id,roundNumber:1,type:"tool.called",timestamp:"2026-12-06T16:00:00Z",agent:"painter",payload:{name:"draw_line",arguments:{secret:"private argument"}}},{id:"2",runId:id,roundNumber:1,type:"tool.completed",timestamp:"2026-12-06T16:00:00Z",agent:"painter",payload:{name:"draw_line",result:{status:"ok"}}},{id:"3",runId:id,roundNumber:1,type:"tool.completed",timestamp:"2026-12-06T16:00:00Z",agent:"critic",payload:{name:"submit_review",result:{error:"private error"}}}];
 const p=events.reduce(applyEvent,emptyProjection());
 assert.deepEqual(p.records.map(r=>r.message),["Tool called · draw_line","Tool completed · draw_line · ok","Tool completed · submit_review · error reported"]);
 assert.ok(!JSON.stringify(p).includes("private"));
});

test("accepted prefix survives malformed later SSE frame in the same network chunk",async()=>{
 const r=await harness([stream(frame(1)+"id: 2\nid: 2\nevent: run.started\ndata: {}\n\n"),stream(frame(2)),drained()]);
 assert.deepEqual(r.events.map(e=>e.id),["1","2"]);
 assert.deepEqual(r.calls.map(c=>c.init.headers["Last-Event-ID"]),["0","1","2"]);
});

test("model attempt timing follows request identity, retries, response and terminal replay",()=>{
 const make=(type,payload,agent="painter")=>({id:"1",runId:id,roundNumber:1,type,timestamp:"2026-12-06T16:00:00Z",agent,payload});
 let p=applyEvent(emptyProjection(),make("model.requested",{number:1,effective_timeout_seconds:300,max_attempts:3}));
 p=applyEvent(p,make("model.attempt",{number:1,attempt:1}));
 assert.equal(p.activeModel.attempt,1);
 p=applyEvent(p,make("model.result",{number:1,attempt:1,outcome:"error",failure_kind:"provider_rate_limit",http_status:429,retrying:true,retry_delay_seconds:2,elapsed_seconds:1}));
 assert.equal(p.activeModel.backoff,true);
 p=applyEvent(p,make("model.attempt",{number:1,attempt:2}));
 assert.equal(p.activeModel.backoff,false);
 p=applyEvent(p,make("model.result",{number:2,attempt:2,outcome:"response_received",elapsed_seconds:9}));
 assert.equal(p.activeModel.attempt,2);
 p=applyEvent(p,make("model.result",{number:1,attempt:2,outcome:"response_received",elapsed_seconds:4}));
 assert.equal(p.activeModel,null);
 assert.equal(p.lastModelResponseSeconds,4);
 p=applyEvent(p,make("model.requested",{number:2,effective_timeout_seconds:200,max_attempts:3}));
 p=applyEvent(p,make("run.interrupted",{reason:"painter_request_timeout"},null));
 assert.equal(p.activeModel,null);
 assert.equal(p.terminal,"interrupted");
 assert.match(p.terminalDiagnostic,/MODEL_REQUEST_SECONDS/);
});
test("historical requests without timing remain readable and invalid numeric payload is ignored",()=>{
 const e={id:"1",runId:id,roundNumber:1,type:"model.requested",timestamp:"2026-12-06T16:00:00Z",agent:"painter",payload:{number:1}};
 assert.equal(applyEvent(emptyProjection(),e).activeModel,null);
 assert.equal(applyEvent(emptyProjection(),{...e,payload:{number:1,effective_timeout_seconds:-5,max_attempts:3}}).activeModel,null);
});

test("four-attempt policy renders all retries and terminal result",()=>{
  const make=(type,payload)=>({id:"1",runId:id,roundNumber:1,type,timestamp:"2026-12-06T16:00:00Z",agent:"painter",payload});
  let p=applyEvent(emptyProjection(),make("model.requested",{number:1,effective_timeout_seconds:1250,max_attempts:4}));
  for(let n=1;n<=4;n++){
    p=applyEvent(p,make("model.attempt",{number:1,attempt:n,attempt_timeout_seconds:300}));
    assert.equal(p.activeModel.attempt,n);
    assert.equal(p.activeModel.maxAttempts,4);
    assert.equal(p.activeModel.attemptTimeout,300);
    p=applyEvent(p,make("model.result",{number:1,attempt:n,outcome:"error",failure_kind:"provider_timeout",retrying:n<4,retry_decision:n<4?"retry_scheduled":"retry_limit",retry_delay_seconds:n<4?2**n:null,elapsed_seconds:300}));
    if(n<4)assert.equal(p.activeModel.backoff,true);
  }
  assert.equal(p.activeModel,null);
  assert.match(p.records.at(-1).message,/Retry limit exhausted/);
});

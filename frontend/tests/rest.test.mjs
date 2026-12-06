import test from "node:test";
import assert from "node:assert/strict";
import { createApiClient, ApiError } from "../src/services/apiClient.ts";
import { createRunService, validSubject } from "../src/services/runService.ts";
import { mergeHistory, isActive, mapDetail, decodeDetail } from "../src/services/apiMappers.ts";

const id = "a".repeat(32), other = "b".repeat(32);
const row = { id, subject: "A tree", style: "", status: "running",
  created_at: "2026-12-06T16:00:00+00:00", started_at: null, finished_at: null, stop_reason: null, error: null };
const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
function harness(responder) {
  const calls = [];
  const client = createApiClient(async (path, init) => { calls.push({ path, init }); return responder(path, init); });
  return { calls, service: createRunService(client) };
}
test("health distinguishes server reachability from configuration, no provider request", async () => {
  const {service,calls} = harness(() => json({status:"ok",model_configured:false}));
  assert.deepEqual(await service.getHealth(), {server:"connected",modelConfigured:false});
  assert.equal(calls[0].path,"/api/health");
  assert.equal(calls[0].init.method,"GET");
  assert.equal(calls[0].init.cache,"no-store");
});
test("start sends exact subject only and requires queued 202 allocation", async () => {
  const {service,calls} = harness(() => json({run_id:id,status:"queued",max_rounds:30},202));
  assert.deepEqual(await service.startRun({subject:"A tree",style:"ignored"}), {run_id:id,status:"queued",max_rounds:30});
  assert.equal(calls.length,1);
  assert.equal(calls[0].path,"/api/v1/runs");
  assert.equal(calls[0].init.method,"POST");
  assert.equal(calls[0].init.redirect,"error");
  assert.equal(calls[0].init.headers["Content-Type"],"application/json");
  assert.deepEqual(JSON.parse(calls[0].init.body),{subject:"A tree"});
});
test("validates unicode code points and rejects blank, excess and lone surrogates before POST", async () => {
  const {service,calls} = harness(() => { throw Error("not called"); });
  for (const subject of ["  ","x".repeat(2001),"\ud800"]) await assert.rejects(service.startRun({subject}), e=>e.kind==="input");
  assert.equal(validSubject("😀".repeat(2000)),true);
  assert.equal(validSubject("😀".repeat(2001)),false);
  assert.equal(calls.length,0);
});
test("history pagination and mapping never invent round counts", async () => {
  const {service,calls}=harness(()=>json({items:[row],limit:50,offset:0}));
  const page=await service.getRuns();
  assert.equal(calls[0].path,"/api/v1/runs?limit=50&offset=0");
  assert.equal(page.items[0].roundLabel,"");
  assert.equal(page.items[0].createdAt,row.created_at);
  assert.equal(isActive(page.items[0]),true);
  await assert.rejects(service.getRuns({limit:101,offset:0}), e=>e.kind==="input");
  assert.equal(calls.length,1);
});
test("deduplicate overlapping pages while advancing raw server offset", () => {
  const first={id,subject:"first",status:"running",roundLabel:"",createdAt:row.created_at,stopReason:null};
  const page=mergeHistory([first],{items:[{...first,status:"completed"},{...first,id:other}],limit:2,offset:2},false);
  assert.equal(page.items.length,2);
  assert.equal(page.items[0].status,"completed");
  assert.equal(page.nextOffset,4);
  assert.equal(page.hasMore,true);
  assert.equal(mergeHistory(page.items,{items:[],limit:50,offset:0},true).items.length,0);
});
test("detail maps persisted summary and distinguishes cap from approval", async () => {
  const {service,calls}=harness(()=>json({...row,status:"completed",stop_reason:"max_rounds",summary:{rounds_completed:30}}));
  const result=await service.getRun(id);
  assert.equal(calls[0].path,"/api/v1/runs/"+id);
  assert.equal(result.roundsReviewed,30);
  assert.equal(result.stopReason,"Round cap reached (not approval)");
  assert.equal(isActive(result),false);
  assert.equal(mapDetail(decodeDetail({...row,summary:{}})).roundsReviewed,null);
});
test("artifact integrity metadata and failed run are not approved", async () => {
  const {service}=harness(()=>json({...row,status:"failed",stop_reason:"artifact_integrity",error:"stored error",summary:{rounds_completed:2,artifact_integrity:{status:"failed"}}}));
  const run=await service.getRun(id);
  assert.equal(run.status,"failed"); assert.equal(run.integrityFailed,true);
  assert.equal(run.hasRecordedError,true);
});
test("unknown/malformed or mismatched run IDs never fall back to fixtures", async () => {
  const {service,calls}=harness(()=>json({...row,id:other,summary:{}}));
  await assert.rejects(service.getRun("bad"), e=>e.kind==="input");
  assert.equal(calls.length,0);
  await assert.rejects(service.getRun(id),e=>e.kind==="protocol");
  const notFound=harness(()=>json({detail:"unknown"},404));
  await assert.rejects(notFound.service.getRun(id),e=>e.kind==="not-found");
});
test("reject malformed list/detail/health payloads", async () => {
  for (const payload of [{items:[{...row,status:"surprise"}],limit:50,offset:0},{items:[row,row],limit:50,offset:0},{items:[],limit:4,offset:0}]) {
    const {service}=harness(()=>json(payload));
    await assert.rejects(service.getRuns(),e=>e.kind==="protocol");
  }
  await assert.rejects(harness(()=>json({status:"ok",model_configured:"yes"})).service.getHealth(),e=>e.kind==="protocol");
  await assert.rejects(harness(()=>json({...row,summary:null})).service.getRun(id),e=>e.kind==="protocol");
});
test("known start rejection codes are safe and never retry or reflect arbitrary body", async () => {
  for (const [status,kind] of [[409,"conflict"],[422,"input"],[415,"input"],[400,"rejected"],[403,"rejected"]]) {
    const {service,calls}=harness(()=>json({detail:"private input or provider error"},status));
    await assert.rejects(service.startRun({subject:"tree"}),e=>e.kind===kind&&!e.uncertainStart&&!e.message.includes("private"));
    assert.equal(calls.length,1);
  }
  const {service}=harness(()=>json({detail:"Model configuration is unavailable."},503));
  await assert.rejects(service.startRun({subject:"tree"}),e=>e.kind==="configuration"&&!e.uncertainStart);
});
test("lost acknowledgement, 500, proxy 503 and malformed 202 are ambiguous and never retry", async () => {
  for (const reply of [()=>{throw new TypeError("network");},()=>json({detail:"failure"},500),()=>new Response("proxy", {status:503}),()=>json({run_id:id,status:"completed",max_rounds:30},202),()=>json({run_id:id,status:"queued",max_rounds:30},200),()=>new Response("not JSON",{status:202})]) {
    const {service,calls}=harness(reply);
    await assert.rejects(service.startRun({subject:"tree"}),e=>e instanceof ApiError&&e.uncertainStart);
    assert.equal(calls.length,1);
  }
});
test("read cancellation and timeout are bounded, no repeat request", async () => {
  const controller=new AbortController();
  const {service,calls}=harness((path,init)=>new Promise((resolve,reject)=>init.signal.addEventListener("abort",()=>reject(new Error("abort")),{once:true})));
  const pending=service.getRun(id,controller.signal);
  controller.abort();
  await assert.rejects(pending,e=>e.kind==="aborted");
  assert.equal(calls.length,1);
  let count=0;
  const timed=createRunService(createApiClient(async (path,init)=>{count++;return new Promise((resolve,reject)=>init.signal.addEventListener("abort",()=>reject(Error("abort")),{once:true}));},5));
  await assert.rejects(timed.startRun({subject:"tree"}),e=>e.uncertainStart);
  assert.equal(count,1);
});

test("start eligibility requires configured backend, fresh history, no active/uncertain run", async () => {
  const {canStartRun}=await import("../src/services/startGuard.ts");
  const ready={server:"connected",modelConfigured:true};
  assert.equal(canStartRun(ready,true,false,false,false),true);
  for (const health of [{server:"disconnected",modelConfigured:true},{server:"checking",modelConfigured:false},{server:"connected",modelConfigured:false}]) assert.equal(canStartRun(health,true,false,false,false),false);
  for (const flags of [[false,false,false,false],[true,true,false,false],[true,false,true,false],[true,false,false,true]]) assert.equal(canStartRun(ready,...flags),false);
});
test("unconfirmed POST marker survives a reload until explicit clearance; inaccessible storage is safe", async () => {
  const {readStartMarker,writeStartMarker}=await import("../src/services/startGuard.ts");
  const data=new Map();
  const storage={getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};
  assert.equal(readStartMarker(storage),false);
  writeStartMarker(storage,true);
  assert.equal(readStartMarker(storage),true);
  assert.deepEqual([...data.values()],["1"]);
  writeStartMarker(storage,false);
  assert.equal(readStartMarker(storage),false);
  const blocked={getItem:()=>{throw Error("disabled")},setItem:()=>{throw Error("disabled")},removeItem:()=>{throw Error("disabled")}};
  assert.equal(readStartMarker(blocked),false);
  assert.doesNotThrow(()=>writeStartMarker(blocked,true));
});

test("invalid execution setting is actionable and definitely rejected before start",async()=>{
 const detail="Invalid MODEL_REQUEST_SECONDS; check the documented bounds.";
 const health=harness(()=>json({status:"ok",model_configured:false,configuration_error:detail}));
 assert.equal((await health.service.getHealth()).configurationError,detail);
 const start=harness(()=>json({detail},503));
 await assert.rejects(start.service.startRun({subject:"tree"}),e=>e.kind==="configuration"&&!e.uncertainStart&&e.message.includes("MODEL_REQUEST_SECONDS"));
});

test("missing configuration setting name is safe and actionable",async()=>{
  const detail="Set LEHMUS_API_KEY in the root .env or environment.";
  const health=harness(()=>json({status:"ok",model_configured:false,configuration_error:detail}));
  assert.equal((await health.service.getHealth()).configurationError,detail);
  const start=harness(()=>json({detail},503));
  await assert.rejects(start.service.startRun({subject:"tree"}),e=>e.kind==="configuration"&&!e.uncertainStart&&e.message.includes("LEHMUS_API_KEY"));
});

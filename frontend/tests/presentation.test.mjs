import test from "node:test";
import assert from "node:assert/strict";
import {shortTitle,pageOf} from "../src/services/presentation.ts";
import {createRunService} from "../src/services/runService.ts";
import {createApiClient} from "../src/services/apiClient.ts";
import {stopReasonLabel} from "../src/services/apiMappers.ts";
test("display titles are bounded without mutating original Unicode subject",()=>{
 const subject="A peaceful Japanese garden with cherry blossoms, a red arched wooden bridge, a turquoise koi pond";
 assert.ok(Array.from(shortTitle(subject,48)).length<=48);
 assert.ok(shortTitle(subject,48).endsWith("…"));assert.equal(shortTitle("Small subject"),"Small subject");
 assert.equal(shortTitle("😀".repeat(100),10),"😀".repeat(9)+"…");
});
test("stable journal pages preserve older positions and follow latest explicitly",()=>{
 const records=Array.from({length:34},(_,i)=>i+1);
 assert.deepEqual(pageOf(records,null,15).rows,[31,32,33,34]);
 assert.deepEqual(pageOf(records,1,15).rows,pageOf([...records,35,36],1,15).rows);
 assert.equal(pageOf(records,99,15).page,3);assert.equal(pageOf([],null).first,0);
 assert.equal(pageOf(records,2,15).first,16);
});
test("manual cancellation is one bodyless POST with validated identity, not a start",async()=>{
 const id="a".repeat(32),calls=[];
 const svc=createRunService(createApiClient(async(path,init)=>{calls.push({path,init});return new Response(JSON.stringify({run_id:id,cancellation_requested:true}),{status:202,headers:{"content-type":"application/json"}});}));
 assert.deepEqual(await svc.cancelRun(id),{runId:id,cancellationRequested:true});
 assert.equal(calls.length,1);assert.equal(calls[0].path,`/api/v1/runs/${id}/cancel`);
 assert.equal(calls[0].init.method,"POST");assert.equal(calls[0].init.body,undefined);
 await assert.rejects(svc.cancelRun("bad"));assert.equal(calls.length,1);
 assert.equal(stopReasonLabel("cancelled_by_user"),"Cancelled by user");
});

test("cancel conflict, mismatched acknowledgement and network failure do not retry or create a run",async()=>{
 const id="a".repeat(32);
 for(const reply of [()=>new Response(JSON.stringify({detail:"not owned"}),{status:409,headers:{"content-type":"application/json"}}),()=>new Response(JSON.stringify({run_id:"b".repeat(32),cancellation_requested:true}),{status:202,headers:{"content-type":"application/json"}}),()=>{throw new TypeError("offline");}]){
  let count=0;const svc=createRunService(createApiClient(async(path,init)=>{count++;assert.equal(path,`/api/v1/runs/${id}/cancel`);assert.equal(init.method,"POST");return reply();}));
  await assert.rejects(svc.cancelRun(id),e=>!e.uncertainStart);
  assert.equal(count,1);
 }
});

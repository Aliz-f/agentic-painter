import test from "node:test";
import assert from "node:assert/strict";
import {knownActiveFromHistory,statusChanged,imageIdentity,blocksImage,updateImageChecks,localUnverifiedRounds} from "../src/services/integrationState.ts";
import {ApiError} from "../src/services/apiClient.ts";
import {scorePoints} from "../src/services/comparison.ts";
import {validSubject} from "../src/services/subject.ts";
const id="a".repeat(32),other="b".repeat(32);
const run=(id,status,stopReason=null)=>({id,status,stopReason,subject:"Test",createdAt:"2026-12-06T16:00:00Z",roundLabel:""});
const round=(number,runId=id,hash="a".repeat(64))=>({runId,number,status:"reviewed",imageSha256:hash,reviewSha256:"b".repeat(64),imageUrl:`/api/v1/runs/${runId}/rounds/${number}/image`,feedback:{score:6,decision:"CONTINUE"},painterSummary:null,durationMs:null});
test("history guard clears only explicit terminal evidence; missing bounded row is not completion",()=>{
 assert.equal(knownActiveFromHistory(id,[]),id);
 assert.equal(knownActiveFromHistory(id,[run(id,"completed")]),null);
 assert.equal(knownActiveFromHistory(id,[run(id,"completed"),run(other,"queued")]),other);
 assert.equal(knownActiveFromHistory(null,[run(id,"running")]),id);
});
test("history refresh trigger tracks status and later integrity supersession, not repeated identical reads",()=>{
 const active=run(id,"running"),completed=run(id,"completed","Critic approved");
 assert.equal(statusChanged(null,active),true);assert.equal(statusChanged(active,{...active}),false);
 assert.equal(statusChanged(active,completed),true);assert.equal(statusChanged(completed,run(id,"failed","Artifact integrity failure")),true);
 assert.equal(statusChanged(active,run(other,"running")),true);
});
test("local verification failures block only exact artifact identity; successful re-verification clears it",()=>{
 const a=round(1),b=round(2),foreign=round(1,other),changed=round(1,id,"c".repeat(64));
 const blocked=updateImageChecks({},imageIdentity(a),false);
 assert.deepEqual(localUnverifiedRounds([a,b,foreign],blocked),[1]);
 assert.deepEqual(localUnverifiedRounds([changed,b],blocked),[]);
 assert.deepEqual(scorePoints(id,[a,b],localUnverifiedRounds([a,b],blocked)).map(p=>p.score),[null,6]);
 assert.equal(updateImageChecks(blocked,imageIdentity(a),false),blocked);
 assert.deepEqual(localUnverifiedRounds([a,b],updateImageChecks(blocked,imageIdentity(a),true)),[]);
});
test("network outages and cancellation are not integrity flags; explicit invalid image reads are locally unsafe",()=>{
 for(const error of [new ApiError("network","offline"),new ApiError("aborted","canceled"),new ApiError("rejected","origin",403)])assert.equal(blocksImage(error),false);
 for(const error of [new ApiError("protocol","hash mismatch"),new ApiError("not-found","missing",404),new ApiError("server","refused",500)])assert.equal(blocksImage(error),true);
});
test("shared subject validator has no transport dependency and retains Unicode validation",()=>{
 assert.equal(validSubject("😀".repeat(2000)),true);assert.equal(validSubject("😀".repeat(2001)),false);assert.equal(validSubject(" "),false);assert.equal(validSubject("\ud800"),false);
});

test("integrity flags from independent list, metrics, detail and events form one affected set",async()=>{
 const {combineAffected}=await import("../src/services/integrationState.ts");
 assert.deepEqual(combineAffected([{number:2,status:"error"},{number:3,status:"reviewed"}],[{roundNumber:4,status:"error"}],[1,2],[5],[4]),[1,2,4,5]);
 assert.deepEqual(combineAffected([],[],[],[]),[]);
});
test("late response after timeout is not misclassified as caller cancellation",async()=>{
 const {createApiClient}=await import("../src/services/apiClient.ts");
 const {createRunService}=await import("../src/services/runService.ts");
 const s=createRunService(createApiClient(async()=>{await new Promise(r=>setTimeout(r,15));return new Response(JSON.stringify({status:"ok",model_configured:true}),{headers:{"content-type":"application/json"}});},1));
 await assert.rejects(s.getHealth(),e=>e.kind==="network"&&e.message.includes("timed out"));
});

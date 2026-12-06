import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createHash} from "node:crypto";
import {createApiClient} from "../src/services/apiClient.ts";
import {createRoundService,verifyPng} from "../src/services/roundService.ts";
import {decodeRound,mapRound,chooseRound,roundLabel} from "../src/services/roundMappers.ts";

const id="a".repeat(32), other="b".repeat(32);
const hash="0fea98f06e6205828efc7b6425ad1620a4e6c208cebefa95070ead61c9976331";
const review=JSON.parse(await readFile(new URL("../../examples/robot-portrait/review_001.json",import.meta.url),"utf8"));
const png=await readFile(new URL("../../examples/robot-portrait/round_001.png",import.meta.url));
const pending=(n=1)=>({run_id:id,round_number:n,status:"pending",image_path:null,image_sha256:null,image_url:null,painter_summary:null,painter_metrics:null,review_path:null,review_sha256:null,critic_feedback:null,critic_score:null,duration_ms:null});
const saved=(n=1)=>({...pending(n),status:"snapshot_saved",image_path:`round_${String(n).padStart(3,"0")}.png`,image_sha256:hash,image_url:`/api/v1/runs/${id}/rounds/${n}/image`,painter_summary:"Stored summary"});
const reviewed=()=>({...saved(),status:"reviewed",review_path:"review_001.json",review_sha256:"d".repeat(64),critic_feedback:review,critic_score:review.score,duration_ms:50});
const json=(v,status=200)=>new Response(JSON.stringify(v),{status,headers:{"content-type":"application/json"}});
function harness(reply){const calls=[];return {calls,service:createRoundService(createApiClient(async(path,init)=>{calls.push({path,init});return reply(path,init)}))}}
const map=r=>mapRound(decodeRound(r));
const ab=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);
test("ordered persisted rounds, pending and incomplete snapshots, no invented round counts",async()=>{
 const {service,calls}=harness(()=>json([reviewed(),{...saved(2),status:"incomplete"},pending(3)]));
 const rows=await service.getRounds(id);assert.equal(calls[0].path,`/api/v1/runs/${id}/rounds`);
 assert.equal(rows[0].feedback.score,6);assert.equal(rows[1].feedback,null);assert.ok(rows[1].imageUrl);
 assert.equal(rows[2].imageUrl,null);assert.equal(roundLabel(rows[1]),"Saved · incomplete");
});
test("selected detail verifies run, number, score and image-bound review",async()=>{
 const {service,calls}=harness(()=>json(reviewed()));
 const r=await service.getRound(id,1);assert.equal(calls[0].path,`/api/v1/runs/${id}/rounds/1`);assert.equal(r.feedback.decision,"CONTINUE");assert.deepEqual(r.feedback.issues,review.issues);
 for(const bad of [{...reviewed(),critic_score:7},{...reviewed(),critic_feedback:{...review,image_sha256:"f".repeat(64)}},{...reviewed(),critic_feedback:{...review,round_number:2}},{...pending(),run_id:other},pending(2)]){
 await assert.rejects(harness(()=>json(bad)).service.getRound(id,1),e=>e.kind==="protocol");}
});
test("reject foreign URL, path traversal, malformed status, duplicate or unordered rows",async()=>{
 for(const bad of [{...saved(),image_url:"https://example.com/image.png"},{...saved(),image_url:`/api/v1/runs/${other}/rounds/1/image`},{...saved(),image_path:"../round_001.png"},{...pending(),status:"unknown"},{...reviewed(),critic_feedback:{...review,score:11}}]){
 await assert.rejects(harness(()=>json([bad])).service.getRounds(id),e=>e.kind==="protocol");}
 for(const rows of [[pending(1),pending(1)],[pending(2),pending(1)],[{...pending(),run_id:other}]])await assert.rejects(harness(()=>json(rows)).service.getRounds(id),e=>e.kind==="protocol");
});
test("invalid identity is rejected before request; empty and 404 remain distinct",async()=>{
 const {service,calls}=harness(()=>json([]));
 await assert.rejects(service.getRounds("bad"),e=>e.kind==="input");
 for(const n of [0,31,1.5,undefined])await assert.rejects(service.getRound(id,n),e=>e.kind==="input");
 assert.equal(calls.length,0);assert.deepEqual(await service.getRounds(id),[]);
 await assert.rejects(harness(()=>json({},404)).service.getRound(id,1),e=>e.kind==="not-found");
});
test("flagged error suppresses historical review and PNG availability",()=>{
 const r=map({...reviewed(),status:"error",image_url:null});
 assert.equal(r.feedback,null);assert.equal(r.imageUrl,null);assert.equal(roundLabel(r),"Artifact unavailable");
});
test("follow latest selects highest intact saved round; manual selection retained across refresh",()=>{
 const rows=[map(reviewed()),map(saved(2)),map(pending(3))];
 assert.equal(chooseRound(rows,null),2);assert.equal(chooseRound(rows,1),1);
 assert.equal(chooseRound([map(pending(3))],1),1);assert.equal(chooseRound([map(pending(3))],null),3);assert.equal(chooseRound([],null),null);
 assert.equal(chooseRound([map(reviewed()),map({...saved(2),status:"error",image_url:null})],null),1);
});
test("fetch original historical PNG, preserve bytes, verify header and recorded SHA-256",async()=>{
 assert.equal(createHash("sha256").update(png).digest("hex"),hash);
 const {service,calls}=harness(()=>new Response(png,{headers:{"content-type":"image/png"}}));
 const blob=await service.getImage(map(reviewed()));
 assert.equal(blob.type,"image/png");assert.deepEqual(Buffer.from(await blob.arrayBuffer()),png);
 assert.equal(calls[0].path,saved().image_url);assert.equal(calls[0].init.method,"GET");assert.equal(calls[0].init.redirect,"error");assert.equal(calls[0].init.cache,"no-store");
});
test("reject wrong media, wrong hash, damaged or wrong dimensions and missing image",async()=>{
 const {service,calls}=harness(()=>new Response(png,{headers:{"content-type":"text/html"}}));
 await assert.rejects(service.getImage(map(saved())),e=>e.kind==="protocol");
 await assert.rejects(service.getImage(map(pending())),e=>e.kind==="input");assert.equal(calls.length,1);
 await assert.rejects(verifyPng(ab(png),"e".repeat(64)),e=>e.kind==="protocol");
 const corrupt=Buffer.from(png);corrupt[16]=1;await assert.rejects(verifyPng(ab(corrupt),hash),e=>e.kind==="protocol");
 await assert.rejects(verifyPng(new ArrayBuffer(8),hash),e=>e.kind==="protocol");
 await assert.rejects(harness(()=>json({},500)).service.getImage(map(saved())),e=>e.kind==="server");
});
test("canceled PNG read does not issue another request",async()=>{
 const controller=new AbortController();
 const {service,calls}=harness((path,init)=>new Promise((resolve,reject)=>init.signal.addEventListener("abort",()=>reject(Error("abort")),{once:true})));
 const pendingRead=service.getImage(map(saved()),controller.signal);controller.abort();
 await assert.rejects(pendingRead,e=>e.kind==="aborted");assert.equal(calls.length,1);
});

test("run-level integrity flags override stale list records, preserving unaffected snapshots",async()=>{
 const {mapDetail}=await import("../src/services/apiMappers.ts");
 const {excludeAffected,sameRoundSnapshot}=await import("../src/services/roundMappers.ts");
 const run=mapDetail({id,subject:"Test",style:"",status:"failed",created_at:"2026-12-06T16:00:00Z",started_at:null,finished_at:null,stop_reason:"artifact_integrity",error:"artifact_integrity",summary:{artifact_integrity:{status:"failed",affected_rounds:[1,1,31,"2"]}}});
 assert.deepEqual(run.affectedRounds,[1]);
 const before=[map(reviewed()),map(saved(2))];
 const after=excludeAffected(before,run.affectedRounds);
 assert.equal(after[0].status,"error");assert.equal(after[0].imageUrl,null);assert.equal(after[0].feedback,null);
 assert.equal(after[1],before[1]);assert.equal(before[0].status,"reviewed");
 assert.equal(chooseRound(after,null),2);
 assert.equal(sameRoundSnapshot(before[0],after[0]),false);
});
test("list/detail reconciliation rejects stale status, hash, review and identity changes",async()=>{
 const {sameRoundSnapshot}=await import("../src/services/roundMappers.ts");
 const a=map(reviewed());
 assert.equal(sameRoundSnapshot(a,{...a}),true);
 for(const change of [{runId:other},{number:2},{status:"error"},{imageSha256:"e".repeat(64)},{reviewSha256:"e".repeat(64)},{imageUrl:null}])assert.equal(sameRoundSnapshot(a,{...a,...change}),false);
});
test("STOP and zero scores are preserved as recorded, not inferred run success",()=>{
 const r=map({...reviewed(),critic_feedback:{...review,decision:"STOP",score:0},critic_score:0});
 assert.equal(r.feedback.score,0);assert.equal(r.feedback.decision,"STOP");assert.equal(roundLabel(r),"0/10 · STOP");
});

test("scoreless reviewed round keeps valid feedback and STOP decision",()=>{
  const r=map({...reviewed(),critic_feedback:{...review,decision:"STOP",score:null},critic_score:null});
  assert.equal(r.feedback.score,null);
  assert.equal(r.feedback.decision,"STOP");
  assert.equal(roundLabel(r),"Not scored · STOP");
});

import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createApiClient} from "../src/services/apiClient.ts";
import {createRoundService} from "../src/services/roundService.ts";
import {mapRound,decodeRound,excludeAffected} from "../src/services/roundMappers.ts";
import {comparable,scoreFor,scorePoints,comparisonOptions,initialPair,selectedPairRound,snapshotKey,createComparisonService} from "../src/services/comparison.ts";
const id="a".repeat(32),foreign="b".repeat(32),base=`/api/v1/runs/${id}/rounds`;
const png=await Promise.all([1,2].map(n=>readFile(new URL(`../../examples/robot-portrait/round_00${n}.png`,import.meta.url))));
const hashes=["0fea98f06e6205828efc7b6425ad1620a4e6c208cebefa95070ead61c9976331","a26b479c753898f1ad611d716c8a1dd00b5f1b84a5f1f66bdf403e7112ceccbc"];
const review=await Promise.all([1,2].map(async n=>JSON.parse(await readFile(new URL(`../../examples/robot-portrait/review_00${n}.json`,import.meta.url),"utf8"))));
function dto(n,score,decision="CONTINUE"){
 const hash=hashes[(n-1)%2],number=String(n).padStart(3,"0");
 return {run_id:id,round_number:n,status:score===null?"snapshot_saved":"reviewed",image_path:`round_${number}.png`,image_sha256:hash,image_url:`${base}/${n}/image`,painter_summary:null,painter_metrics:null,review_path:score===null?null:`review_${number}.json`,review_sha256:score===null?null:"e".repeat(64),critic_feedback:score===null?null:{...review[(n-1)%2],round_number:n,image_sha256:hash,score,decision},critic_score:score,duration_ms:null};
}
const row=(n,score,decision)=>mapRound(decodeRound(dto(n,score,decision)));
const first=row(1,6),second=row(2,10,"STOP"),pending=row(3,null),zero=row(4,0);
const asJson=v=>new Response(JSON.stringify(v),{headers:{"content-type":"application/json"}});
test("score chart preserves actual persisted round numbers, zero and downward trends",()=>{
 const points=scorePoints(id,[zero,second,first,pending]);
 assert.deepEqual(points.map(p=>[p.number,p.score,p.decision]),[[1,6,"CONTINUE"],[2,10,"STOP"],[3,null,null],[4,0,"CONTINUE"]]);
 assert.equal(points[2].label,"Review pending");
 assert.deepEqual(scorePoints(id,[first,zero]).map(p=>p.number),[1,4]);
});
test("score chart excludes foreign rows, invalid values and affected reviews without invented zeros",()=>{
 const bad={...second,feedback:{...second.feedback,score:NaN}};
 for(const r of [bad,{...second,feedback:{...second.feedback,score:11}},{...second,reviewSha256:null},{...second,status:"error"},{...second,runId:foreign}])assert.equal(scoreFor(id,r),null);
 assert.deepEqual(scorePoints(id,[first,second,{...zero,runId:foreign}],[2]).map(p=>[p.number,p.score,p.label]),[[1,6,"Reviewed"],[2,null,"Artifact unavailable"]]);
 assert.deepEqual(scorePoints(id,[]),[]);
});
test("comparison admits any intact same-run saved snapshot, even incomplete or unreviewed",()=>{
 const incomplete={...pending,status:"incomplete"};
 assert.equal(comparable(id,incomplete),true);assert.equal(scoreFor(id,incomplete),null);
 for(const r of [{...first,status:"pending"},{...first,status:"error"},{...first,imageUrl:null},{...first,imageUrl:"https://example.com/image.png"},{...first,runId:foreign}])assert.equal(comparable(id,r),false);
 assert.equal(comparable(id,first,[1]),false);
 assert.deepEqual(comparisonOptions(id,[incomplete,second,first,{...zero,runId:foreign}],[2]).map(r=>r.number),[1,3]);
});
test("pair initialization uses selected snapshot and distinct round, requires two options",()=>{
 assert.equal(initialPair([first],1),null);assert.equal(initialPair([],null),null);
 assert.deepEqual(initialPair([first,second,pending],2),[1,2]);
 assert.deepEqual(initialPair([first,second,pending],1),[2,1]);
 assert.deepEqual(initialPair([first,second,pending],null),[1,3]);
});
test("manual comparison identity is not silently replaced when round disappears or is corrupted",()=>{
 const pair=[1,2];assert.equal(selectedPairRound(id,[first,second],pair[0],pair[1]),first);
 assert.equal(selectedPairRound(id,[second],1,2),null);assert.equal(selectedPairRound(id,[first,second],1,2,[1]),null);
 assert.equal(selectedPairRound(id,[first,second],2,2),null);assert.equal(selectedPairRound(id,[{...first,runId:foreign}],1,2),null);
 assert.equal(selectedPairRound(id,excludeAffected([first,second],[1]),1,2),null);
 assert.notEqual(snapshotKey(first),snapshotKey({...first,reviewSha256:"f".repeat(64)}));
});
test("comparison metadata verifies selected identity and both original historical PNG byte arrays",async()=>{
 const calls=[];const service=createRoundService(createApiClient(async(path,init)=>{
  calls.push({path,init});
  for(const n of [1,2]){
   if(path===`${base}/${n}`)return asJson(dto(n,n===1?6:10,n===1?"CONTINUE":"STOP"));
   if(path===`${base}/${n}/image`)return new Response(png[n-1],{headers:{"content-type":"image/png"}});
  }
  throw Error("unexpected request");
 }));
 const compare=createComparisonService(service);
 for(const [i,r] of [first,second].entries()){
  const fresh=await compare.readRound(id,r);
  const bytes=Buffer.from(await (await service.getImage(fresh)).arrayBuffer());
  assert.deepEqual(bytes,png[i]);
 }
 assert.deepEqual(calls.map(c=>c.path),[base+"/1",base+"/1/image",base+"/2",base+"/2/image"]);
 assert.ok(calls.every(c=>c.init.method==="GET"&&c.init.redirect==="error"&&c.init.cache==="no-store"));
});
test("comparison rejects wrong identity, changed review, stale status and foreign listing",async()=>{
 for(const changed of [{...first,runId:foreign},{...first,imageSha256:hashes[1]},{...first,reviewSha256:"f".repeat(64)},{...first,status:"error"},{...first,number:2}]){
  const compare=createComparisonService({getRound:async()=>changed});
  await assert.rejects(compare.readRound(id,first),e=>e.kind==="conflict");
 }
 let calls=0;const compare=createComparisonService({getRound:async()=>{calls++;return first;}});
 await assert.rejects(compare.readRound(id,{...first,runId:foreign}),e=>e.kind==="input");assert.equal(calls,0);
});
test("canceling obsolete comparison metadata prevents publication",async()=>{
 const controller=new AbortController();
 let finish;const compare=createComparisonService({getRound:()=>new Promise(resolve=>{finish=resolve;})});
 const request=compare.readRound(id,first,controller.signal);controller.abort();finish(first);
 await assert.rejects(request,e=>e.kind==="aborted");
});

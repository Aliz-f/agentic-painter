import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createApiClient} from "../src/services/apiClient.ts";
import {createArtifactService,pngUnavailable,zipUnavailable,verifyZipEnvelope} from "../src/services/artifactService.ts";
import {mapRound,decodeRound} from "../src/services/roundMappers.ts";
import {mapDetail,decodeDetail} from "../src/services/apiMappers.ts";
import {initiateDownload} from "../src/services/browserDownload.ts";
import {evidenceZip} from "./zipFixture.mjs";
const id="a".repeat(32),other="b".repeat(32),base=`/api/v1/runs/${id}`;
const png=await readFile(new URL("../../examples/robot-portrait/round_001.png",import.meta.url));
const hash="0fea98f06e6205828efc7b6425ad1620a4e6c208cebefa95070ead61c9976331";
const row={run_id:id,round_number:1,status:"snapshot_saved",image_path:"round_001.png",image_sha256:hash,image_url:base+"/rounds/1/image",painter_summary:null,painter_metrics:null,review_path:null,review_sha256:null,critic_feedback:null,critic_score:null,duration_ms:null};
const run={id,subject:"Offline test",style:"",status:"completed",created_at:"2026-12-06T16:00:00Z",started_at:null,finished_at:"2026-12-06T16:01:00Z",stop_reason:"max_rounds",error:null,summary:{}};
const zip=evidenceZip({"summary.json":"{}\n","events.jsonl":"","conversation.log":"","round_001.png":png});
const saved=mapRound(decodeRound(row)),detail=mapDetail(decodeDetail(run));
const json=(v,status=200)=>new Response(JSON.stringify(v),{status,headers:{"content-type":"application/json"}});
const binary=(v,type)=>new Response(v,{headers:{"content-type":type}});
const ab=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);
function harness(overrides={}){
 const calls=[];
 const reply=path=>path===base?json(run):path===base+"/rounds"?json([row]):path===base+"/rounds/1"?json(row):path===row.image_url?binary(png,"image/png"):path===base+"/export"?binary(zip,"application/zip"):json({},404);
 const service=createArtifactService(createApiClient(async(path,init)=>{calls.push({path,init});return overrides[path]?overrides[path](init):reply(path);}));
 return {service,calls};
}
test("PNG downloads exact original bytes, safe name and GET only",async()=>{
 const {service,calls}=harness();const result=await service.downloadPng(id,saved);
 assert.equal(result.filename,`painting-${id}-round_001.png`);assert.equal(result.blob.type,"image/png");assert.deepEqual(Buffer.from(await result.blob.arrayBuffer()),png);
 assert.deepEqual(calls.map(c=>c.path),[base,base+"/rounds/1",row.image_url,base,base+"/rounds/1"]);assert.ok(calls.every(c=>c.init.method==="GET"&&c.init.redirect==="error"&&c.init.cache==="no-store"));
});
test("PNG allowed for active and incomplete intact snapshots but never affected/missing/foreign",async()=>{
 const {service}=harness({[base]:()=>json({...run,status:"running",finished_at:null}),[base+"/rounds/1"]:()=>json({...row,status:"incomplete"})});
 assert.equal((await service.downloadPng(id,saved)).blob.size,png.length);
 for(const r of [{...saved,runId:other},{...saved,status:"error"},{...saved,imageUrl:null},{...saved,imageUrl:"https://example.com/a.png"}]){const h=harness();await assert.rejects(h.service.downloadPng(id,r),e=>e.kind==="input");assert.equal(h.calls.length,0);}
 const h=harness({[base]:()=>json({...run,status:"failed",summary:{artifact_integrity:{status:"failed",affected_rounds:[1]}}})});
 await assert.rejects(h.service.downloadPng(id,saved),e=>e.kind==="input");assert.ok(!h.calls.some(c=>c.path===row.image_url));
 assert.equal(pngUnavailable(id,saved,[2]),null);
});
test("PNG detects changed hash, wrong content type, corrupt bytes and server rejection",async()=>{
 const changed=harness({[base+"/rounds/1"]:()=>json({...row,image_sha256:"e".repeat(64)})});
 await assert.rejects(changed.service.downloadPng(id,saved),e=>e.kind==="conflict");
 for(const response of [()=>binary(png,"text/html"),()=>binary(Buffer.concat([png,Buffer.from([1])]),"image/png"),()=>json({},500)])await assert.rejects(harness({[row.image_url]:response}).service.downloadPng(id,saved));
});
test("terminal ZIP retains every byte and deterministic filename, with fresh before/after reads",async()=>{
 const {service,calls}=harness();const result=await service.downloadZip(id);
 assert.equal(result.filename,`painting-${id}.zip`);assert.equal(result.blob.type,"application/zip");assert.deepEqual(Buffer.from(await result.blob.arrayBuffer()),zip);
 assert.deepEqual(calls.map(c=>c.path),[base,base+"/rounds",base+"/export",base,base+"/rounds"]);
 assert.equal(calls[2].init.headers.Accept,"application/zip");
});
test("failed and interrupted intact runs export evidence; active or flagged runs blocked",async()=>{
 for(const status of ["failed","interrupted"]){const h=harness({[base]:()=>json({...run,status,stop_reason:"shutdown"})});assert.equal((await h.service.downloadZip(id)).blob.size,zip.length);}
 for(const r of [{...run,status:"queued"},{...run,status:"running"},{...run,status:"failed",stop_reason:"artifact_integrity"},{...run,summary:{artifact_integrity:{status:"failed",affected_rounds:[1]}}}]){
  const h=harness({[base]:()=>json(r)});await assert.rejects(h.service.downloadZip(id),e=>e.kind==="input");assert.ok(!h.calls.some(c=>c.path===base+"/export"));
 }
 const h=harness({[base+"/rounds"]:()=>json([{...row,status:"error",image_url:null}])});await assert.rejects(h.service.downloadZip(id),e=>e.kind==="input");assert.ok(!h.calls.some(c=>c.path===base+"/export"));
 assert.notEqual(zipUnavailable(id,detail,[saved],true),null);
});
test("export 409, sanitized 500, missing run, wrong type and no retry",async()=>{
 for(const [status,kind] of [[409,"conflict"],[500,"server"],[404,"not-found"]]){
  const h=harness({[base+"/export"]:()=>json({detail:"private internal path"},status)});
  await assert.rejects(h.service.downloadZip(id),e=>e.kind===kind&&!e.message.includes("private"));
  assert.equal(h.calls.filter(c=>c.path===base+"/export").length,1);
 }
 await assert.rejects(harness({[base+"/export"]:()=>binary(zip,"text/html")}).service.downloadZip(id),e=>e.kind==="protocol");
});
test("ZIP envelope rejects empty, truncated or invalid directory without re-encoding",async()=>{
 assert.deepEqual(Buffer.from(await verifyZipEnvelope(ab(zip)).arrayBuffer()),zip);
 for(const b of [Buffer.alloc(0),zip.subarray(0,-1),Buffer.from("not a zip"),evidenceZip({"summary.json":"{}"})])assert.throws(()=>verifyZipEnvelope(ab(b)),e=>e.kind==="protocol");
 const corrupted=Buffer.from(zip);corrupted.writeUInt32LE(0xffffffff,corrupted.length-6);assert.throws(()=>verifyZipEnvelope(ab(corrupted)));
});
test("metadata changed or integrity failed after export prevents releasing ZIP",async()=>{
 for(const after of [{...run,finished_at:"2026-12-06T16:02:00Z"},{...run,status:"failed",summary:{artifact_integrity:{status:"failed",affected_rounds:[1]}}}]){
  let reads=0;const h=harness({[base]:()=>json(++reads===1?run:after)});await assert.rejects(h.service.downloadZip(id));assert.equal(h.calls.filter(c=>c.path===base+"/export").length,1);
 }
});
test("cancellation prevents transfer or publication; invalid run id has no requests",async()=>{
 const ctrl=new AbortController();ctrl.abort();const h=harness();await assert.rejects(h.service.downloadZip(id,ctrl.signal),e=>e.kind==="aborted");await assert.rejects(h.service.downloadZip("bad"),e=>e.kind==="input");assert.equal(h.calls.length,0);
 const cancel=new AbortController();const interrupted=harness({[base+"/export"]:()=>{cancel.abort();return binary(zip,"application/zip");}});
 await assert.rejects(interrupted.service.downloadZip(id,cancel.signal),e=>e.kind==="aborted");
});
test("browser handoff uses original Blob and safe filename; revokes URL on success or error",()=>{
 const artifact={blob:new Blob([png],{type:"image/png"}),filename:`painting-${id}-round_001.png`},calls=[];let release;
 const host={createUrl:b=>{assert.equal(b,artifact.blob);return "blob:test";},activate:(url,name)=>calls.push([url,name]),later:fn=>{release=fn;},revokeUrl:url=>calls.push(url)};
 initiateDownload(artifact,host);assert.deepEqual(calls,[["blob:test",artifact.filename]]);release();assert.equal(calls.at(-1),"blob:test");
 assert.throws(()=>initiateDownload(artifact,{...host,activate:()=>{throw Error("blocked");}}));assert.equal(calls.at(-1),"blob:test");
});

test("integrity reconciliation after PNG retrieval prevents stale download",async()=>{
 let reads=0;
 const h=harness({[base]:()=>json(++reads===1?run:{...run,status:"failed",summary:{artifact_integrity:{status:"failed",affected_rounds:[1]}}})});
 await assert.rejects(h.service.downloadPng(id,saved),e=>e.kind==="input");
 assert.equal(h.calls.filter(c=>c.path===row.image_url).length,1);
});

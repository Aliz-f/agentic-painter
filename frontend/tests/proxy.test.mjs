import test from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import { createServer as createHttpServer } from "node:http";
import { fileURLToPath } from "node:url";
import { createServer as createViteServer, resolveConfig } from "vite";
import { consumeRunEvents } from "../src/services/eventStream.ts";
import { createInspectorService } from "../src/services/inspectorService.ts";
import { createApiClient } from "../src/services/apiClient.ts";
import { createArtifactService } from "../src/services/artifactService.ts";
import { mapRound, decodeRound } from "../src/services/roundMappers.ts";
import { readFile } from "node:fs/promises";
import { evidenceZip } from "./zipFixture.mjs";

const configFile = fileURLToPath(new URL("../vite.config.ts", import.meta.url));
test("Vite uses a loopback-only same-origin proxy and forwards REST and SSE to isolated offline fixture", {timeout: 20000}, async () => {
  const resolved = await resolveConfig({configFile}, "serve");
  for (const config of [resolved.server, resolved.preview]) {
    assert.equal(config.host, "127.0.0.1");
    assert.equal(config.strictPort, true);
    assert.equal(config.proxy["/api"].target, "http://127.0.0.1:8000");
    assert.equal(config.proxy["/api"].changeOrigin, true);
  }
  const seen = [];
  const cursors = [];
  const runId = "c".repeat(32);
  const base = `/api/v1/runs/${runId}`;
  const eventPath = `${base}/events`;
  const png = await readFile(new URL("../../examples/robot-portrait/round_001.png",import.meta.url));
  const round = {run_id:runId,round_number:1,status:"incomplete",image_path:"round_001.png",image_sha256:"0fea98f06e6205828efc7b6425ad1620a4e6c208cebefa95070ead61c9976331",image_url:base+"/rounds/1/image",painter_summary:null,painter_metrics:null,review_path:null,review_sha256:null,critic_feedback:null,critic_score:null,duration_ms:null};
  const run = {id:runId,subject:"Offline test",style:"",status:"interrupted",created_at:"2026-12-06T16:00:00Z",started_at:null,finished_at:"2026-12-06T16:01:00Z",stop_reason:"shutdown",error:null,summary:{}};
  const zip=evidenceZip({"summary.json":"{}\n","events.jsonl":"","conversation.log":"","round_001.png":png});
  const conversationPath = `/api/v1/runs/${runId}/conversation`;
  const metricsPath = `/api/v1/runs/${runId}/metrics`;
  const journal = [{sequence:1,timestamp:"2026-12-06T16:00:00Z",kind:"message",author:"user",round_number:0,subject:"Offline test"}];
  const observed = {run_id:runId,status:"completed",elapsed_seconds:null,rounds_reviewed:0,rounds_completed_events:0,model_requests_prepared:0,painter_model_requests:0,critic_model_requests:0,tool_calls:0,tool_results:0,tool_errors:0,reported_successful_primitives:null,input_tokens:null,output_tokens:null,total_tokens:null,usage_reports:[],rounds:[],artifact_integrity:null};
  const fixture = createHttpServer(async (req, res) => {
    let body = "";
    for await (const chunk of req) body += chunk;
    seen.push({method: req.method, url: req.url, host: req.headers.host, body});
    if (req.method === "GET" && req.url === eventPath) {
      cursors.push(req.headers["last-event-id"]);
      if (req.headers["last-event-id"] === "2") { res.statusCode = 204; res.end(); return; }
      if (req.headers["last-event-id"] !== "0") { res.statusCode = 422; res.end(); return; }
      res.setHeader("Content-Type","text/event-stream");
      res.setHeader("Cache-Control","no-cache");
      res.flushHeaders();
      const frame = (n,type) => `id: ${n}\nevent: ${type}\ndata: ${JSON.stringify({id:n,run_id:runId,round_number:null,type,timestamp:"2026-12-06T16:00:00Z",agent:null,payload:{}})}\n\n`;
      res.write(": heartbeat\n\n"+frame(1,"run.started"));
      setImmediate(()=>res.end(frame(2,"run.completed")));
      return;
    }
    if(req.method==="GET"&&req.url===round.image_url){res.setHeader("Content-Type","image/png");res.end(png);return;}
    if(req.method==="GET"&&req.url===base+"/export"){res.setHeader("Content-Type","application/zip");res.end(zip);return;}
    res.setHeader("Content-Type","application/json");
    if(req.method==="GET"&&req.url===base){res.end(JSON.stringify(run));return;}
    if(req.method==="GET"&&req.url===base+"/rounds"){res.end(JSON.stringify([round]));return;}
    if(req.method==="GET"&&req.url===base+"/rounds/1"){res.end(JSON.stringify(round));return;}
    if(req.method==="GET"&&req.url===conversationPath){res.end(JSON.stringify(journal));return;}
    if(req.method==="GET"&&req.url===metricsPath){res.end(JSON.stringify(observed));return;}
    if (req.method === "GET" && req.url === "/api/health") {
      res.end(JSON.stringify({status:"ok",model_configured:false}));
    } else if (req.method === "POST" && req.url === "/api/v1/runs") {
      res.statusCode = 202;
      res.end(JSON.stringify({run_id:"c".repeat(32),status:"queued",max_rounds:30}));
    } else { res.statusCode = 404; res.end("{}"); }
  });
  let vite;
  try {
    fixture.listen(0,"127.0.0.1");
    await once(fixture,"listening");
    const upstream = `127.0.0.1:${fixture.address().port}`;
    const target = `http://${upstream}`;
    vite = await createViteServer({
      configFile, logLevel:"silent",
      server:{host:"127.0.0.1",port:0,strictPort:true,ws:false,proxy:{"/api":{target,changeOrigin:true}}},
    });
    // Never send a request unless the target is precisely the temporary fixture.
    assert.equal(vite.config.server.proxy["/api"].target,target);
    await vite.listen(0);
    const origin = `http://127.0.0.1:${vite.httpServer.address().port}`;
    const health = await fetch(origin+"/api/health");
    assert.equal(health.status,200);
    assert.deepEqual(await health.json(),{status:"ok",model_configured:false});
    const result = await fetch(origin+"/api/v1/runs", {method:"POST",headers:{"Content-Type":"application/json","Origin":origin},body:JSON.stringify({subject:"Offline test"})});
    assert.equal(result.status,202);
    assert.equal((await result.json()).run_id,"c".repeat(32));
    const received = [], states = [];
    const streamAbort = new AbortController();
    await consumeRunEvents({runId,cursor:"0",signal:streamAbort.signal,fetcher:(path,init)=>fetch(origin+path,init),onEvent:e=>received.push(e.id),onState:s=>states.push(s.status),onReset:()=>assert.fail("unexpected reset"),onReconcile:()=>{},sleep:async()=>{},retryDelays:[0,0],idleMs:5000});
    assert.deepEqual(received,["1","2"]);assert.deepEqual(cursors,["0","2"]);assert.equal(states.at(-1),"drained");
    const inspector=createInspectorService(createApiClient((path,init)=>fetch(origin+path,init)));
    assert.equal((await inspector.getConversation(runId))[0].text,"Offline test");
    const metrics=await inspector.getMetrics(runId);assert.equal(metrics.toolCalls,0);assert.equal(metrics.elapsedSeconds,null);
    const artifacts=createArtifactService(createApiClient((path,init)=>fetch(origin+path,init)));
    assert.deepEqual(Buffer.from(await (await artifacts.downloadPng(runId,mapRound(decodeRound(round)))).blob.arrayBuffer()),png);
    assert.deepEqual(Buffer.from(await (await artifacts.downloadZip(runId)).blob.arrayBuffer()),zip);
    assert.deepEqual(seen.slice(0,6),[
      {method:"GET",url:"/api/health",host:upstream,body:""},
      {method:"POST",url:"/api/v1/runs",host:upstream,body:'{"subject":"Offline test"}'},
      {method:"GET",url:eventPath,host:upstream,body:""},
      {method:"GET",url:eventPath,host:upstream,body:""},
      {method:"GET",url:conversationPath,host:upstream,body:""},
      {method:"GET",url:metricsPath,host:upstream,body:""},
    ]);
    // Parallel preflight reads can arrive in either order; binary requests must be unique.
    const downloads=seen.slice(6);assert.equal(downloads.length,10);assert.ok(downloads.every(r=>r.method==="GET"&&r.host===upstream&&r.body===""));
    assert.deepEqual(downloads.map(r=>r.url).sort(),[base,base,base,base,base+"/rounds/1",base+"/rounds/1",base+"/rounds",base+"/rounds",round.image_url,base+"/export"].sort());
  } finally {
    await vite?.close();
    fixture.closeAllConnections();
    if (fixture.listening) await new Promise(resolve=>fixture.close(resolve));
  }
});

 test("container proxy is fixed to the internal backend and serves built UI on 5173", async () => {
  const { localServerOptions } = await import("../vite.config.ts");
  const config = localServerOptions(true);
  for (const options of [config.server, config.preview]) {
    assert.equal(options.host, "0.0.0.0");
    assert.equal(options.port, 5173);
    assert.equal(options.strictPort, true);
    assert.equal(options.proxy["/api"].target, "http://backend:8000");
    assert.equal(options.proxy["/api"].changeOrigin, true);
  }
  assert.equal(localServerOptions(false).preview.port, 4173);
});

import test from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import { createServer as createHttpServer } from "node:http";
import { fileURLToPath } from "node:url";
import { createServer as createViteServer, resolveConfig } from "vite";
import { consumeRunEvents } from "../src/services/eventStream.ts";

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
  const eventPath = `/api/v1/runs/${runId}/events`;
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
    res.setHeader("Content-Type","application/json");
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
    assert.deepEqual(seen,[
      {method:"GET",url:"/api/health",host:upstream,body:""},
      {method:"POST",url:"/api/v1/runs",host:upstream,body:'{"subject":"Offline test"}'},
      {method:"GET",url:eventPath,host:upstream,body:""},
      {method:"GET",url:eventPath,host:upstream,body:""},
    ]);
  } finally {
    await vite?.close();
    fixture.closeAllConnections();
    if (fixture.listening) await new Promise(resolve=>fixture.close(resolve));
  }
});

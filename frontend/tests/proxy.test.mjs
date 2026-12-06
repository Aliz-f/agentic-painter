import test from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import { createServer as createHttpServer } from "node:http";
import { fileURLToPath } from "node:url";
import { createServer as createViteServer, resolveConfig } from "vite";

const configFile = fileURLToPath(new URL("../vite.config.ts", import.meta.url));
test("Vite uses a loopback-only same-origin proxy and forwards GET/POST to isolated offline fixture", {timeout: 20000}, async () => {
  const resolved = await resolveConfig({configFile}, "serve");
  for (const config of [resolved.server, resolved.preview]) {
    assert.equal(config.host, "127.0.0.1");
    assert.equal(config.strictPort, true);
    assert.equal(config.proxy["/api"].target, "http://127.0.0.1:8000");
    assert.equal(config.proxy["/api"].changeOrigin, true);
  }
  const seen = [];
  const fixture = createHttpServer(async (req, res) => {
    let body = "";
    for await (const chunk of req) body += chunk;
    seen.push({method: req.method, url: req.url, host: req.headers.host, body});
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
    assert.deepEqual(seen,[
      {method:"GET",url:"/api/health",host:upstream,body:""},
      {method:"POST",url:"/api/v1/runs",host:upstream,body:'{"subject":"Offline test"}'},
    ]);
  } finally {
    await vite?.close();
    fixture.closeAllConnections();
    if (fixture.listening) await new Promise(resolve=>fixture.close(resolve));
  }
});

import {preview} from "vite";
import assert from "node:assert/strict";
const port=Number(process.argv[2]);
assert.ok(Number.isInteger(port)&&port>1024&&port<65536);
const target="http://127.0.0.1:"+port;
const server=await preview({preview:{host:"127.0.0.1",port:0,strictPort:true,proxy:{"/api":{target,changeOrigin:true}}}});
assert.equal(server.config.preview.proxy["/api"].target,target);
console.log("BROWSER_TEST_ORIGIN=http://127.0.0.1:"+server.httpServer.address().port);

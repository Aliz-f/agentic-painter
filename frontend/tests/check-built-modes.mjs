import assert from "node:assert/strict";
import {readdir,readFile} from "node:fs/promises";
async function scripts(dir){
 const assets=await readdir(dir,{withFileTypes:true});
 const parts=await Promise.all(assets.filter(e=>e.isFile()&&e.name.endsWith(".js")).map(e=>readFile(dir+"/"+e.name,"utf8")));
 assert.ok(parts.length>0,"Build has no JavaScript");
 return parts.join("\n");
}
const real=await scripts("dist/assets"),mock=await scripts("dist/mock-preview/assets");
for(const marker of ["265395db679141f298a04297ba2ddf21","Mock run created locally. No inference request was sent."]){
 assert.ok(mock.includes(marker),"Expected mock fixture absent");
 assert.ok(!real.includes(marker),"Real build contains a mock fixture");
}
for(const marker of ["/api/health","/api/v1/runs","Last-Event-ID"]){
 assert.ok(real.includes(marker),"Expected real transport absent");
 assert.ok(!mock.includes(marker),"Mock build contains real transport");
}
console.log("Mode isolation passed: real bundle has no selected fixture markers; mock bundle has no selected API/SSE transport markers.");

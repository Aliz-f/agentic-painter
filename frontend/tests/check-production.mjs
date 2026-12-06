import assert from "node:assert/strict";
import {readdir,readFile} from "node:fs/promises";
async function walk(dir){
 const rows=await readdir(dir,{withFileTypes:true});
 return (await Promise.all(rows.map(r=>r.isDirectory()?walk(dir+"/"+r.name):[dir+"/"+r.name]))).flat();
}
const src=await walk("src"), dist=await walk("dist");
assert.ok(dist.includes("dist/THIRD_PARTY_NOTICES.txt"),"Third-party runtime notices missing");
assert.ok(!src.some(p=>/mock|fixture|stategallery/i.test(p)),"Preview modules remain");
assert.ok(!dist.some(p=>/mock-preview|fixture/i.test(p)),"Preview output remains");
for(const path of [...src,...dist].filter(p=>/\.(tsx?|js|css|html)$/.test(p))){
 const value=await readFile(path,"utf8");
 for(const marker of ["Mock preview","Preparing mock run","Mock run active","Backend example:","Model example:","VITE_STUDIO_MODE","265395db679141f298a04297ba2ddf21","/states","Mock run created locally","MockApp","mockStudioService","mockStateFixtures"]){
  assert.ok(!value.includes(marker),path+" contains "+marker);
 }
 assert.ok(!/https?:\/\/(?:api\.lehmus|fonts\.googleapis|fonts\.gstatic)/i.test(value),path+" contains external runtime endpoint");
}
const js=(await Promise.all(dist.filter(p=>p.endsWith(".js")).map(p=>readFile(p,"utf8")))).join("\n");
for(const marker of ["/api/health","/api/v1/runs","Last-Event-ID"])assert.ok(js.includes(marker),"Backend transport missing: "+marker);
console.log("Production source and bundle audit passed: no preview routes, fixture markers or direct provider/font endpoints.");

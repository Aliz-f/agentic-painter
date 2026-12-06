import assert from "node:assert/strict";
import {readFile,writeFile} from "node:fs/promises";
const lock=JSON.parse(await readFile("package-lock.json","utf8"));
const packages=Object.entries(lock.packages).filter(([path])=>path!=="");
const accepted=new Set(["MIT","Apache-2.0","MPL-2.0","ISC","BSD-3-Clause","0BSD"]);
for(const [path,p] of packages){
 assert.ok(accepted.has(p.license),`Review required: ${path} license ${p.license}`);
 assert.ok(p.resolved?.startsWith("https://registry.npmjs.org/")&&p.integrity?.startsWith("sha512-"),`Unexpected source: ${path}`);
}
const runtime=packages.filter(([,p])=>!p.dev);
assert.deepEqual(runtime.map(([p])=>p).sort(),["node_modules/react","node_modules/react-dom","node_modules/scheduler"]);
const notices=["Agentic Painter frontend — third-party runtime notices",""];
for(const [path,p] of runtime){
 const license=await readFile(path+"/LICENSE","utf8");
 assert.equal(p.license,"MIT");
 assert.match(license,/Permission is hereby granted/);
 notices.push(path.replace(/^node_modules\//,"")+" "+p.version,license.trim(),"");
}
await writeFile("dist/THIRD_PARTY_NOTICES.txt",notices.join("\n")+"\n");
console.log(`License/source metadata checked for ${packages.length} locked entries; ${runtime.length} runtime license notices preserved.`);

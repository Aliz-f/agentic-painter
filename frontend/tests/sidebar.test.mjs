import test from "node:test";
import assert from "node:assert/strict";
import {createElement} from "react";
import {renderToStaticMarkup} from "react-dom/server";
import {createServer} from "vite";
import {mergeHistory} from "../src/services/apiMappers.ts";

const records=Array.from({length:53},(_,i)=>({id:(i+1).toString(16).padStart(32,"0"),subject:"Saved painting "+(i+1),status:"completed",roundLabel:"",createdAt:"2026-12-06T16:00:00Z",stopReason:null}));
test("sidebar renders all loaded history pages, including older links, with a bounded scroll region",async()=>{
 const server=await createServer({server:{middlewareMode:true,hmr:false},appType:"custom"});
 try{
  const {HistorySidebar}=await server.ssrLoadModule("/src/components/HistorySidebar.tsx");
  const first=mergeHistory([],{items:records.slice(0,50),limit:50,offset:0},true);
  const props={runs:first.items,activeRunId:records[3].id,activeView:"run",hasMore:first.hasMore,onLoadMore:()=>{}};
  const initial=renderToStaticMarkup(createElement(HistorySidebar,props));
  assert.equal((initial.match(/class="history-row /g)||[]).length,50);
  assert.match(initial,/sidebar-history-scroll/);
  assert.match(initial,/aria-label="Saved runs, newest first" tabindex="0"/);
  assert.match(initial,/Load older runs/);
  assert.ok(initial.includes('href="/runs/'+records[49].id+'"'));
  const all=mergeHistory(first.items,{items:records.slice(50),limit:50,offset:50},false);
  const final=renderToStaticMarkup(createElement(HistorySidebar,{...props,runs:all.items,hasMore:all.hasMore,activeRunId:records[52].id}));
  assert.equal((final.match(/class="history-row /g)||[]).length,53);
  assert.ok(final.includes('href="/runs/'+records[52].id+'"'));
  assert.ok(final.includes('aria-current="page"'));
  assert.match(final,/53 loaded/);
  assert.doesNotMatch(final,/Load older runs/);
  const error=renderToStaticMarkup(createElement(HistorySidebar,{...props,error:"Unable to read history.",onRefresh:()=>{}}));
  assert.match(error,/role="alert"/);
  assert.match(error,/Refresh runs/);
 }finally{await server.close();}
});

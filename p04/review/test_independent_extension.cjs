'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {webcrypto}=require('node:crypto');if(!globalThis.crypto)Object.defineProperty(globalThis,'crypto',{value:webcrypto});
const {createP04ForgeController}=require('../extension/forge-controller.js');
const sid='11111111-1111-1111-1111-111111111111',jid='22222222-2222-2222-2222-222222222222',ext='a'.repeat(32);
async function fixture(){
 const bytes=new Uint8Array([1,2,3]),sha=Buffer.from(await crypto.subtle.digest('SHA-256',bytes)).toString('hex');
 const selected={selected_indices:[0],selected_names:['Owned'],selected_count:1,triangles:12,texture_count:0};
 const row={id:sid,phase:'done',reviewTabId:44,documentId:'private-source-document',tabId:33,bytes,sha256:sha,receiverJobId:jid,result:{job_id:jid,mode:'clean',status:'CLEAN_PASS'},selection:selected};
 const sender={id:ext,url:`chrome-extension://${ext}/review.html?session=${sid}`,tab:{id:44},frameId:0,documentId:'extension-review-document'};
 const status={status:'READY',session_id:sid,job_uuid:jid,source_glb_sha256:sha,receipt_sha256:'a'.repeat(64),maya_mode:'clean',import_status:'CLEAN_PASS',selected:{...selected,schema:'mesh-scout-review/v1',session_id:sid,engine:'webglripper-1.3.2'}};
 const calls=[];
 const controller=createP04ForgeController({chrome:{runtime:{id:ext}},store:{get:async()=>row},transport:async(op,wire)=>{calls.push({op,wire});return structuredClone(status);}});
 return {row,sender,status,calls,controller};
}
test('terminal status is read-only and explicit inspect emits only bounded identities',async()=>{
 const f=await fixture();assert.equal((await f.controller.handle({type:'P04_FORGE_STATUS',sessionId:sid},f.sender)).ok,true);
 assert.deepEqual(f.calls.map(x=>x.op),['status']);f.calls.length=0;
 assert.equal((await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},f.sender)).ok,true);
 assert.deepEqual(f.calls.map(x=>x.op),['status','inspect']);
 assert.deepEqual(Object.keys(f.calls[1].wire).sort(),['job_uuid','receipt_sha256','session_id','source_glb_sha256']);
});
test('MAIN, content frame, wrong tab and foreign extension never reach loopback',async()=>{
 for(const mutate of [s=>s.url='https://example.com/',s=>s.frameId=1,s=>s.tab.id=33,s=>s.id='b'.repeat(32),s=>delete s.documentId,s=>s.url+= '&command=repair']){
  const f=await fixture();mutate(f.sender);assert.equal((await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},f.sender)).ok,false);assert.equal(f.calls.length,0);
 }
});
test('unknown upload, incomplete terminal and wrong staged bytes cannot dispatch',async()=>{
 for(const mutate of [r=>r.phase='unconfirmed',r=>r.receiverJobId=sid,r=>r.bytes=new Uint8Array([9]),r=>r.result.status='HOLD',r=>delete r.documentId]){
  const f=await fixture();mutate(f.row);assert.equal((await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},f.sender)).ok,false);assert.equal(f.calls.length,0);
 }
});
test('substituted local receipt selection or identity never dispatches inspect',async()=>{
 for(const mutate of [s=>s.job_uuid=sid,s=>s.selected.selected_indices=[1],s=>s.selected.selected_names=['Other'],s=>s.maya_mode='raw_preserve',s=>s.receipt_sha256='unverified']){
  const f=await fixture();mutate(f.status);assert.equal((await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},f.sender)).ok,false);assert.deepEqual(f.calls.map(x=>x.op),['status']);
 }
});
test('browser request cannot carry filesystem paths approval or output policy',async()=>{
 for(const extra of ['path','command','profile','approvePlan','output']){
  const f=await fixture();assert.equal((await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid,[extra]:'payload'},f.sender)).ok,false);assert.equal(f.calls.length,0);
 }
});

async function renderSummary(summary){
 const fs=require('node:fs'),vm=require('node:vm'),nodes={};
 const node=id=>nodes[id]??=(new Proxy({textContent:'',disabled:false},{set(target,key,value){assert.notEqual(key,'innerHTML','Report must use textContent');target[key]=value;return true;}}));
 const result={status:'PASS',summary,images:31,import_status:'CLEAN_PASS',source_glb_sha256:'a'.repeat(64),receipt_sha256:'b'.repeat(64),job_uuid:jid,inspection_sha256:'c'.repeat(64),diagnostic_sha256:'d'.repeat(64),manifest_sha256:'e'.repeat(64)};
 vm.runInNewContext(fs.readFileSync(require('node:path').join(__dirname,'../extension/forge-ui.js'),'utf8'),{URLSearchParams,location:{search:'?session='+sid},document:{getElementById:node},chrome:{runtime:{sendMessage:async()=>({ok:true,result})}},setInterval(){}});
 await new Promise(resolve=>setImmediate(resolve));return nodes;
}
test('UI keeps unknown report metrics and issues distinct from numeric zero',async()=>{
 const nodes=await renderSummary({schema:'mesh-scout-forge-summary/v1',source:{},comparison:{}});
 const text=nodes['forge-report'].textContent;
 assert.match(text,/Замечания сканирования: NOT_VERIFIED/);
 assert.doesNotMatch(text,/Максимальная ошибка UV: 0|Вершины: 0|Замечания сканирования: 0/);
 assert.doesNotMatch(text,new RegExp('e'.repeat(64)));
 assert.match(nodes['forge-proof'].textContent,new RegExp('e'.repeat(64)));
});
test('UI presents actual numerical report values and measured zero issue count as text',async()=>{
 const nodes=await renderSummary({schema:'mesh-scout-forge-summary/v1',source:{vertices:24,triangles:12,texture_count:1},comparison:{uv:'VERIFIED_CORNERS',world_corner_error_cm:0.001,max_uv_error:0.002,min_normal_dot:0.999},issues:{count:0,codes:[],codes_complete:true}});
 const text=nodes['forge-report'].textContent;
 assert.match(text,/Вершины: 24/);assert.match(text,/Треугольники: 12/);assert.match(text,/UV: VERIFIED_CORNERS/);
 assert.match(text,/Максимальная ошибка UV: 0\.002/);assert.match(text,/Замечания сканирования: 0/);
 assert.match(nodes['forge-scope'].textContent,/NOT_VERIFIED/);
});

'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const {webcrypto}=require('node:crypto');
if(!global.crypto)Object.defineProperty(global,'crypto',{value:webcrypto});
const {createP04ForgeController}=require('../extension/forge-controller.js');
const sid='f482f7b7-42bc-4289-b18d-3d246e64eedc',jid='774484db-4649-40b6-bd89-26577e9b544b',id='a'.repeat(32);
async function fixture(mode='clean'){
  const bytes=Uint8Array.of(1,2,3,4),sha=Buffer.from(await crypto.subtle.digest('SHA-256',bytes)).toString('hex');
  const selection={selected_indices:[4],selected_names:['Owned mesh'],selected_count:1,triangles:12,texture_count:0};
  const status=mode==='clean'?'CLEAN_PASS':'RAW_IMPORTED_WITH_WARNINGS';
  const row={id:sid,phase:'done',reviewTabId:7,tabId:3,documentId:'private-source-document',bytes,sha256:sha,selection,receiverJobId:jid,result:{mode,status,job_id:jid}};
  const local={status:'READY',session_id:sid,job_uuid:jid,source_glb_sha256:sha,receipt_sha256:'c'.repeat(64),maya_mode:mode,import_status:status,selected:{schema:'mesh-scout-review/v1',session_id:sid,engine:'webglripper-1.3.2',...selection}};
  const sender={id,url:`chrome-extension://${id}/review.html?session=${sid}`,frameId:0,documentId:'review-document',tab:{id:7,incognito:false}};
  const calls=[];
  const controller=createP04ForgeController({chrome:{runtime:{id}},store:{get:async()=>row},transport:async(operation,wire)=>{calls.push({operation,wire});return operation==='status'?structuredClone(local):{...structuredClone(local),status:'RUNNING'};}});
  return {row,local,sender,calls,controller};
}
test('explicit extension Inspect sends only locally bound UUID/source/receipt SHA; no paths',async()=>{
  for(const mode of ['clean','raw_preserve']){
    const f=await fixture(mode);
    const reply=await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},f.sender);
    assert.equal(reply.ok,true);assert.equal(reply.result.status,'RUNNING');
    assert.deepEqual(f.calls.map(x=>x.operation),['status','inspect']);
    assert.deepEqual(Object.keys(f.calls[1].wire).sort(),['job_uuid','receipt_sha256','session_id','source_glb_sha256']);
    assert.equal(f.calls[1].wire.receipt_sha256,f.local.receipt_sha256);
  }
});
test('website MAIN, content, wrong extension, tab/frame/document and arbitrary query cannot dispatch',async()=>{
  for(const change of [{url:'https://site.invalid/review.html'}, {id:'b'.repeat(32)}, {tab:{id:9}}, {frameId:1}, {documentId:undefined}, {url:`chrome-extension://${id}/review.html?session=${sid}&command=repair`}]){
    const f=await fixture(),reply=await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},{...f.sender,...change});
    assert.equal(reply.ok,false);assert.equal(f.calls.length,0);
  }
});
test('queued/unknown/held/contradictory terminal and missing private binding HOLD before local I/O',async()=>{
  for(const change of [{phase:'importing'},{phase:'unconfirmed'},{phase:'held'},{receiverJobId:undefined},{documentId:undefined},{result:{mode:'raw_preserve',status:'CLEAN_PASS',job_id:jid}}]){
    const f=await fixture();Object.assign(f.row,change);
    const reply=await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},f.sender);
    assert.equal(reply.ok,false);assert.equal(f.calls.length,0);
  }
});
test('local receipt must match every bounded P03 selected field and exact import mode',async()=>{
  for(const mutate of [f=>f.local.selected.selected_names=['Substitute'], f=>f.local.selected.selected_indices=[9], f=>f.local.selected.triangles=10,f=>f.local.selected.session_id=jid,f=>f.local.source_glb_sha256='f'.repeat(64),f=>f.local.maya_mode='raw_preserve']){
    const f=await fixture();mutate(f);
    const reply=await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},f.sender);
    assert.equal(reply.ok,false);assert.deepEqual(f.calls.map(x=>x.operation),['status']);
  }
});
test('mutable staged bytes and arbitrary browser fields/repair command never dispatch',async()=>{
  const f=await fixture();f.row.bytes[0]=8;
  assert.equal((await f.controller.handle({type:'P04_FORGE_INSPECT',sessionId:sid},f.sender)).error,'HOLD_STAGED_SHA');
  assert.equal(f.calls.length,0);
  for(const message of [{type:'P04_FORGE_INSPECT',sessionId:sid,path:'C:/scene.mb'}, {type:'P04_FORGE_REPAIR',sessionId:sid}, {type:'P04_FORGE_INSPECT',sessionId:sid,profile:'PRESERVE_VERIFIED'}]){
    const g=await fixture();assert.equal((await g.controller.handle(message,g.sender)).error,'HOLD_WIRE');assert.equal(g.calls.length,0);
  }
});
test('status only reads; cancel requires explicit operation with bound receipt SHA',async()=>{
  const f=await fixture();
  assert.equal((await f.controller.handle({type:'P04_FORGE_STATUS',sessionId:sid},f.sender)).ok,true);
  assert.deepEqual(f.calls.map(x=>x.operation),['status']);
  f.calls.length=0;
  await f.controller.handle({type:'P04_FORGE_CANCEL',sessionId:sid},f.sender);
  assert.deepEqual(f.calls.map(x=>x.operation),['status','cancel']);
});

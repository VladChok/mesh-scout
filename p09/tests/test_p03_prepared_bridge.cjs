'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto');
const source=fs.readFileSync(require.resolve('../payload/extension/direct-bridge.js'),'utf8');
function fixture(features,receipt,offline=false,tamper={}){
 const requests=[],statuses=[],bytes=new Uint8Array([1,2,3]);
 const options={sessionId:crypto.randomUUID(),sha256:crypto.createHash('sha256').update(bytes).digest('hex'),mayaMode:'raw_preserve',assetName:'Owned',reviewProvenance:{schema:'mesh-scout-review/v1'}};
 const api=vm.runInNewContext(source+'\nDirectBridge;',{
  Uint8Array,Blob,AbortSignal,AbortController,TypeError,Error,Object,crypto:crypto.webcrypto,
  MeshSHA256:class{constructor(){this.h=crypto.createHash('sha256');}update(b){this.h.update(b);return this;}hex(){return this.h.digest('hex');}},
  chrome:{storage:{local:{get:async()=>({bridgeToken:'only-owned-fixture-key'})},session:{set:async v=>statuses.push(v.directStatus)}}},
  fetch:async(url,requestOptions)=>{requests.push({url,options:requestOptions});if(offline)throw TypeError('PRIVATE_ERROR');return {ok:true,status:200,json:async()=>{if(url.endsWith('/health'))return {features};if(url.includes('/jobs/')){receipt.job_id=url.split('/').at(-1);receipt.payload_sha256=options.sha256;receipt.review_provenance={session_id:options.sessionId};return Object.assign(receipt,tamper);}return {};}};}
 });return {api,requests,statuses,bytes,options};
}
test('old receiver cannot accept Raw; capability HOLD happens before uploads',async()=>{
 const f=fixture([],{}),r=await f.api.sendPrepared(7,f.bytes,f.options);assert.equal(r.raw_delivered,false);assert.equal(r.raw_status,'RAW_UNSUPPORTED_HOLD');assert.equal(f.requests.length,1);assert.match(f.requests[0].url,/health$/);assert.equal(f.api.busy(),false);
});
test('terminal receipt must bind exact job, payload SHA and private review session',async()=>{
 for(const tamper of [{job_id:crypto.randomUUID()},{payload_sha256:'0'.repeat(64)},{review_provenance:{session_id:crypto.randomUUID()}}]){
  const f=fixture(['review_provenance_v1','maya_raw_preserve_v1'],{status:'done',maya_mode:'raw_preserve',raw_status:'RAW_IMPORTED_WITH_WARNINGS',raw_delivered:true,rollback:{status:'NOT_REQUIRED'}},false,tamper);
  await assert.rejects(f.api.sendPrepared(7,f.bytes,f.options));assert.equal(f.statuses.at(-1).code,'TRANSFER_RESULT_UNCONFIRMED');assert.doesNotMatch(f.statuses.at(-1).text,/Raw импортирован/);
 }
});
test('prepared Raw sends exact bytes and explicit provenance only after health, keeps honest receipt',async()=>{
 const receipt={status:'done',maya_mode:'raw_preserve',raw_status:'RAW_IMPORTED_WITH_WARNINGS',raw_delivered:true,rollback:{status:'NOT_REQUIRED'}};
 const f=fixture(['review_provenance_v1','maya_raw_preserve_v1'],receipt);assert.equal(f.requests.length,0);
 assert.equal(await f.api.sendPrepared(7,f.bytes,f.options),receipt);
 const post=f.requests.find(x=>x.url.includes('/uploads/')&&x.options.method==='POST'),metadata=JSON.parse(post.options.body);
 assert.equal(metadata.maya_mode,'raw_preserve');assert.equal(metadata.clean_maya,undefined);assert.deepEqual(metadata.review_provenance,f.options.reviewProvenance);
 assert.deepEqual(f.requests.find(x=>x.options.method==='PUT').options.body,f.bytes);
 assert.equal(JSON.parse(f.requests.find(x=>x.url.includes('/commit/')).options.body).sha256,f.options.sha256);
 assert.match(f.statuses.at(-1).text,/Raw импортирован с предупреждениями/);assert.doesNotMatch(f.statuses.at(-1).text,/Clean.*завершён/);
});
test('SHA mismatch performs no HTTP; receiver offline produces safe unconfirmed status',async()=>{
 const f=fixture([],{},true);await assert.rejects(f.api.sendPrepared(7,f.bytes,{...f.options,sha256:'0'.repeat(64)}));assert.equal(f.requests.length,0);
 await assert.rejects(f.api.sendPrepared(7,f.bytes,f.options));assert.equal(f.requests.length,1);assert.equal(f.statuses.at(-1).code,'TRANSFER_RESULT_UNCONFIRMED');assert.doesNotMatch(f.statuses.at(-1).text,/PRIVATE_ERROR/);
});

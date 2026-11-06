'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto');
const {createP03ReviewController}=require('./review-controller.js');
const J='10000000-0000-4000-8000-000000000001',S='20000000-0000-4000-8000-000000000002';
const bytes=Uint8Array.from([1,2,3,4]),SHA=crypto.createHash('sha256').update(bytes).digest('hex');
const expected={jobId:J,sessionId:S,sha256:SHA,mode:'clean'};
function proof(overrides={}){return {proofschema:'mesh-scout-prequeue-rejection/v1',status:'error',result:'REJECTED',
  failure_stage:'payload_validation',import_outcome:'REJECTED_BEFORE_QUEUE',scene_import_started:false,
  no_scene_changes:true,no_scene_changes_scope:'this_job',clean_delivered:false,raw_delivered:false,
  job_id:J,payload_sha256:SHA,review_provenance:{session_id:S},requested_mode:'clean',error_code:'PAYLOAD_IMAGE_LIMIT',...overrides};}
function transport(reply=proof(),options={}){
  const calls=[],states=[];let assigned=false;
  const chrome={storage:{local:{get:async()=>({bridgeToken:'QA_ONLY_NOT_A_REAL_TOKEN_1234567890'})},session:{set:async x=>states.push(x.directStatus)}}};
  const fetch=async(url,init)=>{
    calls.push({path:new URL(url).pathname,method:init.method});const path=new URL(url).pathname;
    if(path==='/v1/health')return {ok:true,status:200,json:async()=>({features:['review_provenance_v1','maya_raw_preserve_v1']})};
    assert.equal(assigned,true,'job binding must persist before upload');
    if(path.startsWith('/v1/commit/')){if(options.network)throw new TypeError('fixture connection lost');return {ok:options.http!==400,status:options.http||200,json:async()=>options.poll?{job_id:J}:reply};}
    if(path.startsWith('/v1/jobs/'))return {ok:true,status:200,json:async()=>reply};
    return {ok:true,status:201,json:async()=>({job_id:J})};
  };
  const context={chrome,fetch,crypto:{randomUUID:()=>J},Uint8Array,Uint32Array,Blob,AbortController,AbortSignal,URL,TextEncoder,TextDecoder,setTimeout,clearTimeout,TypeError,Error};
  vm.createContext(context);vm.runInContext(fs.readFileSync(__dirname+'/sha256.js','utf8'),context);
  const bridge=vm.runInContext(fs.readFileSync(__dirname+'/direct-bridge.js','utf8')+'\nDirectBridge;',context);
  return {bridge,calls,states,send:()=>bridge.sendPrepared(7,bytes,{sessionId:S,sha256:SHA,mayaMode:'clean',assetName:'QA',reviewProvenance:{session_id:S},onJobAssigned:async id=>{assert.equal(id,J);assigned=true;}})};
}
test('commit typed refusal is returned without poll, raw error rendering, cancel or retry',async()=>{
  const f=transport({...proof(),error:'PRIVATE_FIXTURE_URL_MUST_NOT_RENDER'}),r=await f.send();
  assert.equal(r.import_outcome,'REJECTED_BEFORE_QUEUE');assert.equal(f.bridge.busy(),false);
  assert.equal(f.calls.filter(c=>c.path.includes('/commit/')).length,1);assert.equal(f.calls.some(c=>/jobs|cancel/.test(c.path)),false);
  assert.match(f.states.at(-1).text,/Импорт не запускался/);assert.doesNotMatch(f.states.at(-1).text,/PRIVATE_FIXTURE/);
  assert.equal(f.states.at(-1).error,true);assert.equal(r.rollback,undefined);
});
test('strict receipt rejects each binding/proof drift, including invented rollback',()=>{
  const f=transport();assert.equal(f.bridge.isPrequeueRejection(proof(),expected),true);
  for(const change of [{job_id:S},{payload_sha256:'0'.repeat(64)},{review_provenance:{session_id:J}},
    {requested_mode:'raw_preserve'},{scene_import_started:true},{no_scene_changes:false},{no_scene_changes_scope:'global'},
    {clean_delivered:true},{raw_delivered:true},{failure_stage:'import'},{status:'done'},{result:'PASS'},
    {import_outcome:'UNKNOWN'},{proofschema:'future'},{error_code:'UNKNOWN'},{rollback:{status:'PASS'}}])
    assert.equal(f.bridge.isPrequeueRejection(proof(change),expected),false,JSON.stringify(change));
  assert.equal(f.bridge.isPrequeueRejection(proof(),{...expected,sessionId:undefined}),false);
});
test('network loss, legacy HTTP400 and foreign proof stay unconfirmed, never retry',async()=>{
  for(const [receipt,opt] of [[proof(),{network:true}],[{error:'Image dimension/memory limit'},{http:400}],[proof({job_id:S}),{}]]){
    const f=transport(receipt,opt);await assert.rejects(f.send());assert.equal(f.states.at(-1).code,'TRANSFER_RESULT_UNCONFIRMED');
    assert.equal(f.calls.filter(c=>c.path.includes('/commit/')).length,1);assert.equal(f.calls.some(c=>c.path.includes('/cancel/')),false);
  }
});
test('same typed receipt from jobs polling is strictly classified',async()=>{
  const f=transport(proof(),{poll:true});assert.equal((await f.send()).import_outcome,'REJECTED_BEFORE_QUEUE');
  assert.equal(f.calls.filter(c=>c.path.includes('/jobs/')).length,1);
});
function controllerFixture(receipt){
  const rows=new Map([[S,{id:S,phase:'staged',expires:10000,bytes,sha256:SHA,attempts:[],tabId:7,reviewTabId:90,documentId:'doc',selection:{}}]]);
  const events=[];const store={get:async id=>structuredClone(rows.get(id)),all:async()=>structuredClone([...rows.values()]),
    change:async(id,fn)=>fn(structuredClone(rows.get(id)),{put:x=>rows.set(x.id,structuredClone(x))},{}),clearChunks:()=>events.push('chunksCleared')};
  const chrome={runtime:{id:'qa',getURL:p=>'chrome-extension://qa/'+p},tabs:{sendMessage:async(id,m)=>({ok:true,sessionId:m.sessionId})}};
  const underlying=transport().bridge;
  const bridge={busy:()=>false,isPrequeueRejection:underlying.isPrequeueRejection,formatReceipt:underlying.formatReceipt,
    sendPrepared:async(t,b,o)=>{events.push('send');await o.onJobAssigned(J);return receipt;},cancelPrepared:async()=>{events.push('receiverCancel');return {confirmed:false};}};
  const api=createP03ReviewController({store,chrome,bridge,now:()=>1000});
  const sender={id:'qa',url:'chrome-extension://qa/review.html'};
  return {rows,events,api,sender,chrome,confirm:mode=>api.handle({type:'P03_REVIEW_CONFIRM',sessionId:S,sha256:SHA,mode,rawAcknowledged:true},sender)};
}
const flush=()=>new Promise(r=>setImmediate(r));
test('future refusal is held with exact proof; Clean/Raw replay denied; explicit close has no Receiver call',async()=>{
  const f=controllerFixture(proof());assert.equal((await f.confirm('clean')).ok,true);await flush();
  assert.equal(f.rows.get(S).phase,'held');assert.equal(f.rows.get(S).result.rejected_before_queue,true);
  assert.equal((await f.confirm('clean')).ok,false);assert.equal((await f.confirm('raw_preserve')).error,'REVIEW_REJECTED_SOURCE');
  assert.deepEqual(f.events,['send']);
  assert.equal((await f.api.handle({type:'P03_REVIEW_CANCEL',sessionId:S},f.sender)).ok,true);
  assert.equal(f.rows.get(S).phase,'cancelled');assert.equal(f.events.includes('receiverCancel'),false);
});
test('malformed proof cannot use rollback PASS or claimed Clean success to downgrade unknown',async()=>{
  for(const r of [proof({job_id:S,rollback:{status:'PASS'}}),proof({payload_sha256:'0'.repeat(64),status:'done',clean_status:'CLEAN_PASS',clean_delivered:true,rollback:{status:'NOT_REQUIRED'}})]){
    const f=controllerFixture(r);await f.confirm('clean');await flush();assert.equal(f.rows.get(S).phase,'unconfirmed');
    assert.equal(f.rows.get(S).expires,Number.MAX_SAFE_INTEGER);assert.equal(f.rows.get(S).result.rejected_before_queue,undefined);
  }
});
test('old unconfirmed row is never reconciled or retried by this candidate',async()=>{
  const f=controllerFixture(proof());f.rows.set(S,{...f.rows.get(S),phase:'unconfirmed',receiverJobId:J,expires:Number.MAX_SAFE_INTEGER});
  const before=structuredClone(f.rows.get(S));assert.equal((await f.confirm('clean')).ok,false);
  assert.deepEqual(f.rows.get(S),before);assert.deepEqual(f.events,[]);
});
test('rejection racing a delayed document probe is rechecked at atomic claim, no Raw retry',async()=>{
  const f=controllerFixture(proof());let resume,entered;
  const enteredPromise=new Promise(resolve=>entered=resolve);
  f.chrome.tabs.sendMessage=async()=>{entered();return new Promise(resolve=>resume=()=>resolve({ok:true,sessionId:S}));};
  const confirming=f.confirm('raw_preserve');await enteredPromise;
  const rejected={...f.rows.get(S),phase:'held',attempts:['clean'],receiverJobId:J,result:{rejected_before_queue:true}};
  f.rows.set(S,rejected);resume();assert.equal((await confirming).error,'REVIEW_REJECTED_SOURCE');
  assert.deepEqual(f.rows.get(S),rejected);assert.deepEqual(f.events,[]);
});
test('UI disables both modes for confirmed prequeue rejection; close remains available',async()=>{
  const elements=new Map();for(const id of ['review-status','review-counts','review-names','review-sha','review-clean','review-raw','review-raw-ack','review-name','review-result','review-cancel'])elements.set(id,{textContent:id==='review-cancel'?'Отменить':'',disabled:false,checked:true});
  const row={phase:'held',sha256:SHA,attempts:['clean'],result:{rejected_before_queue:true,text:'fixture reason'}};
  const messages=[];const chrome={runtime:{sendMessage:async m=>{messages.push(m);return {ok:true,result:row};}}};
  vm.runInNewContext(fs.readFileSync(__dirname+'/review-ui.js','utf8'),{document:{getElementById:id=>elements.get(id)},URLSearchParams,location:{search:'?session='+S},chrome,setInterval:()=>{}});
  await flush();assert.equal(elements.get('review-clean').disabled,true);assert.equal(elements.get('review-raw').disabled,true);
  assert.equal(elements.get('review-cancel').disabled,false);assert.match(elements.get('review-cancel').textContent,/Закрыть/);
  assert.equal(messages.some(x=>x.type==='P03_REVIEW_CONFIRM'),false);
});

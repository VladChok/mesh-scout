'use strict';
// Actual composed core/machine and NEW legacy retirement branch. Synthetic prepared-verifier seam and
// copy-on-write store; no Chrome, actual network, owner graph or DCC claim.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),nc=require('node:crypto');
const F=require('../../p033-completion/review/tests/compat-fixture.cjs');
const E=path.resolve(__dirname,'../../p033-completion/integration/extension');
const {createP031Recovery}=require(path.join(E,'recovery-core.js'));
const {createP032MachineRecovery}=require(path.join(E,'recovery-machine.js'));
const {createP033ReviewRetirement}=require(path.resolve(__dirname,'../extension/review-retirement.js'));
const T='1b1555f2-95d5-4916-b56f-f2b1f83145bd',J='f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235',A=T+'~retirement';
const canonical=p031RecoveryCanonical,digest=b=>nc.createHash('sha256').update(b).digest('hex');
const mac=(domain,v)=>nc.createHmac('sha256',F.KEY).update(domain+'\n'+canonical(v)).digest('hex');
const rows=F.rows;
function writer(s){const st=s.stores[1];return {put(v){const n=st.values.findIndex(x=>x.id===v.id);if(n<0)st.values.push(structuredClone(v));else st.values[n]=structuredClone(v);st.values.sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);st.keys=st.values.map(x=>x.id);},add(v){assert.ok(!st.values.some(x=>x.id===v.id));this.put(v);},delete(id){st.values=st.values.filter(x=>x.id!==id);st.keys=st.values.map(x=>x.id);}};}
async function fixture(){
 const f=await F.fixture(),state=f.state,bytes=Uint8Array.from([10,20,30,40]);
 const target={id:T,phase:'unconfirmed',receiverJobId:J,attempts:['clean'],expires:Number.MAX_SAFE_INTEGER,size:bytes.length,code:'REVIEW_IMPORT_UNCONFIRMED',bytes:undefined,sha256:digest(bytes)};
 writer(state).put(target);f.changeM(v=>({...v,data:{...v.data,hasWork:true,workIds:[T],workEpoch:1}}));
 f.runtime.set('recovery-machine.js',fs.readFileSync(path.join(E,'recovery-machine.js')));
 for(const [n,b] of f.runtime)f.manifest.extensionFiles[n]=digest(b);
 let status={},policy,commits=0,witnesses=0,mutatorHook,witnessHook;
 const store={snapshot:async()=>structuredClone(state),configureRecovery:p=>{policy=p;},
  async atomic(fn){const next=structuredClone(state),access={snapshot:next,write:async fn=>fn(writer(next),{delete(){}}),reread:async()=>structuredClone(next)};
   const answer=await fn(access);state.stores=next.stores;commits++;return answer;}};
 const chrome={runtime:{id:F.ID,getURL:n=>'chrome-extension://'+F.ID+'/'+n,getContexts:async()=>[{documentId:'reviewer-doc',tabId:77,frameId:0,incognito:false}]},storage:{local:{get:async()=>({bridgeToken:F.KEY})},session:{get:async()=>structuredClone(status)}}};
 const fetcher=async(url,opt)=>{
  if(url.startsWith('chrome-extension://'+F.ID+'/')){const n=url.split('/').at(-1);return new Response(n==='recovery-machine-cohort.json'?JSON.stringify(f.manifest):f.runtime.get(n));}
  assert.equal(url,'http://127.0.0.1:17556/v1/recovery/idle-witness');witnesses++;if(witnessHook)await witnessHook(witnesses);
  const c=JSON.parse(opt.body),payload={...c,format:'mesh-scout-machine-idle/v1',observedAt:F.NOW,pid:42,processCreated:'134067744000000000',listenerOwnerPid:42,port:17556,origin:chrome.runtime.getURL('').slice(0,-1),instance:F.UUID,generation:1,activityEpoch:0,uploads:0,queue:0,ready:0,activeJobs:0,busy:false,pending:false,timer:true,threadAlive:true};
  return new Response(JSON.stringify({payload,mac:mac('mesh-scout-machine-idle/v1',payload)}));
 };
 const core=createP031Recovery({store,chrome,bridge:{busy:()=>false},captureIdle:()=>true,fetcher,clock:()=>F.NOW});
 const diagnostics={pins:f.P,verify:async(s,k,h)=>{assert.equal(await F.codec.hash(s),await F.codec.hash(f.prepared));assert.equal(k,F.KEY);return {state:'prepared',integrity:'VERIFIED',hasNewWork:false};}};
 const machine=createP032MachineRecovery({store,chrome,diagnostics,recovery:core,fetcher,clock:()=>F.NOW});core.attachMachine(machine);
 const retirement=createP033ReviewRetirement({store,chrome,recovery:core,machine,fetcher,clock:()=>F.NOW});core.attachRetirement(retirement);
 const message={type:'P033_REVIEW_RETIRE_ONCE',gesture:true,confirmed:true,quiescenceAcknowledged:true,expectedPayloadRepresentation:'LEGACY_UNDEFINED',acknowledgeMissingPayload:true,ownerTabId:77};
 const sender={id:F.ID,url:chrome.runtime.getURL('recovery.html'),documentId:'reviewer-doc',tab:{id:77},frameId:0};
 const hashes=new Map(await Promise.all(rows(state).map(async r=>[r.id,await F.codec.hash(r)])));
 async function create(id){return core.gate('review',()=>store.atomic(async access=>{const v=await policy.classify(access.snapshot);if(v.hold)throw Error('REVIEW_RECOVERY_HOLD');if(mutatorHook)await mutatorHook();await policy.recordNewWork(access,id);await access.write(s=>s.add({id,phase:'arming',expires:F.NOW+60000}));}));}
 return {core,machine,retirement,state,store,create,run:()=>retirement.handle(message,sender),setStatus:v=>{status=v;},setHook:v=>{mutatorHook=v;},setWitnessHook:v=>{witnessHook=v;},get commits(){return commits;},get witnesses(){return witnesses;},grant:()=>rows(state).find(v=>v.id===A),hashes};
}
test('composed legacy active history blocks unresolved target, then validates retirement projection',async()=>{
 const f=await fixture();assert.equal((await f.core.classify(f.state)).hold,false);
 assert.equal((await f.run()).ok,true);const p=await f.core.classify(f.state);
 assert.equal(p.hold,false);assert.ok(p.retained.has(T)&&p.retained.has(A)&&p.retained.has(F.TARGET));
 for(const [id,h]of f.hashes)assert.equal(await F.codec.hash(rows(f.state).find(v=>v.id===id)),h);
 assert.equal(f.witnesses,2);
});
test('pure drift observation writes nothing; operational gate latches and survives cold absence',async()=>{
 const f=await fixture();assert.equal((await f.run()).ok,true);const before=f.commits;
 f.setStatus({directStatus:{code:'OTHER_ERROR'}});const p=await f.core.classify(f.state);
 assert.equal(p.hold,true);assert.ok(p.observedRetirementDrift);assert.equal(f.commits,before);
 await assert.rejects(()=>f.core.gate('review',()=>assert.fail('must not enter')),/HOLD/);
 assert.equal(f.grant().data.state,'held_after_active_drift');f.setStatus({});
 assert.equal((await f.core.classify(f.state)).hold,true);assert.equal(f.witnesses,2);
});
test('first work accounts retirement and existing machine atomically; later ordinary status is allowed',async()=>{
 const f=await fixture();assert.equal((await f.run()).ok,true);const old=rows(f.state).find(r=>r.id===F.M).data.workEpoch;
 await f.create(F.UUID);assert.equal(f.grant().data.hasWork,true);assert.equal(f.grant().data.payloadRepresentation,'LEGACY_UNDEFINED');assert.equal(f.grant().data.payloadBytesVerified,false);assert.equal(f.grant().data.ownerAcknowledgedMissingPayload,true);
 const m=rows(f.state).find(r=>r.id===F.M);assert.equal(m.data.workEpoch,old+1);assert.deepEqual(m.data.workIds,[F.UUID]);
 assert.ok(rows(f.state).some(r=>r.id===F.UUID));assert.equal(await F.codec.hash(rows(f.state).find(r=>r.id===T)),f.hashes.get(T));
 f.setStatus({directStatus:{code:'NEW_WORK_STATUS'}});assert.equal((await f.core.classify(f.state)).hold,false);
});
test('drift between store classify and accounting aborts new work and durably latches after transaction',async()=>{
 const f=await fixture();assert.equal((await f.run()).ok,true);f.setHook(async()=>f.setStatus({directStatus:{code:'RACE'}}));
 await assert.rejects(()=>f.create(F.UUID),/HOLD/);assert.ok(!rows(f.state).some(r=>r.id===F.UUID));
 assert.equal(f.grant().data.state,'held_after_active_drift');f.setStatus({});assert.equal((await f.core.classify(f.state)).hold,true);
 assert.equal(f.grant().data.hasWork,false);
});

test('legacy whole-row CAS rejects SHA and size metadata changes after first witness',async()=>{
 for(const key of ['sha256','size']){const f=await fixture();f.setWitnessHook(async n=>{if(n===1){const row=rows(f.state).find(r=>r.id===T);if(key==='sha256')row.sha256='a'.repeat(64);else row.size++;}});const answer=await f.run();assert.equal(answer.ok,false);assert.equal(f.witnesses,1);assert.equal(f.grant().data.state,'requesting');assert.equal((await f.core.classify(f.state)).hold,true);const calls=f.witnesses;assert.equal((await f.run()).ok,false);assert.equal(f.witnesses,calls);}
});

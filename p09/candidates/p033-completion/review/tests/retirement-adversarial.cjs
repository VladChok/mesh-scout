'use strict';
// Independent module-level tests. Synthetic key/state and mocked HTTP only.
// Run only after parent freezes the concrete retirement candidate.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),nodeCrypto=require('node:crypto');
Object.defineProperty(globalThis,'crypto',{value:nodeCrypto.webcrypto,configurable:true});
const ROOT=path.resolve(__dirname,'../..'),EXT=path.join(ROOT,'integration/extension');
globalThis.createP031StateCodec=require(path.join(ROOT,'compat/deps/recovery-codec.js')).createP031StateCodec;
globalThis.p031RecoveryCanonical=require(path.join(ROOT,'compat/deps/recovery-core.js')).p031RecoveryCanonical;
const {createP033ReviewRetirement}=require(path.join(EXT,'review-retirement.js'));
const {createP032MachineRecovery}=require(path.join(ROOT,'compat/recovery-machine.js'));
const codec=createP031StateCodec(),canonical=p031RecoveryCanonical;
const TARGET='1b1555f2-95d5-4916-b56f-f2b1f83145bd',JOB='f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235',AUDIT=TARGET+'~retirement';
const HIST='fc90f416-1e6f-4eb9-a528-48b7774ccc6f',M=HIST+'~recovery~machine',EXTID='phnlbpccdjaoiekeaideeabkmfjpmlmi';
const KEY='independent-retirement-fixture-key-0000000000000000',NOW=1794000000000;
const digest=x=>nodeCrypto.createHash('sha256').update(x).digest('hex');
const hmac=(domain,value)=>nodeCrypto.createHmac('sha256',KEY).update(domain+'\n'+canonical(value)).digest('hex');
const rows=s=>s.stores.find(v=>v.name==='sessions').values;
function snapshot(values){const all=[...values].sort((a,b)=>a.id.localeCompare(b.id));return {version:1,stores:[
  {name:'chunks',keyPath:['sessionId','index'],autoIncrement:false,indexes:[],keys:[],values:[]},
  {name:'sessions',keyPath:'id',autoIncrement:false,indexes:[],keys:all.map(v=>v.id),values:all}]};}
function sessionStore(s){const st=s.stores.find(v=>v.name==='sessions');return {
  add(v){assert.ok(!st.values.some(x=>x.id===v.id),'duplicate fixture ID');this.put(v);},
  put(v){st.values=st.values.filter(x=>x.id!==v.id);st.values.push(structuredClone(v));st.values.sort((a,b)=>a.id.localeCompare(b.id));st.keys=st.values.map(x=>x.id);}
};}
async function fixture(){
  const bytes=Uint8Array.from([1,4,9,16,25,36]),original={id:TARGET,phase:'unconfirmed',receiverJobId:JOB,attempts:['clean'],expires:Number.MAX_SAFE_INTEGER,bytes,sha256:digest(bytes)};
  const oldRows=[{id:HIST,phase:'archived_unresolved',kind:'fixture_old_tomb'},
    ...['control','evidence','archive'].map(kind=>({id:HIST+'~recovery~'+kind,phase:'recovery_meta',kind:'fixture_'+kind})),
    {id:M,phase:'recovery_meta',kind:'fixture_old_machine',data:{state:'active',hasWork:true,workIds:[TARGET]}}];
  let state=snapshot([...oldRows,original]),status={},idle=true,owner=true;
  const calls={atomicCommits:0,witness:0,owner:0,readSnapshots:0},fault={first:false,second:false,afterFirst:null,secondReceiver:false};
  const originalHash=await codec.hash(original),oldHashes=await Promise.all(oldRows.map(v=>codec.hash(v)));
  const store={
    async snapshot(){calls.readSnapshots++;return structuredClone(state);},
    async atomic(fn){const next=structuredClone(state),access={snapshot:next,write:async action=>action(sessionStore(next)),reread:async()=>structuredClone(next)};
      const result=await fn(access);state=next;calls.atomicCommits++;return result;}
  };
  const chrome={runtime:{id:EXTID,getURL:x=>'chrome-extension://'+EXTID+'/'+x},storage:{local:{get:async()=>({bridgeToken:KEY})},session:{get:async()=>structuredClone(status)}}};
  const recovery={
    async ownerAuthority(){calls.owner++;if(!owner)throw Error('RETIREMENT_OWNER_HOLD');},
    assertIdle(){if(!idle)throw Error('RETIREMENT_LOCAL_BUSY_HOLD');},
    exclusive:fn=>fn(),
    // Deliberate module seam: real old history verification is separately tested.
    async classify(s){return {hold:false,retained:new Set(oldRows.map(v=>v.id)),rows:rows(s),control:rows(s).find(v=>v.id===M)};}
  };
  const verifier=createP032MachineRecovery({store,chrome,diagnostics:{pins:{}},recovery:{},fetcher:()=>{throw Error('UNEXPECTED_FETCH');},clock:()=>NOW});
  const manifest={sha:'a'.repeat(64),receiverPins:{'mesh_scout_maya.py':'1'.repeat(64),'mesh_scout_receiver.py':'2'.repeat(64),'mesh_scout_recovery.py':'3'.repeat(64)}};
  const machine={...verifier,cohort:async()=>manifest};
  const fetcher=async(url,options)=>{
    assert.equal(url,'http://127.0.0.1:17556/v1/recovery/idle-witness','mock boundary only; no actual HTTP');
    calls.witness++;const c=JSON.parse(options.body);
    if(calls.witness===1&&fault.first||calls.witness===2&&fault.second)throw Error('SYNTHETIC_TRANSPORT_FAILURE');
    if(calls.witness===1&&fault.afterFirst)await fault.afterFirst();
    const pid=calls.witness===2&&fault.secondReceiver?43:42;
    const payload={...c,format:'mesh-scout-machine-idle/v1',observedAt:NOW,pid,processCreated:'134067744000000000',listenerOwnerPid:pid,port:17556,
      origin:'chrome-extension://'+EXTID,instance:'12345678-1234-4234-8234-123456789abc',generation:1,activityEpoch:0,uploads:0,queue:0,ready:0,activeJobs:0,busy:false,pending:false,timer:true,threadAlive:true};
    return new Response(JSON.stringify({payload,mac:hmac('mesh-scout-machine-idle/v1',payload)}),{status:200});
  };
  const api=createP033ReviewRetirement({store,chrome,recovery,machine,fetcher,clock:()=>NOW});
  const message={type:'P033_REVIEW_RETIRE_ONCE',gesture:true,confirmed:true,quiescenceAcknowledged:true,ownerTabId:77};
  const sender={id:EXTID,url:'chrome-extension://'+EXTID+'/recovery.html',documentId:'synthetic-document',tab:{id:77},frameId:0};
  async function unchanged(){assert.equal(await codec.hash(rows(state).find(v=>v.id===TARGET)),originalHash);for(let i=0;i<oldRows.length;i++)assert.equal(await codec.hash(rows(state).find(v=>v.id===oldRows[i].id)),oldHashes[i]);}
  return {api,message,sender,calls,fault,store,unchanged,originalHash,get state(){return state;},setOwner:v=>{owner=v;},setIdle:v=>{idle=v;},setStatus:v=>{status=v;},
    inject:v=>sessionStore(state).put(v),grant:()=>rows(state).find(v=>v.id===AUDIT),run:()=>api.handle(message,sender)};
}

test('no grant never projects a protected target, inspect is read-only',async()=>{
  const f=await fixture(),before=await codec.hash(f.state),p=await f.api.inspect(f.state);
  assert.equal(p.active,false);assert.ok(rows(p.snapshot).some(v=>v.id===TARGET));
  assert.equal(await codec.hash(f.state),before);assert.equal(f.calls.atomicCommits,0);assert.equal(f.calls.witness,0);
});
test('missing owner confirmation or local idle cannot create intent or request witness',async()=>{
  for(const change of [f=>f.setOwner(false),f=>{f.message.confirmed=false;},f=>{f.message.quiescenceAcknowledged=false;},f=>f.setIdle(false)]){
    const f=await fixture(),before=await codec.hash(f.state);change(f);assert.equal((await f.run()).ok,false);
    assert.equal(await codec.hash(f.state),before);assert.equal(f.calls.witness,0);await f.unchanged();
  }
});
test('one active grant preserves original bytes and old history; projects only exact target/audit',async()=>{
  const f=await fixture(),answer=await f.run();assert.equal(answer.ok,true);assert.equal(answer.result.state,'active');
  assert.equal(f.calls.witness,2);await f.unchanged();assert.equal(f.grant().data.rowSHA,f.originalHash);
  const before=await codec.hash(f.state),commits=f.calls.atomicCommits,p=await f.api.inspect(f.state);
  assert.equal(p.hold,false);assert.equal(p.active,true);assert.deepEqual([...p.retained].sort(),[AUDIT,TARGET].sort());
  assert.equal(rows(p.snapshot).length,5);assert.ok(!rows(p.snapshot).some(v=>v.id===TARGET||v.id===AUDIT));
  assert.equal(await codec.hash(f.state),before);assert.equal(f.calls.atomicCommits,commits);assert.equal(f.calls.witness,2);
});
test('single-use active or interrupted attempt cannot request another witness',async()=>{
  for(const failure of [null,'first','second']){
    const f=await fixture();if(failure)f.fault[failure]=true;await f.run();const before=await codec.hash(f.state),calls=f.calls.witness;
    const again=await f.run();assert.equal(again.ok,false);assert.equal(f.calls.witness,calls);assert.equal(await codec.hash(f.state),before);await f.unchanged();
    if(failure){const p=await f.api.inspect(f.state);assert.equal(p.hold,true);assert.equal(p.active,false);assert.ok(rows(p.snapshot).some(v=>v.id===TARGET));}
  }
});
test('foreign writer after initial intent fails whole-state CAS without projection or replay',async()=>{
  const f=await fixture();f.fault.afterFirst=async()=>f.inject({id:'foreign-row',phase:'unconfirmed',expires:Number.MAX_SAFE_INTEGER});
  assert.equal((await f.run()).ok,false);assert.equal(f.calls.witness,1);await f.unchanged();
  assert.equal((await f.api.inspect(f.state)).hold,true);assert.notEqual(f.grant().data.state,'active');
});
test('two signed witnesses from different receivers cannot activate a grant',async()=>{
  const f=await fixture();f.fault.secondReceiver=true;assert.equal((await f.run()).ok,false);assert.equal(f.calls.witness,2);
  assert.notEqual(f.grant().data.state,'active');assert.equal((await f.api.inspect(f.state)).hold,true);await f.unchanged();
});
test('invalid active grant or changed original row never receives a trusted projection',async()=>{
  const f=await fixture();assert.equal((await f.run()).ok,true);const grant=structuredClone(f.grant());grant.mac='0'.repeat(64);f.inject(grant);
  let p=await f.api.inspect(f.state);assert.equal(p.hold,true);assert.equal(p.active,false);assert.ok(rows(p.snapshot).some(v=>v.id===TARGET));
  const g=await fixture();assert.equal((await g.run()).ok,true);const row=structuredClone(rows(g.state).find(v=>v.id===TARGET));row.bytes[0]^=1;g.inject(row);
  p=await g.api.inspect(g.state);assert.equal(p.hold,true);assert.equal(p.active,false);assert.ok(rows(p.snapshot).some(v=>v.id===TARGET));
});

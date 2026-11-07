'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),nc=require('node:crypto'),vm=require('node:vm');
const DEP=path.join(__dirname,'test-deps'),EXT=path.join(__dirname,'extension');
Object.defineProperty(globalThis,'crypto',{value:nc.webcrypto,configurable:true});
globalThis.createP031StateCodec=require(path.join(DEP,'recovery-codec.js')).createP031StateCodec;
const {createP031Recovery,p031RecoveryCanonical}=require(path.join(DEP,'recovery-core.js'));globalThis.p031RecoveryCanonical=p031RecoveryCanonical;
const {createP032MachineRecovery}=require(path.join(DEP,'recovery-machine.js'));
const {createP033ReviewRetirement}=require(path.join(EXT,'review-retirement.js'));
const {createP03ReviewController}=require(path.join(DEP,'legacy-review-controller.js'));
const codec=createP031StateCodec(),T='1b1555f2-95d5-4916-b56f-f2b1f83145bd',J='f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235',A=T+'~retirement',M='fc90f416-1e6f-4eb9-a528-48b7774ccc6f~recovery~machine';
const ID='phnlbpccdjaoiekeaideeabkmfjpmlmi',KEY='synthetic-legacy-undefined-pair-key-0000000000000000',NOW=1794000000000,UUID='11111111-1111-4111-8111-111111111111';
const hash=b=>nc.createHash('sha256').update(b).digest('hex'),mac=(domain,v)=>nc.createHmac('sha256',KEY).update(domain+'\n'+p031RecoveryCanonical(v)).digest('hex');
const rows=s=>s.stores[1].values;
function writer(state){return {put(v){const st=state.stores[1];st.values=st.values.filter(x=>x.id!==v.id);st.values.push(structuredClone(v));st.values.sort((a,b)=>a.id.localeCompare(b.id));st.keys=st.values.map(r=>r.id);},add(v){assert.ok(!rows(state).some(r=>r.id===v.id));this.put(v);}};}
function glb(){const doc={asset:{version:'2.0'},buffers:[{byteLength:4}],meshes:[{primitives:[{attributes:{POSITION:0},mode:4}]}]};let json=JSON.stringify(doc);json+=' '.repeat((4-json.length%4)%4);const bytes=new Uint8Array(12+8+json.length+8+4),v=new DataView(bytes.buffer);v.setUint32(0,0x46546c67,true);v.setUint32(4,2,true);v.setUint32(8,bytes.length,true);v.setUint32(12,json.length,true);v.setUint32(16,0x4e4f534a,true);bytes.set(new TextEncoder().encode(json),20);v.setUint32(20+json.length,4,true);v.setUint32(24+json.length,0x004e4942,true);return bytes;}
async function legacyRow(){
 assert.equal(hash(fs.readFileSync(path.join(DEP,'legacy-review-controller.js'))),'85cd1d494723657b7c17e60dc8d1174bcf83e32a9a23448359f6e0a647e32343');
 let row,parts=[],randomCount=0,sendCallbacks=0;
 const store={all:async()=>row?[structuredClone(row)]:[],get:async()=>structuredClone(row),create:async r=>{row=structuredClone(r);},change:async(id,fn)=>fn(structuredClone(row),{put:v=>{row=structuredClone(v);}},{add:v=>parts.push(v.bytes)}),parts:async()=>structuredClone(parts),clearChunks:()=>{parts=[];}};
 const chrome={runtime:{id:ID,getURL:n=>'chrome-extension://'+ID+'/'+n},tabs:{get:async()=>({id:9,url:'https://synthetic.invalid/cube'}),create:async()=>({id:10}),update:async()=>{},sendMessage:async()=>({ok:true,sessionId:T})}};
 const bridge={busy:()=>false,sendPrepared:async(tab,bytes,options)=>{sendCallbacks++;await options.onJobAssigned(J);throw Error('SYNTHETIC_NO_RECEIVER');},cancelPrepared:async()=>({confirmed:false})};
 const controller=createP03ReviewController({store,chrome,bridge,now:()=>NOW,random:()=>randomCount++?UUID:T});
 const popup={id:ID,url:chrome.runtime.getURL('popup.html'),tab:{id:77}},page={id:ID,tab:{id:9},frameId:0,documentId:'synthetic-doc'},review={id:ID,url:chrome.runtime.getURL('review.html'),tab:{id:10}};
 assert.equal((await controller.handle({type:'P03_REVIEW_START',tabId:9},popup)).ok,true);
 assert.equal((await controller.handle({type:'P03_REVIEW_BIND',sessionId:T},page)).ok,true);
 const bytes=glb();assert.equal((await controller.handle({type:'P03_REVIEW_CHUNK',sessionId:T,index:0,last:true,data:Buffer.from(bytes).toString('base64'),selection:{selected_indices:[0],selected_names:['Synthetic'],selected_count:1,triangles:1,texture_count:0}},page)).ok,true);
 assert.equal(row.phase,'staged');assert.equal(row.size,bytes.length);assert.equal(row.sha256,hash(bytes));
 assert.equal((await controller.handle({type:'P03_REVIEW_CONFIRM',sessionId:T,sha256:row.sha256,mode:'clean'},review)).ok,true);
 await new Promise(r=>setImmediate(r));assert.equal(row.phase,'unconfirmed');assert.equal(sendCallbacks,1);assert.equal(row.receiverJobId,J);
 const verifiedRow=structuredClone(row);await controller.invalidate(9);assert.equal(row.phase,'unconfirmed');assert.equal(Object.hasOwn(row,'bytes'),true);assert.equal(row.bytes,undefined);assert.equal(parts.length,0);
 assert.equal(row.code,'REVIEW_IMPORT_UNCONFIRMED');assert.equal(row.expires,Number.MAX_SAFE_INTEGER);assert.equal(row.size,bytes.length);
 return {undefinedRow:structuredClone(row),verifiedRow,originalBytes:bytes};
}
let legacyPromise;const historical=()=>legacyPromise??=legacyRow();
async function fixture(kind='undefined'){
 const old=await historical(),original=structuredClone(kind==='undefined'?old.undefinedRow:old.verifiedRow);
 let state={version:1,stores:[{name:'chunks',keyPath:['sessionId','index'],autoIncrement:false,indexes:[],keys:[],values:[]},{name:'sessions',keyPath:'id',autoIncrement:false,indexes:[],keys:[],values:[]}]};
 writer(state).put({id:M,phase:'recovery_meta',data:{state:'active',hasWork:true,workIds:[T]},fixture:'unchanged prior history'});writer(state).put(original);
 const calls={writes:0,witnesses:0,contexts:0},fault={};let localBusy=false,time=NOW,status={};
 const store={configureRecovery(){},snapshot:async()=>structuredClone(state),atomic:async fn=>{const next=structuredClone(state);const result=await fn({snapshot:next,write:async action=>action(writer(next)),reread:async()=>structuredClone(next)});state=next;calls.writes++;return result;}};
 const chrome={runtime:{id:ID,getURL:n=>'chrome-extension://'+ID+'/'+n,getContexts:async()=>{calls.contexts++;return [{documentId:'owner-doc',tabId:77,frameId:0,incognito:false}];}},storage:{local:{get:async()=>({bridgeToken:KEY})},session:{get:async()=>structuredClone(status)}}};
 const fetcher=async(url,options)=>{
  assert.equal(url,'http://127.0.0.1:17556/v1/recovery/idle-witness');calls.witnesses++;const c=JSON.parse(options.body);
  assert.equal(c.expires-c.created,15000);assert.equal(c.sessionId,T);assert.equal(c.jobId,J);assert.equal(c.backupSHA,c.rowSHA);assert.equal(c.preparedDBSHA,c.dbSHA);
  assert.ok(!Object.hasOwn(c,'payloadRepresentation')&&!Object.hasOwn(c,'payloadBytesVerified'));
  if(fault.reject===calls.witnesses)throw Error('SYNTHETIC_HTTP_FAILURE');
  if(fault.afterWitness)await fault.afterWitness(calls.witnesses);
  if(fault.expire)time=NOW+15001;
  const payload={...c,format:'mesh-scout-machine-idle/v1',observedAt:NOW,pid:42,processCreated:'134067744000000000',listenerOwnerPid:42,port:17556,origin:chrome.runtime.getURL('').slice(0,-1),instance:UUID,generation:1,activityEpoch:fault.epoch&&calls.witnesses===2?1:0,uploads:0,queue:0,ready:0,activeJobs:0,busy:false,pending:false,timer:true,threadAlive:true};
  return new Response(JSON.stringify({payload,mac:mac('mesh-scout-machine-idle/v1',payload)}));
 };
 const core=createP031Recovery({store,chrome,bridge:{busy:()=>localBusy},captureIdle:()=>true,fetcher:()=>assert.fail('unexpected core native call'),clock:()=>time});
 let api;
 const recovery={...core,classify:async snapshot=>{const overlay=api?await api.inspect(snapshot):{hold:false};return {hold:overlay.hold,retained:new Set([M,...overlay.retained||[]]),control:rows(snapshot).find(r=>r.id===M)};}};
 const verifier=createP032MachineRecovery({store,chrome,recovery:{},diagnostics:{pins:{}},clock:()=>time,fetcher:()=>assert.fail('unexpected machine fetch')});
 const manifest={sha:'a'.repeat(64),receiverPins:{'mesh_scout_maya.py':'1'.repeat(64),'mesh_scout_receiver.py':'2'.repeat(64),'mesh_scout_recovery.py':'3'.repeat(64)}};
 api=createP033ReviewRetirement({store,chrome,recovery,machine:{...verifier,cohort:async()=>manifest},fetcher,clock:()=>time});
 const message={type:'P033_REVIEW_RETIRE_ONCE',ownerTabId:77,gesture:true,confirmed:true,quiescenceAcknowledged:true,expectedPayloadRepresentation:kind==='undefined'?'LEGACY_UNDEFINED':'VERIFIED_BYTES',acknowledgeMissingPayload:kind==='undefined'},sender={id:ID,url:chrome.runtime.getURL('recovery.html'),documentId:'owner-doc',tab:{id:77},frameId:0};
 const initial=await codec.hash(state),oldM=await codec.hash(rows(state).find(r=>r.id===M)),oldRow=await codec.hash(original);
 return {api,calls,fault,message,sender,oldRow,oldM,initial,original,old,get state(){return state;},row:()=>rows(state).find(r=>r.id===T),grant:()=>rows(state).find(r=>r.id===A),run:()=>api.handle(message,sender),status:()=>api.readStatus({type:'P033_REVIEW_RETIRE_STATUS',ownerTabId:77},sender),busy:v=>{localBusy=v;},setStatus:v=>{status=v;},inject:v=>writer(state).put(v),resignGrant:()=>{const r=rows(state).find(r=>r.id===A);const {mac:_,...body}=r;r.mac=mac('mesh-scout-review-retirement/v1',body);}};
}
test('legacy fixture is produced by exact accepted stage/confirm-failure/cancel code',async()=>{const f=await historical();assert.ok(f.verifiedRow.bytes instanceof Uint8Array);assert.equal(f.undefinedRow.bytes,undefined);assert.equal(f.undefinedRow.sha256,hash(f.originalBytes));assert.equal(f.undefinedRow.size,f.originalBytes.length);});
test('typed hash distinguishes own undefined from absent; legacy ready proves no content hash',async()=>{const f=await fixture();const absent=structuredClone(f.row());delete absent.bytes;assert.notEqual(await codec.hash(absent),f.oldRow);const result=await f.status();assert.equal(result.result.reason,'READY_LEGACY_UNDEFINED');assert.equal(await codec.hash(f.state),f.initial);assert.equal(f.calls.writes,0);assert.equal(f.calls.witnesses,0);});
test('legacy success signs honest representation and preserves exact row/history with two witnesses',async()=>{const f=await fixture(),r=await f.run();assert.equal(r.ok,true,JSON.stringify(r));assert.equal(f.calls.witnesses,2);assert.equal(await codec.hash(f.row()),f.oldRow);assert.equal(await codec.hash(rows(f.state).find(r=>r.id===M)),f.oldM);assert.equal(f.row().bytes,undefined);const d=f.grant().data;assert.deepEqual([d.payloadRepresentation,d.payloadHashSource,d.payloadBytesVerified,d.ownerAcknowledgedMissingPayload],['LEGACY_UNDEFINED','DECLARED_ROW_METADATA',false,true]);assert.equal((await f.api.inspect(f.state)).hold,false);assert.equal((await f.status()).result.reason,'COMPLETED_LEGACY_UNDEFINED');assert.equal(f.api.permanent(T),true);});
test('verified-byte flow stays hash verified including older callers with both consent fields absent',async()=>{for(const older of [false,true]){const f=await fixture('bytes');if(older){delete f.message.expectedPayloadRepresentation;delete f.message.acknowledgeMissingPayload;}assert.equal((await f.run()).ok,true);const d=f.grant().data;assert.deepEqual([d.payloadRepresentation,d.payloadHashSource,d.payloadBytesVerified,d.ownerAcknowledgedMissingPayload],['VERIFIED_BYTES','RECOMPUTED_FROM_RETAINED_BYTES',true,false]);assert.equal(await codec.hash(f.row()),f.oldRow);}});
test('absent/null/empty/wrong type/corrupt bytes/bad metadata/foreign target or chunk stay HOLD before intent',async()=>{
 const cases=[r=>delete r.bytes,r=>r.bytes=null,r=>r.bytes=new Uint8Array(),r=>r.bytes=new ArrayBuffer(4),r=>r.bytes=new Uint8Array([1,2,3]),r=>r.sha256='bad',r=>r.phase='importing',r=>r.receiverJobId=UUID,r=>r.attempts=['raw_preserve'],r=>r.code='OTHER',r=>r.expires=1,r=>delete r.size,r=>r.size=0,r=>r.size=32*1024*1024+1];
 for(const change of cases){const f=await fixture();change(f.row());const before=await codec.hash(f.state);assert.equal((await f.run()).ok,false);assert.equal(f.calls.writes,0);assert.equal(f.calls.witnesses,0);assert.equal(await codec.hash(f.state),before);}
 for(const change of [f=>f.row().id=UUID,f=>f.state.stores[0].values.push({sessionId:T,index:0,bytes:new Uint8Array([1])}),f=>f.inject({id:UUID,phase:'unconfirmed'})]){const f=await fixture();change(f);assert.equal((await f.run()).ok,false);assert.equal(f.calls.writes,0);assert.equal(f.calls.witnesses,0);}
});
test('legacy missing consent and explicit undefined/partial/inherited acknowledgement reject before intent',async()=>{
 const changes=[m=>{delete m.expectedPayloadRepresentation;delete m.acknowledgeMissingPayload;},m=>delete m.acknowledgeMissingPayload,m=>m.acknowledgeMissingPayload=false,m=>m.acknowledgeMissingPayload=undefined,m=>m.expectedPayloadRepresentation=undefined,m=>{delete m.acknowledgeMissingPayload;Object.setPrototypeOf(m,{acknowledgeMissingPayload:true});},m=>m.confirmed=false];
 for(const change of changes){const f=await fixture();change(f.message);assert.equal((await f.run()).ok,false);assert.equal(f.calls.writes,0);assert.equal(f.calls.witnesses,0);}
});
test('consent representation cannot change between UI observation and intent in either direction',async()=>{
 for(const kind of ['undefined','bytes']){const f=await fixture(kind);await f.status();const replacement=kind==='undefined'?f.old.verifiedRow:f.old.undefinedRow;f.inject(replacement);assert.equal((await f.run()).ok,false);assert.equal(f.calls.writes,0);assert.equal(f.calls.witnesses,0);}
 const f=await fixture('bytes');delete f.message.expectedPayloadRepresentation;delete f.message.acknowledgeMissingPayload;f.inject(f.old.undefinedRow);assert.equal((await f.run()).ok,false);assert.equal(f.calls.writes,0);
});
test('signed representation missing/wrong/unacknowledged is rejected even with a recomputed synthetic HMAC',async()=>{
 for(const change of [d=>delete d.payloadRepresentation,d=>d.payloadRepresentation='VERIFIED_BYTES',d=>d.payloadHashSource='RECOMPUTED_FROM_RETAINED_BYTES',d=>d.payloadBytesVerified=true,d=>delete d.payloadBytesVerified,d=>d.ownerAcknowledgedMissingPayload=false]){const f=await fixture();assert.equal((await f.run()).ok,true);change(f.grant().data);f.resignGrant();const before=await codec.hash(f.state);assert.equal((await f.api.inspect(f.state)).hold,true);assert.equal(await codec.hash(f.state),before);}
});
test('whole-row CAS detects metadata/undefined changes after witness without rewriting original',async()=>{
 for(const change of [r=>delete r.bytes,r=>r.extra='other',r=>r.bytes=new Uint8Array([2])]){const f=await fixture();f.fault.afterWitness=async n=>{if(n===1)change(f.row());};assert.equal((await f.run()).ok,false);assert.equal(f.grant().data.state,'requesting');assert.equal(f.calls.witnesses,1);const before=await codec.hash(f.state);assert.equal((await f.run()).ok,false);assert.equal(await codec.hash(f.state),before);assert.equal(f.calls.witnesses,1);}
});
test('first/second failure, elapsed TTL and epoch drift stay protected with no automatic retry',async()=>{
 for(const fault of [{reject:1},{reject:2},{expire:true},{epoch:true}]){const f=await fixture();Object.assign(f.fault,fault);assert.equal((await f.run()).ok,false);assert.equal(await codec.hash(f.row()),f.oldRow);assert.equal((await f.api.inspect(f.state)).hold,true);const calls=f.calls.witnesses,before=await codec.hash(f.state);assert.equal((await f.run()).ok,false);assert.equal(f.calls.witnesses,calls);assert.equal(await codec.hash(f.state),before);}
});
test('unchanged native challenge and witness transport guards remain exact text',()=>{const old=fs.readFileSync(path.join(DEP,'accepted-review-retirement.js'),'utf8'),next=fs.readFileSync(path.join(EXT,'review-retirement.js'),'utf8');for(const [start,end]of [['  function challenge(','  // Pure authenticated projection:'],['  async function witness(','  async function execute(']])assert.equal(next.slice(next.indexOf(start),next.indexOf(end)),old.slice(old.indexOf(start),old.indexOf(end)));});
async function ui(readyReason,confirm){const nodes=new Map(),messages=[],confirmations=[];const el=id=>{if(!nodes.has(id))nodes.set(id,{disabled:false,textContent:'',value:'',checked:false});return nodes.get(id);};const source=fs.readFileSync(path.join(EXT,'recovery-ui.js'),'utf8');vm.runInNewContext(source,{document:{getElementById:el},navigator:{userActivation:{isActive:true}},window:{confirm:text=>{confirmations.push(text);return confirm;}},chrome:{tabs:{getCurrent:async()=>({id:77})},runtime:{sendMessage:async m=>{messages.push(m);return m.type.endsWith('_STATUS')?{capability:'P033_RETIRE_STATUS_READONLY',version:1,ok:true,result:{state:'ready',stage:'READY',reason:readyReason}}:{ok:true};}}}});await new Promise(r=>setImmediate(r));return {nodes,el,messages,confirmations,click:()=>el('retire-review').onclick({isTrusted:true})};}
test('one explicit owner confirmation discloses absence and binds representation; cancel writes/sends nothing',async()=>{
 const cancelled=await ui('READY_LEGACY_UNDEFINED',false);assert.equal(cancelled.el('retire-review').disabled,false);await cancelled.click();assert.equal(cancelled.messages.length,1);assert.equal(cancelled.confirmations.length,1);assert.match(cancelled.confirmations[0],/GLB уже отсутствуют/);assert.match(cancelled.confirmations[0],/не перепроверен/);assert.equal(cancelled.el('retire-review').disabled,false);
 const accepted=await ui('READY_LEGACY_UNDEFINED',true);await accepted.click();assert.equal(accepted.messages.length,2);assert.equal(accepted.messages[1].expectedPayloadRepresentation,'LEGACY_UNDEFINED');assert.equal(accepted.messages[1].acknowledgeMissingPayload,true);assert.equal(accepted.el('retire-review').disabled,true);await accepted.click();assert.equal(accepted.messages.length,2);
 const normal=await ui('READY',true);await normal.click();assert.equal(normal.messages[1].expectedPayloadRepresentation,'VERIFIED_BYTES');assert.equal(normal.messages[1].acknowledgeMissingPayload,false);
});

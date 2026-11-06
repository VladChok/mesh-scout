'use strict';
// Status-only source tests. Real ownerAuthority/getContexts contract and real legacy
// cancellation code; synthetic rows and classifier/cohort seams, no browser/DCC.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),nc=require('node:crypto');
const BASE=path.join(__dirname,'test-deps'),EXT=path.join(__dirname,'extension');
Object.defineProperty(globalThis,'crypto',{value:nc.webcrypto,configurable:true});
globalThis.createP031StateCodec=require(path.join(BASE,'recovery-codec.js')).createP031StateCodec;
const {createP031Recovery,p031RecoveryCanonical}=require(path.join(BASE,'recovery-core.js'));
globalThis.p031RecoveryCanonical=p031RecoveryCanonical;
const {createP033ReviewRetirement}=require(path.join(EXT,'review-retirement.js'));
const T='1b1555f2-95d5-4916-b56f-f2b1f83145bd',J='f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235',ID='phnlbpccdjaoiekeaideeabkmfjpmlmi';
const digest=b=>nc.createHash('sha256').update(b).digest('hex'),codec=createP031StateCodec();
function fixture(){
 const bytes=Uint8Array.from([2,4,6,8]);
 let state={version:1,stores:[{name:'chunks',keyPath:['sessionId','index'],autoIncrement:false,indexes:[],keys:[],values:[]},{name:'sessions',keyPath:'id',autoIncrement:false,indexes:[],keys:[T],values:[{id:T,phase:'unconfirmed',receiverJobId:J,attempts:['clean'],bytes,sha256:digest(bytes),expires:Number.MAX_SAFE_INTEGER}]}]};
 const calls={snapshot:0,cohort:0,classify:0,contexts:0,key:0,write:0,http:0,latch:0},fault={};let localBusy=false,captureIdle=true;
 let contexts=[{documentId:'owner-document',tabId:77,frameId:0,incognito:false}];
 const store={configureRecovery(){},snapshot:async()=>{calls.snapshot++;if(fault.snapshot)throw Error('PRIVATE_SECRET_STORAGE');return structuredClone(state);},atomic:async()=>{calls.write++;throw Error('NO_ATOMIC_WRITE_ALLOWED');}};
 const chrome={runtime:{id:ID,getURL:n=>'chrome-extension://'+ID+'/'+n,getContexts:async query=>{calls.contexts++;assert.deepEqual(query,{contextTypes:['TAB'],documentUrls:['chrome-extension://'+ID+'/recovery.html']});if(fault.contexts)throw Error('PRIVATE_SECRET_CONTEXT');return contexts;}},storage:{local:{get:async()=>{calls.key++;return {bridgeToken:'synthetic-key-for-status-0000000000000000'};},set:async()=>{calls.write++;throw Error('NO_WRITE');}},session:{get:async()=>({}),set:async()=>{calls.write++;throw Error('NO_WRITE');}}}};
 const noHTTP=async()=>{calls.http++;throw Error('NO_HTTP');};
 const core=createP031Recovery({store,chrome,bridge:{busy:()=>localBusy},captureIdle:()=>captureIdle,fetcher:noHTTP});
 let policy={hold:false,retained:new Set(),control:{data:{state:'active'}}};
 const recovery={...core,classify:async()=>{calls.classify++;if(fault.classify)throw Error('PRIVATE_SECRET_POLICY');return policy;},policy:async()=>{calls.latch++;throw Error('NO_OPERATIONAL_POLICY');},latchObservedDrift:async()=>{calls.latch++;throw Error('NO_LATCH');}};
 const machine={cohort:async()=>{calls.cohort++;if(fault.cohort)throw Error('PRIVATE_SECRET_COHORT');return {sha:'a'.repeat(64),receiverPins:{}};}};
 const api=createP033ReviewRetirement({store,chrome,recovery,machine,fetcher:noHTTP});
 const message={type:'P033_REVIEW_RETIRE_STATUS',ownerTabId:77},sender={id:ID,url:chrome.runtime.getURL('recovery.html'),documentId:'owner-document',tab:{id:77},frameId:0};
 return {api,calls,fault,message,sender,core,get state(){return state;},row:()=>state.stores[1].values.find(r=>r.id===T),contexts:v=>{contexts=v;},policy:v=>{policy=v;},busy:v=>{localBusy=v;},capture:v=>{captureIdle=v;},run:()=>api.readStatus(message,sender)};
}
async function observed(f){const before=await codec.hash(f.state),r=await f.run();assert.equal(await codec.hash(f.state),before);assert.equal(f.calls.write,0);assert.equal(f.calls.http,0);assert.equal(f.calls.latch,0);assert.equal(JSON.stringify(r).includes('PRIVATE_SECRET'),false);assert.deepEqual(Object.keys(r).sort(),['capability','ok','result','version']);assert.equal(r.capability,'P033_RETIRE_STATUS_READONLY');assert.equal(r.version,1);assert.deepEqual(Object.keys(r.result).sort(),['reason','stage','state']);return r;}
test('authorized current owner obtains a ready diagnostic without intent or native calls',async()=>{
 const f=fixture(),r=await observed(f);assert.deepEqual(r.result,{state:'ready',stage:'READY',reason:'READY'});assert.equal(r.ok,true);assert.equal(f.calls.contexts,1);assert.equal(f.calls.snapshot,1);assert.equal(f.calls.cohort,1);
});
test('actual ownerAuthority rejects unauthorized context before any row/key/cohort observation',async()=>{
 const changes=[f=>f.sender.id='foreign',f=>f.sender.url='https://private.invalid/',f=>f.sender.documentId=undefined,f=>f.sender.tab.incognito=true,f=>f.message.ownerTabId=undefined,f=>f.contexts([]),f=>f.contexts([{documentId:'different',tabId:77,frameId:0}]),f=>f.contexts([{documentId:'owner-document',tabId:78,frameId:0}]),f=>f.contexts([{documentId:'owner-document',tabId:77,frameId:1}]),f=>f.contexts([{documentId:'owner-document',tabId:77,frameId:0,incognito:true}]),f=>f.fault.contexts=true];
 for(const change of changes){const f=fixture();change(f);const r=await observed(f);assert.equal(r.ok,false);assert.equal(r.result.reason,'OWNER_CONTEXT_UNCONFIRMED');for(const n of ['snapshot','cohort','classify','key'])assert.equal(f.calls[n],0,n);}
});
test('authorized wrong command exposes no shape and cannot consume an intent',async()=>{
 const f=fixture();f.message.type='P033_REVIEW_RETIRE_ONCE';const r=await observed(f);assert.equal(r.result.reason,'REQUEST_UNSUPPORTED');assert.equal(f.calls.snapshot,0);assert.equal(f.calls.contexts,1);
});
test('closed stages distinguish storage, cohort and classifier exceptions without raw errors',async()=>{
 for(const [fault,stage,reason]of [['snapshot','STORAGE','STORAGE_UNCONFIRMED'],['cohort','COHORT','COHORT_UNCONFIRMED'],['classify','POLICY','POLICY_UNCONFIRMED']]){const f=fixture();f.fault[fault]=true;const r=await observed(f);assert.equal(r.result.stage,stage);assert.equal(r.result.reason,reason);assert.equal(r.ok,false);}
});
test('legacy payload absence/type/empty/limit and wrong metadata/SHA remain HOLD',async()=>{
 const changes=[['TARGET_PAYLOAD_ABSENT',r=>delete r.bytes],['TARGET_PAYLOAD_UNDEFINED',r=>r.bytes=undefined],['TARGET_PAYLOAD_TYPE',r=>r.bytes=r.bytes.buffer],['TARGET_PAYLOAD_TYPE',r=>r.bytes=null],['TARGET_PAYLOAD_EMPTY',r=>r.bytes=new Uint8Array()],['TARGET_PAYLOAD_LIMIT',r=>r.bytes=new Uint8Array(32*1024*1024+1)],['TARGET_METADATA_UNCONFIRMED',r=>r.receiverJobId='wrong'],['TARGET_METADATA_UNCONFIRMED',r=>r.phase='importing'],['TARGET_METADATA_UNCONFIRMED',r=>r.attempts=['clean','raw']],['TARGET_METADATA_UNCONFIRMED',r=>r.sha256='wrong'],['TARGET_PAYLOAD_SHA',r=>r.bytes[0]^=1]];
 for(const [reason,change]of changes){const f=fixture();change(f.row());const r=await observed(f);assert.equal(r.result.state,'hold');assert.equal(r.result.stage,'TARGET');assert.equal(r.result.reason,reason);assert.equal(f.calls.key,0);}
});
test('local bridge/capture busy is distinguished using actual core assertIdle',async()=>{
 for(const change of [f=>f.busy(true),f=>f.capture(false)]){const f=fixture();change(f);const r=await observed(f);assert.equal(r.ok,false);assert.equal(r.result.reason,'LOCAL_BUSY');assert.equal(r.result.stage,'LOCAL_IDLE');}
});
test('foreign/chunk/history predicates keep prior non-applicable eligibility',async()=>{
 const cases=[['SIGNED_HISTORY_UNCONFIRMED',f=>f.policy({hold:true})],['HISTORY_NOT_ACTIVE',f=>f.policy({hold:false,control:{data:{state:'prepared'}},retained:new Set()})],['TARGET_MISSING',f=>{f.state.stores[1].keys=[];f.state.stores[1].values=[];}],['FOREIGN_ROWS',f=>f.state.stores[1].values.push({id:'other'})],['CHUNKS_PRESENT',f=>f.state.stores[0].values.push({sessionId:T,index:0,bytes:new Uint8Array([1])})]];
 for(const [reason,change]of cases){const f=fixture();change(f);const r=await observed(f);assert.equal(r.result.state,'not_applicable');assert.equal(r.result.reason,reason);}
});
test('existing invalid or requesting grant is HOLD, never implicitly resumed',async()=>{
 for(const value of [{id:T+'~retirement'}, {id:T+'~retirement',phase:'recovery_meta',kind:'review_retirement',data:{state:'requesting'},mac:'invalid'}]){const f=fixture();f.state.stores[1].values.push(value);const r=await observed(f);assert.equal(r.result.reason,'EXISTING_GRANT_HELD');assert.equal(r.result.state,'hold');}
});
test('accepted legacy cancellation really clears bytes and returns unconfirmed; status does not waive guard',async()=>{
 const oldPath=path.join(BASE,'legacy-review-controller.js');
 assert.equal(digest(fs.readFileSync(oldPath)),'85cd1d494723657b7c17e60dc8d1174bcf83e32a9a23448359f6e0a647e32343');
 const {createP03ReviewController}=require(oldPath),f=fixture();f.row().tabId=9;let cancels=0;
 const legacyStore={all:async()=>[structuredClone(f.row())],change:async(id,fn)=>fn(structuredClone(f.row()),{put:v=>{f.state.stores[1].values=[v];}},{}),clearChunks:()=>{f.state.stores[0].values=[];}};
 const controller=createP03ReviewController({store:legacyStore,chrome:{tabs:{sendMessage:async()=>{}}},bridge:{cancelPrepared:async()=>{cancels++;return {confirmed:false};}}});
 await controller.invalidate(9,false);assert.equal(cancels,1);assert.equal(f.row().phase,'unconfirmed');assert.equal(Object.hasOwn(f.row(),'bytes'),true);assert.equal(f.row().bytes,undefined);
 const r=await observed(f);assert.equal(r.result.reason,'TARGET_PAYLOAD_UNDEFINED');assert.equal(r.result.state,'hold');
});
test('operational functions are byte-identical to frozen candidate',()=>{
 const old=fs.readFileSync(path.join(BASE,'accepted-review-retirement.js'),'utf8'),next=fs.readFileSync(path.join(EXT,'review-retirement.js'),'utf8');
 assert.equal(next.slice(0,next.indexOf('  // Owner-only observation.')),old.slice(0,old.indexOf('  // Observation only:')));
 assert.equal(next.slice(next.indexOf('  async function handle(')),old.slice(old.indexOf('  async function handle(')));
 const oldUI=fs.readFileSync(path.join(BASE,'accepted-recovery-ui.js'),'utf8'),newUI=fs.readFileSync(path.join(EXT,'recovery-ui.js'),'utf8');
 assert.equal(newUI.slice(newUI.indexOf(' async function diagnostics(')),oldUI.slice(oldUI.indexOf(' async function diagnostics(')));
});

const uiSource=fs.readFileSync(path.join(EXT,'recovery-ui.js'),'utf8');
async function render(answer,reject=false){
 const nodes=new Map(),messages=[];function el(id){if(!nodes.has(id))nodes.set(id,{disabled:false,textContent:'',value:'',checked:false});return nodes.get(id);}
 vm.runInNewContext(uiSource,{document:{getElementById:el},chrome:{tabs:{getCurrent:async()=>({id:77})},runtime:{sendMessage:async m=>{messages.push(m);if(reject)throw Error('PRIVATE_SECRET_TRANSPORT');return answer;}}}});
 assert.equal(el('retire-review').disabled,true);await new Promise(r=>setImmediate(r));assert.equal(messages.length,1);assert.equal(messages[0].type,'P033_REVIEW_RETIRE_STATUS');
 return {button:el('retire-review'),text:el('retire-result').textContent};
}
test('UI enables only exact supported ready tuple and renders authorized hold codes safely',async()=>{
 for(const change of [()=>{},f=>f.row().bytes=undefined,f=>delete f.row().bytes,f=>f.busy(true),f=>f.fault.cohort=true,f=>f.sender.id='foreign']){const f=fixture();change(f);const response=await observed(f),ui=await render(response);assert.equal(ui.button.disabled,response.result.state!=='ready');assert.ok(!ui.text.includes('ранее начатая'));assert.ok(!ui.text.includes('PRIVATE_SECRET'));if(response.result.state!=='ready')assert.ok(ui.text.includes(response.result.reason));}
 const active={capability:'P033_RETIRE_STATUS_READONLY',version:1,ok:true,result:{state:'active',stage:'COMPLETE',reason:'COMPLETED'}};const ui=await render(active);assert.equal(ui.button.disabled,true);assert.ok(!ui.text.includes('Preview'));
});
test('unsupported/malformed/background-rejected replies remain disabled with truthful labels',async()=>{
 const valid={capability:'P033_RETIRE_STATUS_READONLY',version:1,ok:true,result:{state:'ready',stage:'READY',reason:'READY'}};
 for(const answer of [undefined,{ok:false,error:'RETIREMENT_STATUS_HOLD'},{...valid,version:2},{...valid,capability:'old'}]){const ui=await render(answer);assert.equal(ui.button.disabled,true);assert.ok(ui.text.includes('STATUS_UNSUPPORTED_RESPONSE'));assert.ok(!ui.text.includes('ранее начатая'));}
 for(const change of [a=>a.result.reason='__proto__',a=>a.result.stage='OWNER',a=>a.result.state='active',a=>a.ok=false,a=>a.extra='PRIVATE_SECRET',a=>a.result.raw='PRIVATE_SECRET',a=>a.result=null,a=>a.ok='yes']){const answer=structuredClone(valid);change(answer);const ui=await render(answer);assert.equal(ui.button.disabled,true);assert.ok(ui.text.includes('STATUS_MALFORMED_RESPONSE'));assert.ok(!ui.text.includes('PRIVATE_SECRET'));}
 const ui=await render(null,true);assert.equal(ui.button.disabled,true);assert.ok(ui.text.includes('STATUS_TRANSPORT_UNCONFIRMED'));
});

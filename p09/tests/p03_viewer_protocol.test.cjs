/* Source-only P03 protocol tests; no browser profile, network or DCC access. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const ext = path.join(__dirname,'../payload/extension');
const source = fs.readFileSync(path.join(ext,'p03-review-content.js'),'utf8');
const SID='11111111-1111-4111-8111-111111111111', RID='22222222-2222-4222-8222-222222222222';
const SELECTION={selected_indices:[0],selected_names:['owned'],selected_count:1,triangles:12,texture_count:1};
const tick=()=>new Promise(r=>setImmediate(r));
function fixture(options={}) {
  const win=new EventTarget(), sent=[], wires=[], timers=new Map();let callback, timerId=0;
  class CE extends Event {constructor(type,opts){super(type);this.detail=opts?.detail;}}
  for(const name of ['meshscout:ripper-review','meshscout:ripper-review-cancel','meshscout:review-read'])
    win.addEventListener(name,e=>wires.push({name,detail:e.detail}));
  const sandbox={window:win,CustomEvent:CE,atob,Set,clearTimeout:id=>timers.delete(id),
    setTimeout:(fn,ms)=>{timers.set(++timerId,{fn,ms});return timerId;},chrome:{runtime:{id:'owned',onMessage:{addListener:fn=>callback=fn},
      sendMessage:async m=>{sent.push(m);return options.response?options.response(m):{ok:true};}}}};
  vm.runInNewContext(source,sandbox);
  return {sent,wires,timers,event:(name,detail)=>win.dispatchEvent(new CE(name,{detail})),
    message:(message,sender={id:'owned'})=>new Promise(resolve=>{if(!callback(message,sender,resolve))resolve(undefined);}),
    start:()=>new Promise(resolve=>callback({type:'P03_REVIEW_CAPTURE',sessionId:SID,wireRid:RID},{id:'owned'},resolve))};
}
test('unsolicited MAIN bytes and foreign runtime cannot start review',async()=>{
  const f=fixture();f.event('meshscout:review-data',{rid:RID,index:0,data:'YWJj',last:true});
  await f.message({type:'P03_REVIEW_CAPTURE',sessionId:SID,wireRid:RID},{id:'foreign'});await tick();
  assert.equal(f.sent.length,0);assert.equal(f.wires.length,0);
});
test('bind before MAIN, exact stream, ACK after acceptance, identity persists without bytes',async()=>{
  const f=fixture();assert.equal((await f.start()).ok,true);assert.equal(f.sent[0].type,'P03_REVIEW_BIND');
  assert.equal(JSON.stringify(f.wires).includes(SID),false);
  f.event('meshscout:review-data',{rid:'wrong',index:0,data:'YWJj',last:false});assert.equal(f.sent.length,1);
  f.event('meshscout:review-data',{rid:RID,index:0,data:'YWJj',last:false,selection:SELECTION});await tick();
  assert.equal(f.sent[1].index,0);assert.equal(f.wires.at(-1).name,'meshscout:review-read');
  f.event('meshscout:review-data',{rid:RID,index:1,data:'ZGVm',last:true});await tick();
  assert.equal(f.sent[2].index,1);assert.equal(f.sent[2].selection,undefined);
  assert.deepEqual([...f.timers.values()].map(t=>t.ms),[600000]); // full fresh stage TTL, even after long review
  assert.equal((await f.message({type:'P03_REVIEW_PROBE',sessionId:SID})).ok,true);
  assert.equal((await f.message({type:'P03_REVIEW_PROBE',sessionId:RID})).ok,false);
  f.event('meshscout:review-data',{rid:RID,index:2,data:'Z2hp',last:true});await tick();assert.equal(f.sent.length,3);
  await f.message({type:'MESH_P03_REVIEW_CANCEL',sessionId:SID});
  assert.equal((await f.message({type:'P03_REVIEW_PROBE',sessionId:SID})).ok,false);assert.equal(f.timers.size,0);
});
test('reject failed bind without any MAIN command',async()=>{
  const f=fixture({response:()=>({ok:false})});assert.equal((await f.start()).ok,false);assert.equal(f.wires.length,0);
});
test('invalid sequence or invalid base64 terminates without forwarding bytes',async()=>{
  for(const chunk of [{index:1,data:'YWJj'},{index:0,data:'!!!!'},{index:0,data:'',last:true}]){
    const f=fixture();await f.start();f.event('meshscout:review-data',{rid:RID,last:false,...chunk});await tick();
    assert.equal(f.sent.filter(m=>m.type==='P03_REVIEW_CHUNK').length,0);assert.equal(f.sent.at(-1).code,'REVIEW_INVALID_CHUNK');
  }
});
test('SW refusal has no read ACK and expires identity',async()=>{
  const f=fixture({response:m=>({ok:m.type!=='P03_REVIEW_CHUNK'})});await f.start();
  f.event('meshscout:review-data',{rid:RID,index:0,data:'YWJj',last:false,selection:SELECTION});await tick();
  assert.equal(f.wires.some(m=>m.name==='meshscout:review-read'),false);assert.equal(f.sent.at(-1).code,'REVIEW_STAGE_REJECTED');
});
test('page leave and TTL cancel bounded review',async()=>{
  for(const expiry of [false,true]) {const f=fixture();await f.start();
    if(expiry) [...f.timers.values()].find(t=>t.ms===1200000).fn();else f.event('pagehide');await tick();
    assert.equal(f.sent.at(-1).code,expiry?'REVIEW_EXPIRED':'REVIEW_DOCUMENT_LEFT');assert.equal(f.timers.size,0);
  }
});
test('overlapping capture command cannot replace settings or active routing',()=>{
  const engine=fs.readFileSync(path.join(ext,'vendor/webglripper/webglripper.js'),'utf8');
  const fn=engine.slice(engine.indexOf('function onCommand(event)'),engine.indexOf('\ninstallHooks();',engine.indexOf('function onCommand(event)')));
  const calls=[], context={native:{parse:JSON.parse},session:{},pendingCapture:false,exporting:false,pickMode:null,status:{},
    emit:m=>calls.push('emit'),meshScoutRouteError:(r)=>calls.push(r.rid),applySettings:()=>calls.push('settings'),useLocale:()=>{},requestCapture:()=>calls.push('capture')};
  vm.runInNewContext(fn+';onCommand({detail:JSON.stringify({type:"review",reviewRid:"'+RID+'",settings:{}})});',context);
  assert.deepEqual(calls,[RID,'emit']);assert.equal(engine.includes('let meshScoutDirectRid'),false);
});

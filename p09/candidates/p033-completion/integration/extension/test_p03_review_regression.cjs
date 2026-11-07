'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {createP03ReviewController}=require('./review-controller.js');
const crypto=require('node:crypto');
const flush=()=>new Promise(resolve=>setImmediate(resolve));
function fixture(){
  let clock=1000,seq=1;const rows=new Map(),chunks=new Map(),sent=[],imports=[],cancelled=[];
  const store={get:async id=>structuredClone(rows.get(id)),all:async()=>structuredClone([...rows.values()]),
    create:async(row,now)=>{if([...rows.values()].some(r=>!['arming','capturing','transferring','assembling','staged','held','done','cancelled','expired','importing','cancelling','unconfirmed'].includes(r.phase)||['importing','cancelling','unconfirmed'].includes(r.phase)||r.expires>now&&!['done','cancelled'].includes(r.phase)))throw Error('REVIEW_BUSY');rows.clear();rows.set(row.id,structuredClone(row));},
    change:async(id,fn)=>{const result=fn(structuredClone(rows.get(id)),{put:r=>rows.set(r.id,structuredClone(r))},{add:c=>{if(chunks.has(c.index))throw Error('duplicate');chunks.set(c.index,c.bytes);}});return result;},
    parts:async()=>[...chunks.values()],clearChunks:()=>chunks.clear()};
  const chrome={runtime:{id:'owned',getURL:p=>'chrome-extension://owned/'+p},tabs:{get:async id=>({id,url:id===90?'chrome-extension://owned/review.html?session='+[...rows.keys()][0]:'https://owned.test/cube'}),
    sendMessage:async(id,m,opt)=>{sent.push({id,m,opt});return {ok:true,sessionId:m.sessionId};},create:async()=>({id:90}),update:async()=>{}}};
  let pending;
  const bridge={busy:()=>false,sendPrepared:async(...args)=>{imports.push(args);return pending?pending:{status:'done',clean_status:'CLEAN_PASS',clean_delivered:true,rollback:{status:'NOT_REQUIRED'}};},formatReceipt:()=> 'sanitized result',cancelPrepared:async id=>{cancelled.push(id);return {confirmed:false};}};
  const api=createP03ReviewController({store,chrome,bridge,now:()=>clock,random:()=>`00000000-0000-4000-8000-${String(seq++).padStart(12,'0')}`});
  const popup={id:'owned',url:'chrome-extension://owned/popup.html'},review={id:'owned',url:'chrome-extension://owned/review.html'},source={id:'owned',url:'https://owned.test/cube',tab:{id:7},frameId:0,documentId:'document-original'};
  const selection={selected_indices:[1],selected_names:['Owned Cube'],selected_count:1,triangles:12,texture_count:1};
  function glb(){const json=Buffer.from(JSON.stringify({asset:{version:'2.0'},buffers:[{byteLength:4}],meshes:[{primitives:[{attributes:{POSITION:0}}]}]}));const padded=Buffer.concat([json,Buffer.alloc((4-json.length%4)%4,32)]);const b=Buffer.alloc(12+8+padded.length+8+4);b.write('glTF');b.writeUInt32LE(2,4);b.writeUInt32LE(b.length,8);b.writeUInt32LE(padded.length,12);b.writeUInt32LE(0x4e4f534a,16);padded.copy(b,20);b.writeUInt32LE(4,20+padded.length);b.writeUInt32LE(0x004e4942,24+padded.length);return b;}
  async function start(){const r=await api.handle({type:'P03_REVIEW_START',tabId:7},popup);assert.equal(r.ok,true);const id=r.result.id;assert.equal((await api.handle({type:'P03_REVIEW_BIND',sessionId:id},source)).ok,true);return id;}
  async function stage(){const id=await start();assert.equal((await api.handle({type:'P03_REVIEW_CHUNK',sessionId:id,index:0,data:glb().toString('base64'),last:true,selection},source)).ok,true);return id;}
  return {api,chrome,store,rows,imports,sent,cancelled,bridge,popup,review,source,selection,glb,start,stage,tick:ms=>clock+=ms,setPending:p=>pending=p};
}
test('MAIN cannot start, read, confirm or cancel a review; no DCC calls before confirmation',async()=>{
 const f=fixture();for(const type of ['P03_REVIEW_START','P03_REVIEW_STATUS','P03_REVIEW_RESUME','P03_REVIEW_GET','P03_REVIEW_CONFIRM','P03_REVIEW_CANCEL'])assert.equal((await f.api.handle({type,tabId:7},f.source)).ok,false);
 await f.stage();assert.equal(f.imports.length,0);
});
test('source binding uses browser tab/frame/document, rejects unsolicited chunks and replay',async()=>{
 const f=fixture(),id=await f.start(),message={type:'P03_REVIEW_CHUNK',sessionId:id,index:0,data:f.glb().toString('base64'),last:true,selection:f.selection};
 for(const sender of [{...f.source,frameId:1},{...f.source,documentId:'new-doc'},{...f.source,tab:{id:8}}])assert.equal((await f.api.handle(message,sender)).ok,false);
 assert.equal((await f.api.handle(message,f.source)).ok,true);assert.equal((await f.api.handle(message,f.source)).ok,false);assert.equal(f.imports.length,0);
});
test('staged GLB SHA binds trusted confirmation; selected bytes reach Bridge unchanged only once',async()=>{
 const f=fixture(),id=await f.stage(),r=f.rows.get(id);assert.equal(r.sha256,crypto.createHash('sha256').update(f.glb()).digest('hex'));
 assert.equal((await f.api.handle({type:'P03_REVIEW_CONFIRM',sessionId:id,sha256:'0'.repeat(64),mode:'clean'},f.review)).ok,false);
 const m={type:'P03_REVIEW_CONFIRM',sessionId:id,sha256:r.sha256,mode:'clean'};
 assert.equal((await f.api.handle(m,f.review)).ok,true);await flush();assert.equal(f.imports.length,1);assert.deepEqual(Buffer.from(f.imports[0][1]),f.glb());
 assert.equal(f.imports[0][2].reviewProvenance.selected_indices[0],1);assert.equal((await f.api.handle(m,f.review)).ok,false);
 assert.equal(f.sent.filter(x=>x.m.type==='MESH_P03_REVIEW_CANCEL'&&x.m.sessionId===id).length,1);
 const next=await f.start();assert.notEqual(next,id);assert.equal(f.imports.length,1);
});
test('explicit Raw acknowledgement, same staged bytes after verified Clean HOLD, never automatic fallback',async()=>{
 const f=fixture(),id=await f.stage(),r=f.rows.get(id);f.bridge.sendPrepared=async(...a)=>{f.imports.push(a);return {status:'error',clean_delivered:false,rollback:{status:'PASS'}};};
 const m={type:'P03_REVIEW_CONFIRM',sessionId:id,sha256:r.sha256};
 assert.equal((await f.api.handle({...m,mode:'raw_preserve'},f.review)).ok,false);
 await f.api.handle({...m,mode:'clean'},f.review);await flush();assert.equal(f.rows.get(id).phase,'held');assert.equal(f.imports.length,1);
 await f.api.handle({...m,mode:'raw_preserve',rawAcknowledged:true},f.review);await flush();assert.equal(f.imports.length,2);assert.deepEqual(f.imports[0][1],f.imports[1][1]);
});
test('source navigation invalidates stage; failed document probe cannot upload',async()=>{
 const f=fixture(),id=await f.stage(),r=f.rows.get(id);f.sent.length=0;
 await f.api.invalidate(7);assert.equal(f.rows.get(id).phase,'cancelled');
 assert.equal((await f.api.handle({type:'P03_REVIEW_CONFIRM',sessionId:id,sha256:r.sha256,mode:'clean'},f.review)).ok,false);assert.equal(f.imports.length,0);
});
test('long review opens no DCC; capture/transfer/stage deadlines and bounded selection reject safely',async()=>{
 const f=fixture(),id=await f.start();f.tick(119000);assert.equal(f.imports.length,0);
 const oversized={...f.selection,selected_indices:Array.from({length:200},(_,i)=>i),selected_names:Array(200).fill('x'.repeat(80)),selected_count:200};assert.throws(()=>f.api.selection(oversized),/SELECTION/);
 f.tick(20*60*1000);assert.equal((await f.api.handle({type:'P03_REVIEW_CHUNK',sessionId:id,index:0,data:f.glb().toString('base64'),last:true,selection:f.selection},f.source)).ok,false);
});
test('cancel and empty/no valid GLB stage cannot produce an import',async()=>{
 const f=fixture(),id=await f.start();assert.equal((await f.api.handle({type:'P03_REVIEW_CHUNK',sessionId:id,index:0,data:'AAAA',last:true,selection:f.selection},f.source)).ok,false);
 await f.api.handle({type:'P03_REVIEW_CANCEL',sessionId:id},f.review);assert.equal(f.imports.length,0);
 assert.throws(()=>f.api.selection({...f.selection,selected_count:0,selected_indices:[],selected_names:[]}),/SELECTION/);
 assert.throws(()=>f.api.glb(new Uint8Array(32*1024*1024+1)),/GLB/);
});
test('concurrent confirms serialize; no second mode while first job unresolved',async()=>{
 const f=fixture(),id=await f.stage(),r=f.rows.get(id);f.setPending(new Promise(()=>{}));
 const responses=await Promise.all(['clean','raw_preserve'].map(mode=>f.api.handle({type:'P03_REVIEW_CONFIRM',sessionId:id,sha256:r.sha256,mode,rawAcknowledged:true},f.review)));
 assert.equal(responses.filter(r=>r.ok).length,1);assert.equal(f.imports.length,1);
});
test('unconfirmed cancellation/restart survives TTL and blocks new review',async()=>{
 const f=fixture(),id=await f.stage();f.rows.set(id,{...f.rows.get(id),phase:'importing'});
 await f.api.handle({type:'P03_REVIEW_CANCEL',sessionId:id},f.review);assert.equal(f.rows.get(id).phase,'unconfirmed');assert.equal(f.cancelled.length,1);
 f.tick(100*60*60*1000);assert.equal(await f.api.busy(),true);assert.equal((await f.api.handle({type:'P03_REVIEW_START',tabId:7},f.popup)).ok,false);
});
test('stale cancellation snapshot rechecks current phase atomically and preserves completed job',async()=>{
 const f=fixture(),id=await f.stage(),stale=structuredClone(f.rows.get(id));f.store.all=async()=>[stale];f.rows.set(id,{...stale,phase:'importing'});
 await f.api.invalidate(7);assert.equal(f.rows.get(id).phase,'unconfirmed');assert.equal(f.cancelled.length,1);
 f.rows.set(id,{...stale,phase:'done'});await f.api.invalidate(7);assert.equal(f.rows.get(id).phase,'done');assert.equal(f.cancelled.length,1);
});

test('busy popup metadata and explicit resume retain exact stage without starting/cancelling a job',async()=>{
 const f=fixture(),id=await f.stage(),snapshot=structuredClone(f.rows.get(id)),focused=[];
 f.chrome.tabs.update=async(i,o)=>focused.push(i);
 const busy=await f.api.handle({type:'P03_REVIEW_START',tabId:7},f.popup);
 assert.equal(busy.error,'REVIEW_BUSY');assert.deepEqual(Object.keys(busy.review).sort(),['canResume','id','phase','receiverJobId']);
 assert.equal(busy.review.id,id);assert.equal(busy.review.canResume,true);
 assert.equal((await f.api.handle({type:'P03_REVIEW_RESUME',sessionId:id},f.popup)).ok,true);
 assert.deepEqual(focused,[90]);assert.deepEqual(f.rows.get(id),snapshot);assert.equal(f.imports.length,0);assert.equal(f.cancelled.length,0);
});
test('capturing resume probes exact source document, stale review/source tabs cannot resume',async()=>{
 const f=fixture(),id=await f.start(),focused=[];f.chrome.tabs.update=async i=>focused.push(i);
 assert.equal((await f.api.handle({type:'P03_REVIEW_RESUME',sessionId:id},f.popup)).ok,true);assert.deepEqual(focused,[7]);
 assert.equal(f.sent.at(-1).opt.documentId,'document-original');
 f.chrome.tabs.sendMessage=async()=>({ok:true,sessionId:'wrong'});
 assert.equal((await f.api.handle({type:'P03_REVIEW_RESUME',sessionId:id},f.popup)).error,'REVIEW_DOCUMENT_HOLD');
 const g=fixture(),staged=await g.stage();g.chrome.tabs.get=async id=>({id,url:'chrome-extension://owned/review.html?session=WRONG'});
 assert.equal((await g.api.handle({type:'P03_REVIEW_RESUME',sessionId:staged},g.popup)).error,'REVIEW_DOCUMENT_HOLD');assert.equal(g.imports.length,0);
});
test('protected and unknown phases survive TTL, resume and navigation; no implicit receiver I/O',async()=>{
 for(const phase of ['importing','cancelling','unconfirmed','future_phase']){
  const f=fixture(),id=await f.stage();f.rows.set(id,{...f.rows.get(id),phase,expires:0});f.tick(10000000);
  const info=await f.api.handle({type:'P03_REVIEW_STATUS'},f.popup);
  assert.equal(info.result.canResume,false);assert.equal(info.result.phase,phase==='importing'?'unconfirmed':phase==='future_phase'?'unknown':phase);
  assert.equal((await f.api.handle({type:'P03_REVIEW_RESUME',sessionId:id},f.popup)).ok,false);
  assert.equal((await f.api.handle({type:'P03_REVIEW_START',tabId:7},f.popup)).error,'REVIEW_BUSY');assert.equal(f.rows.get(id).phase,phase);
  assert.equal(f.imports.length,0);assert.equal(f.cancelled.length,0);
  if(phase==='future_phase'){const old=structuredClone(f.rows.get(id));await f.api.invalidate(7);await f.api.handle({type:'P03_REVIEW_CANCEL',sessionId:id},f.review);assert.deepEqual(f.rows.get(id),old);}
 }
});
test('resume rechecks phase after probe racing confirmation and does not focus/cancel importing job',async()=>{
 const f=fixture(),id=await f.stage(),focused=[];f.chrome.tabs.update=async i=>focused.push(i);
 f.chrome.tabs.sendMessage=async()=>{f.rows.set(id,{...f.rows.get(id),phase:'importing'});return {ok:true,sessionId:id};};
 assert.equal((await f.api.handle({type:'P03_REVIEW_RESUME',sessionId:id},f.popup)).error,'REVIEW_RESUME_HOLD');assert.deepEqual(focused,[]);assert.equal(f.cancelled.length,0);
});
test('held resume preserves failed Clean attempt; job identity is persisted before first upload',async()=>{
 const f=fixture(),id=await f.stage(),r=f.rows.get(id),job='10000000-0000-4000-8000-000000000001';
 f.bridge.sendPrepared=async(t,b,o)=>{await o.onJobAssigned(job);assert.equal(f.rows.get(id).receiverJobId,job);return {status:'error',clean_delivered:false,rollback:{status:'PASS'},job_id:job};};
 await f.api.handle({type:'P03_REVIEW_CONFIRM',sessionId:id,sha256:r.sha256,mode:'clean'},f.review);await flush();
 assert.equal((await f.api.handle({type:'P03_REVIEW_RESUME',sessionId:id},f.popup)).ok,true);assert.deepEqual(f.rows.get(id).attempts,['clean']);
 assert.equal((await f.api.handle({type:'P03_REVIEW_STATUS'},f.popup)).result.receiverJobId,job);
});

test('new Raw claim never misidentifies previous held Clean job as its current receiver job',async()=>{
 const f=fixture(),id=await f.stage(),r=f.rows.get(id),old='10000000-0000-4000-8000-000000000001';
 f.rows.set(id,{...r,phase:'held',attempts:['clean'],receiverJobId:old,result:{job_id:old}});
 f.setPending(new Promise(()=>{}));
 assert.equal((await f.api.handle({type:'P03_REVIEW_CONFIRM',sessionId:id,sha256:r.sha256,mode:'raw_preserve',rawAcknowledged:true},f.review)).ok,true);
 const info=(await f.api.handle({type:'P03_REVIEW_STATUS'},f.popup)).result;assert.equal(info.receiverJobId,undefined);assert.equal(info.phase,'unconfirmed');assert.equal(f.rows.get(id).result.job_id,old);
});

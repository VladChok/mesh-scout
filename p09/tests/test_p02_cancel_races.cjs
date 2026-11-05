'use strict';
// Real production closure, controlled fetch promises only: never a DCC socket.
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../payload/extension/direct-bridge.js'),'utf8');
const tick=()=>new Promise(done=>setImmediate(done));
const deferred=()=>{let resolve,reject;const promise=new Promise((r,j)=>{resolve=r;reject=j;});return {promise,resolve,reject};};
function fixture(at='jobs'){
  const statuses=[],calls=[],ack=deferred(),blocked=deferred(),entered=deferred();
  const reply=(body={},ok=true)=>({ok,status:ok?200:400,json:async()=>body});
  const context={Blob,Uint8Array,AbortController,AbortSignal,Error,Object,URL,TypeError,atob,setTimeout,clearTimeout,crypto:require('node:crypto').webcrypto,
    MeshSHA256:class{update(){return this;}hex(){return '0'.repeat(64);}},MeshSourcePolicy:{validate:u=>u,sniff:()=> 'GLB'},
    chrome:{storage:{local:{get:async()=>({bridgeToken:'synthetic_test_key'})},session:{set:async v=>statuses.push(v.directStatus)}},tabs:{get:async()=>({url:'https://owned.test/'})}},
    fetch:async(url,options)=>{
      calls.push({url,options});
      if(url.endsWith('mesh.glb'))return {ok:true,headers:{get:()=>null},body:new Blob(['abc']).stream()};
      if(url.includes('/cancel/'))return ack.promise;
      if((at==='jobs'&&url.includes('/jobs/'))||(at==='upload'&&url.includes('/uploads/')&&options.method==='POST')){entered.resolve();return blocked.promise;}
      return reply();
    }};
  const api=vm.runInNewContext(source+'\nDirectBridge;',context);
  const item={url:'https://owned.test/mesh.glb',format:'GLB'};
  return {api,item,statuses,calls,ack,blocked,entered,reply,context};
}
for(const at of ['upload','jobs'])for(const order of ['ack-first','abort-first']){
  test(`cancel ${at}: ${order} cannot turn rejected cancel green or revive commit/poll`,async()=>{
    const f=fixture(at);const a=f.api.start(1,f.item,[],'ripper','maya',{cleanMaya:true}).catch(()=>{});
    await f.entered.promise;
    const originalSignal=f.calls.at(-1).options.signal;
    const c=f.api.cancel();const c2=f.api.cancel();
    await tick();assert.equal(originalSignal.aborted,true);
    assert.equal(f.calls.filter(x=>x.url.includes('/cancel/')).length,1);
    assert.equal(f.calls.at(-1).options.signal.aborted,false);
    if(order==='ack-first'){
      f.ack.resolve(f.reply({error:'PRIVATE_PATH: already importing'},false));await c;
      f.blocked.reject(Error('AbortError'));
    }else{
      f.blocked.reject(Error('AbortError'));await tick();
      assert.equal(f.api.busy(),true);
      await assert.rejects(f.api.start(2,null,[],'ripper','blender'),/Передача уже выполняется/);
      f.ack.resolve(f.reply({error:'PRIVATE_PATH: already importing'},false));
    }
    await Promise.all([a,c,c2]);
    assert.equal(f.api.busy(),false);
    assert.equal(f.statuses.at(-1).code,'CANCELLATION_UNCONFIRMED');assert.equal(f.statuses.at(-1).error,true);
    assert.equal(f.statuses.at(-1).target,'maya');assert.doesNotMatch(f.statuses.at(-1).text,/PRIVATE_PATH|^Отменено$/);
    if(at==='upload')assert.equal(f.calls.filter(x=>x.url.includes('/commit/')||x.url.includes('/jobs/')).length,0);
    // The old cancel has settled before B can start, and cannot overwrite B.
    f.context.fetch=async()=>{throw TypeError('PRIVATE_HEALTH_PATH');};
    await assert.rejects(f.api.start(2,null,[],'ripper','blender'));
    await c;assert.equal(f.statuses.at(-1).target,'blender');assert.equal(f.statuses.at(-1).code,'RECEIVER_UNAVAILABLE');
    assert.doesNotMatch(f.statuses.at(-1).text,/PRIVATE_|https?:/);
  });
}
test('only authoritative cancelled receipt confirms cancellation; arbitrary HTTP 200 does not',async()=>{
  for(const [body,expected] of [[{status:'cancelled'},'OPERATION_CANCELLED'],[{},'CANCELLATION_UNCONFIRMED']]){
    const f=fixture();const a=f.api.start(1,f.item,[],'ripper','maya',{cleanMaya:true}).catch(()=>{});await f.entered.promise;
    const c=f.api.cancel();f.blocked.reject(Error('AbortError'));f.ack.resolve(f.reply(body));await Promise.all([a,c]);
    assert.equal(f.statuses.at(-1).code,expected);assert.equal(f.statuses.at(-1).error,expected!=='OPERATION_CANCELLED');
  }
});
test('non-Clean failures do not expose raw source-policy or receiver error strings',async()=>{
  for(const origin of ['source','receiver']){
    const f=fixture();
    if(origin==='source')f.context.MeshSourcePolicy.validate=()=>{throw Error('SOURCE_POLICY: https://private.example/?token=SECRET');};
    else f.context.fetch=async()=>({ok:false,status:400,json:async()=>({error:'PRIVATE_PATH https://private.example/?token=SECRET'})});
    await assert.rejects(f.api.start(1,f.item,[],'ripper','maya',{cleanMaya:false}));
    assert.doesNotMatch(f.statuses.at(-1).text,/PRIVATE_|https?:|SECRET|SOURCE_POLICY/);
    assert.equal(f.statuses.at(-1).code,origin==='source'?'SOURCE_DATA_INVALID':'RECEIVER_UNAVAILABLE');
  }
});

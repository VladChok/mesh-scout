const vm = require('node:vm'), fs = require('node:fs'), assert=require('node:assert/strict');
const source = fs.readFileSync('p09/payload/extension/direct-bridge.js','utf8');
const tick=()=>new Promise(done=>setImmediate(done)), deferred=()=>{let yes,no;const p=new Promise((r,j)=>{yes=r;no=j});return {p,yes,no}};
async function race(reorder) {
 const statuses=[], waiter=deferred(), ack=deferred(), atJobs=deferred(); const reply=(body={},ok=true)=>({ok,status:ok?200:400,json:async()=>body});
 const fixture={Blob,ArrayBuffer,Uint8Array,AbortController,AbortSignal,Error,Object,URL,TypeError,atob,setTimeout,clearTimeout,crypto:require('node:crypto').webcrypto,
  MeshSHA256:class{update(){}hex(){return '0'.repeat(64)}},MeshSourcePolicy:{validate:u=>u,sniff:()=> 'GLB'},
  chrome:{storage:{local:{get:async()=>({bridgeToken:'synthetic'})},session:{set:async x=>statuses.push(x.directStatus)}},tabs:{get:async()=>({url:'https://fixture.test/'})}}, fetch:async (url,opts)=>{if(url.endsWith('mesh.glb')) return {ok:true,headers:{get:()=>null},body:new Blob(['abc']).stream()}; if(url.includes('/jobs/')) {atJobs.yes();return waiter.p;} if(url.includes('/cancel/'))return ack.p; return reply();}};
 const api=vm.runInNewContext(source+'\nDirectBridge;',fixture), item={url:'https://fixture.test/mesh.glb',format:'GLB'};
 const a=api.start(1,item,[],'ripper','maya',{cleanMaya:true}).catch(()=>{}); await atJobs.p;const c=api.cancel();
 if(reorder) {waiter.no(Error('AbortError'));await tick();assert.equal(api.busy(),true); await assert.rejects(api.start(2,null,[],'ripper','blender')); ack.yes(reply({error:'Job is not cancellable'},false));await Promise.all([a,c]);assert.equal(statuses.at(-1).code,'CANCELLATION_UNCONFIRMED');fixture.fetch=async()=>{throw TypeError('synthetic health failure')}; await api.start(2,null,[],'ripper','blender').catch(()=>{});await tick();assert.equal(statuses.at(-1).target,'blender');assert.equal(statuses.at(-1).code,'RECEIVER_UNAVAILABLE');}
 else {ack.yes(reply({error:'Job is not cancellable'},false));await c;waiter.no(Error('AbortError'));await a;assert.equal(statuses.at(-1).code,'CANCELLATION_UNCONFIRMED');assert.equal(statuses.at(-1).error,true);}
 console.log(reorder?'A cancel returns after B terminal':'receiver rejected cancellation while importing',statuses.slice(-3).map(x=>[x.target,x.text,x.error,x.code]));
} (async()=>{await race(false);await race(true)})().catch(e=>{console.error(e);process.exitCode=1});

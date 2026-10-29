const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function harness() {
  let headerHandler, messageHandler, removeHandler;
  const data = {};
  const registered = new Map();
  const createdTabs = [];
  const savedDownloads = [];
  const reloads = [];
  const tabs = { 12: {id:12,url:'https://example.test/viewer'} };
  const chrome = {
    storage: {session: {
      async get() {return {...data}}, async set(items) {Object.assign(data, items)},
      async remove(key){delete data[key]}
    }},
    webRequest: {onHeadersReceived:{addListener(listener){headerHandler=listener}}},
    tabs: {get:async id => tabs[id],reload:async id => reloads.push(id),create:async data=>createdTabs.push(data),sendMessage:async()=>({ok:true}),onRemoved:{addListener(fn){removeHandler=fn}}},
    scripting: {
      executeScript:async()=>[{result:['https://example.test/from-dom.fbx']}],
      getRegisteredContentScripts:async()=>Array.from(registered.values()),
      registerContentScripts:async scripts=>scripts.forEach(x=>registered.set(x.id,x)),
      updateContentScripts:async scripts=>scripts.forEach(x=>registered.set(x.id,x)),
      unregisterContentScripts:async ({ids})=>ids.forEach(x=>registered.delete(x))
    },
    action:{setBadgeText:async()=>{},setBadgeBackgroundColor:async()=>{}},
    downloads:{download:async opts=>{savedDownloads.push(opts);return savedDownloads.length}},
    runtime:{id:'test-extension-id',getURL:path=>`chrome-extension://test-extension-id/${path}`,onMessage:{addListener(fn){messageHandler=fn}}}
  };
  const ctx = vm.createContext({TextDecoder,TextEncoder,Uint8Array,Blob,chrome,URL,Date,Number,Map,Object,String,Array,Set,Promise,console});
  ctx.importScripts = (...files) => {
    for (const file of files) vm.runInContext(fs.readFileSync(path.join(__dirname,'..','extension',file),'utf8'),ctx,{filename:file});
  };
  vm.runInContext(fs.readFileSync(path.join(__dirname,'..','extension','background.js'),'utf8'),ctx,{filename:'background.js'});
  async function message(payload){
    return new Promise((resolve,reject)=>{
      const good=messageHandler(payload, {id:chrome.runtime.id}, response=>{ if(!response.ok)reject(Error(response.error)); else resolve(response.result); });
      assert.equal(good,true);
    });
  }
  const emit=(payload)=>messageHandler(payload,{id:chrome.runtime.id,tab:{id:12},frameId:0,url:'https://example.test/viewer'},()=>{});
  return {message,emit,data,savedDownloads,reloads,tabs,registered,createdTabs,getHeaderHandler:()=>headerHandler,removeHandler};
}

test('opt-in network capture, session persistence, DOM scan and downloads',async()=>{
  const h=harness();
  const initial=await h.message({type:'GET_STATE',tabId:12});
  assert.equal(initial.enabled,false);
  h.getHeaderHandler()({tabId:12,url:'https://cdn.example.test/should-not-capture.glb',method:'GET',statusCode:200,responseHeaders:[]});
  await h.message({type:'START_CAPTURE',tabId:12});
  assert.deepEqual(h.reloads,[12]);
  for(let i=0;i<8;i++) h.getHeaderHandler()({tabId:12,url:`https://cdn.example.test/scene-${i}.glb`,method:'GET',statusCode:200,responseHeaders:[{name:'content-length',value:'98'}]});
  h.getHeaderHandler()({tabId:12,url:'https://cdn.example.test/missing.glb',method:'GET',statusCode:404,responseHeaders:[]});
  h.getHeaderHandler()({tabId:99,url:'https://other.test/uncaptured.glb',method:'GET',statusCode:200,responseHeaders:[]});
  let current = await h.message({type:'GET_STATE',tabId:12});
  // Network capture event handlers are asynchronous; queued messages use separate scheduler.
  await new Promise(r=>setTimeout(r,15));
  current=await h.message({type:'GET_STATE',tabId:12});
  assert.equal(current.models.length,8);
  assert.equal(current.models[0].bytes,98);
  assert.equal(h.data.mesh_scout_tab_12.models.length,8);
  await h.message({type:'SCAN_DOM',tabId:12});
  current=await h.message({type:'GET_STATE',tabId:12});
  assert.equal(current.models.length,9);
  assert.equal(current.models.some(x=>x.source==='dom'),true);
  const id=await h.message({type:'DOWNLOAD',tabId:12,url:current.models[0].url});
  assert.equal(id.downloadId,1);
  assert.equal(h.savedDownloads[0].filename,'MeshScout/cdn.example.test/scene-0.glb');
  assert.equal(h.savedDownloads[0].saveAs,true);
  await h.message({type:'STOP_CAPTURE',tabId:12});
  h.getHeaderHandler()({tabId:12,url:'https://cdn.example.test/after-stopping.glb',method:'GET',statusCode:200,responseHeaders:[]});
  await new Promise(r=>setTimeout(r,15));
  assert.equal((await h.message({type:'GET_STATE',tabId:12})).models.length,9);
  await h.message({type:'CLEAR',tabId:12});
  assert.equal((await h.message({type:'GET_STATE',tabId:12})).models.length,0);
});
test('bulk download limited to first 30, and reset on page change',async()=>{
  const h=harness();
  await h.message({type:'START_CAPTURE',tabId:12});
  for(let i=0;i<31;i++) h.getHeaderHandler()({tabId:12,url:`https://example.test/${i}.obj`,method:'GET',statusCode:200,responseHeaders:[]});
  await new Promise(r=>setTimeout(r,25));
  assert.equal((await h.message({type:'GET_STATE',tabId:12})).models.length,31);
  const result=await h.message({type:'DOWNLOAD_ALL',tabId:12});
  assert.equal(result.started,30);
  assert.equal(h.savedDownloads.length,30);
  assert.ok(h.savedDownloads.every(x=>!x.saveAs));
  h.tabs[12].url='https://example.test/new-page';
  await h.message({type:'START_CAPTURE',tabId:12});
  assert.equal((await h.message({type:'GET_STATE',tabId:12})).models.length,0);
});
test('network inspector records only selected tab and user can tag opaque model, open packager',async()=>{
 const h=harness();await h.message({type:'START_CAPTURE',tabId:12});
 const log=h.getHeaderHandler();
 log({tabId:12,url:'https://example.test/api/assets/geometry?id=opaque',statusCode:200,method:'GET',type:'xmlhttprequest',responseHeaders:[{name:'content-type',value:'application/octet-stream'}]});
 log({tabId:12,url:'https://example.test/a.gltf',statusCode:200,method:'GET',type:'xmlhttprequest',responseHeaders:[]});
 await new Promise(r=>setTimeout(r,15));
 let state=await h.message({type:'GET_STATE',tabId:12});
 assert.equal(state.requests.length,2);
 assert.equal(state.requests[0].candidate,true);
 assert.equal(state.models.length,1);
 await h.message({type:'PROMOTE_REQUEST',tabId:12,url:state.requests[0].url,format:'GLB'});
 state=await h.message({type:'GET_STATE',tabId:12});
 assert.equal(state.models.length,2);
 assert.equal(state.models[1].format,'GLB');
 await h.message({type:'OPEN_PACKAGE',tabId:12,url:'https://example.test/a.gltf'});
 assert.ok(h.createdTabs[0].url.includes('collector.html?tab=12&id=0'));
 const item=await h.message({type:'GET_PACKAGE_ITEM',tabId:12,index:0});
 assert.equal(item.item.format,'GLTF');
 await h.message({type:'STOP_CAPTURE',tabId:12});
 assert.equal(h.registered.size,0);
});

test('GPU capture requires opt-in and registers WebGL MAIN world scripts',async()=>{
  const h=harness();
  await assert.rejects(h.message({type:'CAPTURE_GPU',tabId:12}),/Захват/);
  await h.message({type:'START_CAPTURE',tabId:12});
  const main=[...h.registered.values()].find(r=>r.world==='MAIN');
  assert.ok(main.js.includes('gpu-hook.js'));
  assert.ok(main.js.includes('gpu-glb.js'));
  const bridge=[...h.registered.values()].find(r=>r.world==='ISOLATED');
  assert.ok(bridge.js.includes('gpu-bridge.js'));
  assert.equal(main.runAt,'document_start');
  assert.equal(main.allFrames,true);
  assert.equal((await h.message({type:'CAPTURE_GPU',tabId:12})).armed,true);
  assert.equal((await h.message({type:'GET_STATE',tabId:12})).gpu.status,'armed');
  h.emit({type:'GPU_RESULT',gpu:{status:'saved',filename:'sample.glb',meshes:1,triangles:12,vertices:8,bytes:1536}});
  await new Promise(r=>setTimeout(r,15));
  const state=await h.message({type:'GET_STATE',tabId:12});
  assert.equal(state.gpu.status,'saved');
  assert.equal(state.gpu.triangles,12);
  await h.message({type:'STOP_CAPTURE',tabId:12});
  assert.equal((await h.message({type:'GET_STATE',tabId:12})).gpu.status,'stopped');
});

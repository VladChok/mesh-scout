const test=require('node:test');const assert=require('node:assert/strict');
const vm=require('node:vm');const fs=require('node:fs');const path=require('node:path');

test('main-world blob hook identifies GLB magic, ignores arbitrary private blobs',async()=>{
 const events=[];const map=new Map();let id=0;
 const window={};const listeners=new Map();
 window.dispatchEvent=e=>{events.push(e);for(const fn of listeners.get(e.type)||[])fn(e);};
 window.addEventListener=(name,fn)=>listeners.set(name,[...(listeners.get(name)||[]),fn]);
 const URLShim={createObjectURL:blob=>{const url=`blob:https://example.test/${++id}`;map.set(url,blob);return url;},revokeObjectURL:url=>map.delete(url)};
 class FakeEvent{constructor(type,options){this.type=type;this.detail=options?.detail;}}
 const fakeDocument={body:{appendChild:()=>{}},createElement:()=>({style:{},click:()=>{},remove:()=>{}})};
 const code=fs.readFileSync(path.join(__dirname,'../extension/blob-hook.js'),'utf8');
 vm.runInNewContext(code,{URL:URLShim,window,Blob,TextDecoder,CustomEvent:FakeEvent,Event:FakeEvent,document:fakeDocument,setTimeout});
 const raw=new Uint8Array([0x67,0x6c,0x54,0x46,2,0,0,0,...new Array(40).fill(0)]);
 URLShim.createObjectURL(new Blob([raw],{type:'application/octet-stream'}));
 URLShim.createObjectURL(new Blob(['do not collect random json'],{type:'application/json'}));
 await new Promise(r=>setTimeout(r,50));
 const detected=events.filter(e=>e.type==='meshscout:blob-found');
 assert.equal(detected.length,1);
 assert.equal(detected[0].detail.format,'GLB');
 assert.equal(detected[0].detail.bytes,raw.length);
 window.dispatchEvent(new FakeEvent('meshscout:stop'));
 URLShim.createObjectURL(new Blob([raw]));
 await new Promise(r=>setTimeout(r,10));
 assert.equal(events.filter(e=>e.type==='meshscout:blob-found').length,1);
});

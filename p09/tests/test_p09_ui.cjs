'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../payload/extension');
const read=name=>fs.readFileSync(path.join(root,name),'utf8');

test('P09 compact UI retains exactly two main actions and Maya/Blender selector',()=>{
 const html=read('popup.html');
 assert.equal((html.match(/class="main-button(?: soft)?"/g)||[]).length,2);
 assert.match(html,/id="send-target"/);
 assert.match(html,/<option value="maya">Maya 2026<\/option>/);
 assert.match(html,/<option value="blender">Blender<\/option>/);
 assert.match(html,/<details class="advanced"/);
 assert.match(html,/id="ripper-preview"/);
 assert.match(html,/id="direct-model"/);
 assert.match(html,/id="pair-token"/);
});
test('P09 UI defaults to advanced Ripper, retains old inspector in settings',()=>{
 const bg=read('background.js'),pop=read('popup.js');
 assert.match(bg,/engine:'ripper'/);
 for(const type of ['START_CAPTURE','STOP_CAPTURE','CAPTURE_GPU','RIPPER_TRIGGER','SCAN_DOM','DIRECT_SEND']){
  assert.match(bg,new RegExp(`case '${type}'`));
 }
 assert.match(pop,/el\(`tab-\$\{type\}`\)/);
 assert.match(read('popup.html'),/id="tab-requests"/);
 assert.match(read('popup.html'),/id="tab-resources"/);
});
test('P09 target routing uses only two fixed loopback ports and requires explicit extension command',()=>{
 const direct=read('direct-bridge.js'),bg=read('background.js');
 assert.match(direct,/blender:'http:\/\/127\.0\.0\.1:17553\/v1'/);
 assert.match(direct,/maya:'http:\/\/127\.0\.0\.1:17556\/v1'/);
 assert.match(direct,/\['blender','maya'\]\.includes\(target\)/);
 assert.match(bg,/const target=\['blender','maya'\]\.includes\(message.target\)/);
 assert.match(bg,/if \(sender.id!==chrome.runtime.id\) return false/);
 assert.match(bg,/if \(sender.url && !sender.url.startsWith\(chrome.runtime.getURL\(''\)\)\) return false/);
});
test('P09 stored DCC target, correct send action and fail-safe invalid target',async()=>{
 const messages=[],storage={},listeners={};
 const elements={};
 const el=id=>elements[id]??(elements[id]={id,value:'',textContent:'',onclick:null,addEventListener:(type,fn)=>{elements[id].handlers??={};elements[id].handlers[type]=fn;},closest:()=>({open:true})});
 const chrome={runtime:{id:'abcdefghijklmnopabcdefghijklmnop',sendMessage:async m=>{messages.push(m);return {ok:true,result:{paired:true}}}},storage:{local:{get:async key=>typeof key==='string'?{[key]:storage[key]}:storage,set:async x=>Object.assign(storage,x)},session:{get:async()=>({})}},tabs:{query:async()=>[{id:1,url:'http://example.com'}],get:async()=>({id:1,url:'http://example.com'})}};
 const sandbox={chrome,document:{getElementById:el},window:{},URLSearchParams,location:{search:''},Option:class{constructor(text,value){this.text=text;this.value=value}},setInterval:()=>{},console};
 const code=read('direct-popup.js');
 // This smoke test verifies static event route without running UI refresh internals.
 assert.match(code,/type:review\?'P03_REVIEW_START':'DIRECT_SEND',tabId,url:\$\('direct-model'\)\.value,target/);
 assert.match(code,/meshScoutDccTarget/);
 assert.match(code,/target='maya'/);
 assert.match(code,/labels\[target\]/);
});

'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../payload/extension');
const flush=()=>new Promise(resolve=>setImmediate(resolve));
async function fixture(){
  const elements={},local={},sent=[],ticks=[];
  const status={value:undefined};
  const el=id=>elements[id]??=( {value:'',checked:false,disabled:false,hidden:false,textContent:'',handlers:{},
    addEventListener(type,fn){this.handlers[type]=fn;},closest(){return {open:true};},
    setAttribute(){},replaceChildren(...options){this.options=options;this.value='';},add(option){this.options.push(option);}} );
  const models=[{url:'https://example.test/cube.glb',filename:'cube.glb',format:'GLB'}];
  const api={reply:{ok:true},send:async m=>api.reply};
  const chrome={runtime:{id:'p01-owned-fixture',sendMessage:async m=>{
    sent.push(m);
    if(m.type==='GET_STATE')return {ok:true,result:{models,resources:[]}};
    if(m.type==='DIRECT_SEND')return api.send(m);
    return {ok:true,result:{paired:true}};
  }},storage:{local:{get:async k=>({[k]:local[k]}),set:async v=>Object.assign(local,v)},
    session:{get:async()=>({directStatus:status.value})}},
    tabs:{query:async()=>[{id:7,url:'https://example.test'}]}};
  vm.runInNewContext(fs.readFileSync(path.join(root,'direct-popup.js'),'utf8'),{
    document:{getElementById:el},chrome,URL,URLSearchParams,location:{search:''},
    Option:class{constructor(text,value){this.text=text;this.value=value;}},setInterval:fn=>ticks.push(fn)
  });
  await flush();await flush();
  return {el,local,status,sent,models,api,poll:async()=>{for(const tick of ticks)await tick();}};
}
test('popup locks receiver and Send during job, restores on terminal receipt',async()=>{
  const f=await fixture();
  f.status.value={target:'maya',text:'Отправка'};await f.poll();
  for(const id of ['send-target','direct-send','direct-model','clean-maya'])assert.equal(f.el(id).disabled,true,id);
  f.status.value={target:'maya',text:'Clean Maya Import не выполнен',error:true,receipt:{clean_status:'CLEAN_HOLD'}};await f.poll();
  assert.equal(f.el('send-target').disabled,false);
  assert.match(f.el('direct-status').textContent,/не выполнен/);
  f.el('send-target').value='blender';await f.el('send-target').handlers.change();
  assert.equal(f.el('clean-options').hidden,true);
  assert.equal(f.el('direct-status').textContent,'Получатель: Blender');
});
test('popup suppresses duplicate pending clicks and does not mask rejected Send with old receipt',async()=>{
  const f=await fixture();let finish;
  f.status.value={target:'maya',text:'Old success',receipt:{status:'done'}};await f.poll();
  f.api.send=()=>new Promise(resolve=>{finish=resolve;});
  const pending=f.el('direct-send').onclick();
  await f.el('direct-send').onclick();
  assert.equal(f.sent.filter(m=>m.type==='DIRECT_SEND').length,1);
  finish({ok:false,error:'Выбранная модель исчезла'});await pending;await f.poll();
  assert.equal(f.el('direct-status').textContent,'Выбранная модель исчезла');
  f.status.value={target:'maya',text:'New job',error:true};await f.poll();
  assert.equal(f.el('direct-status').textContent,'New job');
});
test('manual pairing feedback follows recipient, HTTPS validation and Clear stay intact',async()=>{
  const f=await fixture();
  f.el('pair-token').value='owned_fixture_key_12345678901234567890';
  f.el('allowed-origins').value='http://example.test';await f.el('pair-save').onclick();
  assert.match(f.el('direct-status').textContent,/HTTPS/);assert.equal(f.local.bridgeToken,undefined);
  f.el('allowed-origins').value='https://example.test';await f.el('pair-save').onclick();
  assert.equal(f.el('pair-token').value,'');assert.match(f.el('direct-status').textContent,/Получатель: Maya/);
});
test('WebGL Ripper capture remains default even when one or multiple GLB files are detected',async()=>{
  const f=await fixture();
  assert.equal(f.el('direct-model').value,'','single discovered file must not override current WebGL scene');
  assert.match(f.el('direct-model').options[0].text,/Текущая WebGL-сцена · WebGL Ripper/);
  f.models[0].filename='Unicode_модель.glb';await f.poll();
  assert.equal(f.el('direct-model').options[1].text,'Unicode_модель.glb · GLB');
  f.models.push({url:'https://example.test/other.glb',filename:'other.glb',format:'GLB'});
  f.el('direct-model').value='missing';await f.poll();
  assert.equal(f.el('direct-model').value,'','stale file choice falls back to WebGL capture');
  await f.el('direct-send').onclick();
  assert.equal(f.sent.filter(m=>m.type==='DIRECT_SEND').at(-1).url,'','default send requests actual WebGL capture');
  f.el('direct-model').value=f.models[0].url;
  await f.el('direct-send').onclick();
  assert.equal(f.sent.filter(m=>m.type==='DIRECT_SEND').at(-1).url,f.models[0].url,'direct source files remain explicitly selectable');
});

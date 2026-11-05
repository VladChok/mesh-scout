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
  const state={engine:'ripper',models:[],resources:[]};
  const api={reply:{ok:true},send:async m=>api.reply};
  const chrome={runtime:{id:'p01-owned-fixture',sendMessage:async m=>{
    sent.push(m);
    if(m.type==='GET_STATE')return {ok:true,result:state};
    if(m.type==='P03_REVIEW_STATUS')return {ok:true,result:api.review||{phase:'idle'}};
    if(m.type==='DIRECT_SEND'||m.type==='P03_REVIEW_START')return api.send(m);
    return {ok:true,result:{paired:true}};
  }},storage:{local:{get:async k=>({[k]:local[k]}),set:async v=>Object.assign(local,v)},
    session:{get:async()=>({directStatus:status.value})}},
    tabs:{query:async()=>[{id:7,url:'https://example.test'}]}};
  vm.runInNewContext(fs.readFileSync(path.join(root,'direct-popup.js'),'utf8'),{
    document:{getElementById:el},chrome,URL,URLSearchParams,location:{search:''},
    Option:class{constructor(text,value){this.text=text;this.value=value;}},setInterval:fn=>ticks.push(fn)
  });
  await flush();await flush();
  return {el,local,status,sent,state,api,poll:async()=>{for(const tick of ticks)await tick();}};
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
  const pending=f.el('direct-quick-send').onclick();
  await f.el('direct-quick-send').onclick();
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
test('catalog refresh preserves only a still-present explicit choice and never sends',async()=>{
  const f=await fixture();
  const select=f.el('direct-model');
  const item={url:'https://example.test/cube.glb',filename:'cube.glb',format:'GLB'};
  const other={url:'https://example.test/mesh.obj',filename:'mesh.obj',format:'OBJ'};
  function assertScene(engine) {
    assert.equal(select.value,'');
    assert.equal(select.options[0].text,'Текущая WebGL-сцена · '+engine);
  }
  assertScene('WebGL Ripper');
  f.state.models.push(item);await f.poll();
  assertScene('WebGL Ripper');
  f.state.resources.push(other);await f.poll();
  assertScene('WebGL Ripper');
  select.value=item.url;
  item.filename='Unicode_модель.glb';await f.poll();
  assert.equal(select.options[1].text,'Unicode_модель.glb · GLB');
  assert.equal(select.value,item.url);
  f.state.models.length=0;await f.poll();
  assertScene('WebGL Ripper');
  f.state.engine='basic';await f.poll();
  assertScene('Basic GPU');
  assert.equal(f.sent.filter(m=>m.type==='DIRECT_SEND').length,0);
  await f.el('direct-send').onclick();
  select.value=other.url;
  await f.el('direct-send').onclick();
  assert.deepEqual(f.sent.filter(m=>m.type==='DIRECT_SEND').map(m=>m.url),['',other.url]);
});

test('a disconnected send keeps its error across a stale error poll and releases controls',async()=>{
  const f=await fixture();
  f.status.value={target:'maya',text:'Earlier error',error:true};await f.poll();
  f.api.send=async()=>{throw Error('disconnected');};
  await f.el('direct-quick-send').onclick();await f.poll();
  assert.equal(f.el('direct-status').textContent,'Нет ответа расширения. Проверь диагностику.');
  assert.equal(f.el('direct-send').disabled,false);
  f.status.value={target:'maya',text:'New status',error:true};await f.poll();
  assert.equal(f.el('direct-status').textContent,'New status');
});

test('P03 Maya current scene opens Preview; explicit file keeps direct import',async()=>{
  const f=await fixture();assert.equal(f.el('direct-send').textContent,'3D Preview → Maya');
  await f.el('direct-send').onclick();assert.equal(f.sent.filter(m=>m.type==='P03_REVIEW_START').length,1);
  assert.equal(f.sent.filter(m=>m.type==='DIRECT_SEND').length,0);
  f.state.models.push({url:'https://example.test/a.glb',filename:'a.glb',format:'GLB'});await f.poll();
  f.el('direct-model').value='https://example.test/a.glb';f.el('direct-model').handlers.change();
  assert.equal(f.el('clean-options').hidden,false);await f.el('direct-send').onclick();
  assert.equal(f.sent.filter(m=>m.type==='DIRECT_SEND').length,1);
});

test('busy review renders state-specific HOLD and resume without automatic retry',async()=>{
 const f=await fixture();f.api.reply={ok:false,error:'REVIEW_BUSY',review:{id:'owned-session',phase:'staged',canResume:true}};
 await f.el('direct-send').onclick();assert.equal(f.el('review-resume').hidden,false);assert.match(f.el('direct-status').textContent,/Выбор уже готов/);
 assert.equal(f.sent.filter(m=>m.type==='P03_REVIEW_START').length,1);assert.equal(f.sent.filter(m=>m.type==='DIRECT_SEND').length,0);
 f.api.review={id:'owned-session',phase:'unconfirmed',canResume:false};await f.poll();assert.equal(f.el('review-resume').hidden,true);assert.match(f.el('direct-status').textContent,/HOLD/);
});

test('only verified historical-archive classification replaces its exact old presentation; new errors remain visible',async()=>{
 const f=await fixture();f.status.value={target:'maya',text:'Historical unknown',error:true};
 f.api.review={phase:'idle',historicalArchived:true,historicalNoticeAllowed:true};await f.poll();
 assert.match(f.el('direct-status').textContent,/заархивирована/);assert.match(f.el('direct-status').textContent,/остаётся неизвестным/);
 f.status.value={target:'maya',text:'New receiver failure',error:true};
 f.api.review={phase:'idle',historicalArchived:true,historicalNoticeAllowed:false};await f.poll();
 assert.equal(f.el('direct-status').textContent,'New receiver failure');
 assert.equal(f.status.value.text,'New receiver failure');assert.equal(f.sent.filter(m=>m.type==='DIRECT_SEND').length,0);
});

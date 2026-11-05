'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../payload/extension/direct-bridge.js'),'utf8');
function fixture({health=true,sourceMode='404',capture='error'}={}){
  const statuses=[],requests=[],captures=[];let api;
  const context={Blob,Uint8Array,AbortSignal,AbortController,TypeError,Error,Object,URL,atob,
    crypto:require('node:crypto').webcrypto,clearTimeout:()=>{},setTimeout:(fn)=>{if(capture==='timeout')queueMicrotask(fn);return 1;},
    MeshSourcePolicy:{validate:url=>url},
    chrome:{storage:{local:{get:async()=>({bridgeToken:'owned_fixture_key_12345678901234567890'})},session:{set:async value=>statuses.push(value.directStatus)}},tabs:{get:async()=>({url:'http://owned.example.test/fixture'}),sendMessage:async(tab,message,options)=>{
      captures.push({tab,message,options});
      if(capture==='error')api.chunk({rid:message.rid,error:'PRIVATE_PAGE_PATH_TOKEN'},{tab:{id:tab},frameId:0});
      else if(capture==='invalid')api.chunk({rid:message.rid,index:99,data:'AA=='},{tab:{id:tab},frameId:0});
      else if(capture==='reject')throw Error('PRIVATE_TAB_ERROR');
      return {ok:true};
    }}},fetch:async(url,options)=>{
      requests.push({url,options});
      if(url.endsWith('/health')){if(!health)throw TypeError('PRIVATE_RECEIVER_ERROR');return {ok:true,status:200,json:async()=>({})};}
      if(url.includes('/cancel/'))return {ok:true,status:200,json:async()=>({})};
      if(sourceMode==='network')throw TypeError('PRIVATE_SOURCE_PATH_TOKEN');
      if(sourceMode==='stream')return {ok:true,status:200,headers:{get:()=>null},body:{getReader:()=>({read:async()=>{throw TypeError('PRIVATE_SOURCE_STREAM');}})}};
      if(sourceMode==='upload-fail'&&url.includes('/uploads/'))throw TypeError('PRIVATE_UPLOAD_PATH_TOKEN');
      if(sourceMode==='upload-fail')return {ok:true,status:200,headers:{get:()=>null},body:new Blob([new Uint8Array([1,2,3])]).stream()};
      return {ok:false,status:404};
    }};
  if(sourceMode==='upload-fail'){
    context.MeshSourcePolicy.sniff=()=> 'GLB';
    context.MeshSHA256=class{update(){return this;}hex(){return 'a'.repeat(64);}};
  }
  api=vm.runInNewContext(source+'\nDirectBridge;',context);
  return {api,statuses,requests,captures};
}
const item={url:'http://owned.example.test/private-model.glb',filename:'owned.glb',format:'GLB',source:'network'};
test('unavailable direct source gets safe source code after healthy receiver, no upload or fallback',async()=>{
  for(const sourceMode of ['404','network','stream']){
    const f=fixture({sourceMode});
    await assert.rejects(f.api.start(7,item,[],'ripper','maya',{cleanMaya:true}));
    const value=f.statuses.at(-1);assert.equal(value.code,'SOURCE_URL_UNAVAILABLE');assert.equal(value.stage,'source_acquisition');
    assert.match(value.text,/Источник модели недоступен/);assert.doesNotMatch(value.text,/PRIVATE_|private-model|owned\.example|Bridge/);
    assert.equal(f.captures.length,0);assert.equal(f.requests.length,2);assert.equal(f.api.busy(),false);
    assert.equal(f.requests[1].options.credentials,'omit');assert.equal(f.requests[1].options.redirect,'error');
  }
});
test('failed receiver is never mislabeled unavailable source or followed by source fetch',async()=>{
  const f=fixture({health:false});await assert.rejects(f.api.start(7,item,[],'ripper','maya',{cleanMaya:true}));
  assert.equal(f.statuses.at(-1).code,'RECEIVER_UNAVAILABLE');assert.equal(f.statuses.at(-1).stage,'receiver_health');
  assert.equal(f.requests.length,1);assert.equal(f.captures.length,0);assert.doesNotMatch(f.statuses.at(-1).text,/PRIVATE_|Источник модели/);
});
test('real capture closure maps source errors, invalid chunks, rejected page and timeout without engine fallback',async()=>{
  for(const [capture,code] of [['error','CAPTURE_SOURCE_UNAVAILABLE'],['invalid','CAPTURE_TRANSFER_INVALID'],['reject','CAPTURE_SOURCE_UNAVAILABLE'],['timeout','CAPTURE_TIMEOUT']]){
    const f=fixture({capture});await assert.rejects(f.api.start(7,null,[],'ripper','maya',{cleanMaya:true}));
    assert.equal(f.statuses.at(-1).code,code);assert.equal(f.statuses.at(-1).stage,'source_acquisition');
    assert.doesNotMatch(f.statuses.at(-1).text,/PRIVATE_|Blender|очищены|завершён/);
    assert.equal(f.captures.length,1);assert.equal(f.captures[0].message.engine,'ripper');assert.equal(f.captures[0].options.frameId,0);
    assert.equal(f.requests.length,1);assert.equal(f.api.busy(),false);
  }
});
test('upload failure is unconfirmed delivery, not a source or cleanup success',async()=>{
  const f=fixture({sourceMode:'upload-fail'});await assert.rejects(f.api.start(7,item,[],'ripper','maya',{cleanMaya:true}));
  const value=f.statuses.at(-1);assert.equal(value.code,'TRANSFER_RESULT_UNCONFIRMED');assert.equal(value.stage,'upload_and_import');
  assert.match(value.text,/не подтверждён/);assert.doesNotMatch(value.text,/PRIVATE_|Источник модели|очищены|завершён/);
});
test('cancel of pending actual capture still reaches terminal cancelled state',async()=>{
  const f=fixture({capture:'pending'});
  const started=f.api.start(7,null,[],'ripper','maya',{cleanMaya:true}).catch(()=>{});
  await new Promise(resolve=>setImmediate(resolve));assert.equal(f.captures.length,1);
  await f.api.cancel();await started;
  assert.equal(f.statuses.at(-1).text,'Отменено');assert.equal(f.api.busy(),false);
  assert.equal(f.statuses.at(-1).target,'maya');assert.notEqual(f.statuses.at(-1).error,true);
  assert.equal(f.requests.length,1);
});
test('cancel request retains its producing Maya target even after active job clears',async()=>{
  const f=fixture();
  await f.api.request('/cancel/owned',{method:'POST'},{target:'maya',controller:new AbortController()});
  assert.equal(f.requests.length,1);assert.equal(f.requests[0].url,'http://127.0.0.1:17556/v1/cancel/owned');
  assert.match(f.requests[0].options.headers.Authorization,/^Bearer owned_fixture_key_/);
});

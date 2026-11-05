'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../payload/extension/direct-bridge.js'),'utf8');
const bridge=vm.runInNewContext(source+'\nDirectBridge;',{});
const hold={status:'error',clean_maya:true,clean_status:'CLEAN_HOLD',clean_delivered:false,clean_reason:'MATERIAL_HOLD',rollback:{status:'PASS'}};
const pass={status:'done',result:'PARTIAL',clean_maya:true,clean_status:'CLEAN_PASS',clean_delivered:true,clean_reason:'CLEAN_OK',rollback:{status:'NOT_REQUIRED'},meshes:1,linked_images:1};
test('clean PASS says delivered with separate FBX fidelity caveat',()=>{
 const text=bridge.formatReceipt(pass,'maya');assert.match(text,/Clean Maya Import завершён/);assert.match(text,/FBX: fidelity PARTIAL/);
});
test('expected HOLD reports no import and only verified rollback cleanup',()=>{
 const text=bridge.formatReceipt(hold,'maya');assert.match(text,/не выполнен/);assert.match(text,/Объекты этого импорта очищены/);
 assert.doesNotMatch(text,/Импортировано|завершён|Привязано/);
 const unknown=bridge.formatReceipt({...hold,rollback:{}},'maya');assert.doesNotMatch(unknown,/очищены/);
});
test('unexpected clean error never reports material success',()=>{
 const text=bridge.formatReceipt({...hold,clean_status:'CLEAN_ERROR',clean_reason:'CLEAN_BUILD_ERROR'},'maya');
 assert.match(text,/Ошибка сборки/);assert.doesNotMatch(text,/Импортировано|Привязано/);
});
test('incomplete rollback requires manual review, never clean-scene success',()=>{
 const text=bridge.formatReceipt({...hold,clean_status:'CLEAN_ROLLBACK_HOLD',rollback:{status:'HOLD'}},'maya');
 assert.match(text,/Требуется ручная проверка/);assert.doesNotMatch(text,/очищены|завершён|Импортировано/);
});
test('old receiver cannot silently satisfy a requested clean import',()=>{
 for(const receipt of [{status:'done',result:'PARTIAL'},{status:'done',clean_status:'SOURCE_QA_PASS'},{status:'error',error:'PRIVATE_SECRET_PATH'}]){
  const text=bridge.formatReceipt(receipt,'maya',true);assert.match(text,/не подтверждён/);assert.doesNotMatch(text,/Импортировано|завершён|PRIVATE_SECRET_PATH/);
 }
});
test('legacy non-clean Maya and Blender receipt headings are preserved',()=>{
 assert.match(bridge.formatReceipt({status:'done',result:'PARTIAL'},'maya'),/^Импортировано в Maya/);
 assert.match(bridge.formatReceipt({status:'done'},'blender'),/^Импортировано/);
});
test('hostile reasons and contradictory delivery flags cannot leak or turn green',()=>{
 for(const reason of ['PRIVATE_SECRET_PATH','toString','__proto__']){
  const text=bridge.formatReceipt({...hold,clean_reason:reason},'maya');assert.doesNotMatch(text,/PRIVATE_SECRET_PATH|function|object Object/);
 }
 const text=bridge.formatReceipt({...pass,rollback:{status:'HOLD'}},'maya');assert.match(text,/ручная проверка/);assert.doesNotMatch(text,/завершён/);
});
test('actual upload polling retains terminal error receipt, stops once, and marks failed UI',async()=>{
 // Test-only instrumentation of the actual closure. All fetches are stubbed;
 // this test never opens Chrome or connects to a real receiver/17556.
 for(const receipt of [hold,{...hold,clean_status:'CLEAN_ROLLBACK_HOLD',rollback:{status:'HOLD'}},pass,{status:'done',result:'PARTIAL'}]){
  const statuses=[],requests=[];
  const context={Blob,Uint8Array,AbortSignal,AbortController,crypto:require('node:crypto').webcrypto,
   MeshSHA256:class{update(){return this;}hex(){return 'a'.repeat(64);}},
   chrome:{storage:{local:{get:async()=>({bridgeToken:'b'.repeat(40)})},session:{set:async x=>statuses.push(x.directStatus)}}},
   fetch:async url=>{requests.push(url);return {ok:true,status:200,json:async()=>url.includes('/jobs/')?receipt:{}};}};
  const instrumented=source.replace('return {start,sendPrepared,cancelPrepared,cancel,chunk,request,bootstrap,formatReceipt,busy:()=>!!running};',
   "return {formatReceipt,upload,begin:()=>{latestJob=running={target:'maya',cleanMaya:true,assetName:'Owned',controller:new AbortController()}}};");
  const api=vm.runInNewContext(instrumented+'\nDirectBridge;',context);api.begin();
  const result=await api.upload(new Blob([new Uint8Array([1,2,3])]),'glb','owned');
  assert.equal(result,receipt);assert.equal(requests.filter(x=>x.includes('/jobs/')).length,1);
  assert.equal(statuses.at(-1).receipt,receipt);assert.equal(statuses.at(-1).error,receipt!==pass);
  if(receipt!==pass)assert.doesNotMatch(statuses.at(-1).text,/Импортировано|завершён/);
 }
});
test('actual popup renderer never appends asset-supplied raw warnings for any recipient',()=>{
 const popup=fs.readFileSync(require.resolve('../payload/extension/direct-popup.js'),'utf8');
 const render=vm.runInNewContext(popup.slice(0,popup.indexOf('(() => {'))+'\nmeshScoutStatusText;',{});
 for(const value of [{cleanRequested:true,receipt:{}},{receipt:{clean_maya:true}},{receipt:{clean_status:'HOLD'}}]){
  value.text='Безопасный статус';value.receipt.warnings=['PRIVATE_PATH_TOKEN'];
  assert.equal(render(value),'Безопасный статус');
 }
 for(const target of ['maya','blender'])assert.equal(render({text:'Legacy · Предупреждений: 1',target,receipt:{warnings:['https://private.example/?token=SECRET']}}),'Legacy · Предупреждений: 1');
});

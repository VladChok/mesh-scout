'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'recovery-ui.js'),'utf8');
test('status bootstrap renders all states once without claiming global Preview availability',async()=>{
 for(const state of ['active','ready','hold','not_applicable','ERROR']){
  const elements=new Map(),messages=[];const element=id=>{if(!elements.has(id))elements.set(id,{disabled:false,textContent:'',value:'',checked:false});return elements.get(id);};
  const context={document:{getElementById:element},chrome:{tabs:{getCurrent:async()=>({id:7})},runtime:{sendMessage:async message=>{messages.push(message);if(state==='ERROR')throw Error('test unavailable');return {ok:true,result:{state}};}}}};
  vm.runInNewContext(source,context);assert.equal(element('retire-review').disabled,true);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(messages.length,1);assert.equal(messages[0].type,'P033_REVIEW_RETIRE_STATUS');assert.equal(messages[0].ownerTabId,7);
  assert.equal(element('retire-review').disabled,state!=='ready');
  if(state==='active'){assert.equal(element('retire-result').textContent,'Готово. Исходная попытка сохранена без повтора.');assert.ok(!element('retire-result').textContent.includes('Preview'));}
  if(state==='hold'||state==='ERROR')assert.match(element('retire-result').textContent,/^HOLD/);
 }
});

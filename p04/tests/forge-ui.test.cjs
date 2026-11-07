'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
async function render(result){
  const elements=new Map();
  const document={getElementById:id=>{if(!elements.has(id))elements.set(id,{textContent:'',disabled:true});return elements.get(id);}};
  const context={document,URLSearchParams,location:{search:'?session=private-session'},chrome:{runtime:{sendMessage:async()=>({ok:true,result})}},setInterval:()=>{}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../extension/forge-ui.js'),'utf8'),context);
  await new Promise(resolve=>setImmediate(resolve));return elements;
}
test('FORGE UI shows actual report metrics and all report SHA bindings as inert text',async()=>{
  const elements=await render({status:'PASS',images:31,import_status:'RAW_IMPORTED_WITH_WARNINGS',inspection_sha256:'1'.repeat(64),diagnostic_sha256:'2'.repeat(64),manifest_sha256:'3'.repeat(64),summary:{source:{vertices:24,triangles:12,texture_count:1},comparison:{uv:'VERIFIED_CORNERS',world_corner_error_cm:1.6e-5,min_normal_dot:1,max_uv_error:1.1e-8},issues:{count:0,codes:[],codes_complete:true}}});
  const text=elements.get('forge-report').textContent;
  assert.match(text,/Вершины: 24/);assert.match(text,/Треугольники: 12/);assert.match(text,/Текстуры: 1/);
  assert.match(text,/UV: VERIFIED_CORNERS/);assert.match(text,/0.000016/);assert.match(text,/Замечания сканирования: 0/);
  for(const n of ['1','2','3'])assert.ok(elements.get('forge-proof').textContent.includes(n.repeat(64)));
  assert.ok(!text.includes('1'.repeat(64)));
  assert.match(elements.get('forge-scope').textContent,/Raw \/ editable PARTIAL/);
});
test('FORGE UI omits unknown metrics and displays unknown scan honestly',async()=>{
  const elements=await render({status:'PASS',summary:{source:{},comparison:{uv:'ABSENT_IN_SOURCE_AND_MAYA'}}});
  const text=elements.get('forge-report').textContent;
  assert.doesNotMatch(text,/Вершины:|Треугольники:|Текстуры:|Максимальная ошибка UV:/);
  assert.match(text,/Замечания сканирования: NOT_VERIFIED/);
});

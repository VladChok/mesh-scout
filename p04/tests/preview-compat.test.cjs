'use strict';
// Pure source/VM bindings. Chrome, DCC, native messaging and IDB are never opened.
const {test,before,after}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os'),vm=require('node:vm'),cp=require('node:child_process'),{webcrypto}=require('node:crypto');
const repo=path.resolve(__dirname,'../..');let temporary,extension;
before(()=>{
  temporary=fs.mkdtempSync(path.join(os.tmpdir(),'p04-preview-vm-'));extension=path.join(temporary,'fixed');
  const win=path.join(os.homedir(),'AppData/Local/Programs/Python/Python313/python.exe');
  const python=process.env.P04_TEST_PYTHON||(process.platform==='win32'&&fs.existsSync(win)?win:'python3');
  const script="from pathlib import Path\nimport sys,shutil\nfrom p04.build_overlay import BASE,build,inventory\nr=Path(sys.argv[1]);s=r/'source';shutil.copytree(BASE,s)\nfor p in Path('p09/candidates/p033-image16/integration/extension').iterdir():\n if p.is_file():shutil.copyfile(p,s/p.name)\nbuild(r/'fixed',source_root=s,source_inventory=inventory(s),source_label='approved-source-vm-fixture')";
  const result=cp.spawnSync(python,['-B','-c',script,temporary],{cwd:repo,encoding:'utf8',timeout:30000});
  assert.equal(result.status,0,result.stderr);
});
after(()=>{if(temporary){const resolved=path.resolve(temporary),parent=path.resolve(os.tmpdir())+path.sep;assert.ok(resolved.startsWith(parent)&&path.basename(resolved).startsWith('p04-preview-vm-'));fs.rmSync(resolved,{recursive:true,force:true});}});
const source=name=>fs.readFileSync(path.join(extension,name),'utf8');
function elements(){const map=new Map();const get=id=>{if(!map.has(id))map.set(id,{value:'',checked:false,disabled:false,hidden:false,textContent:'',addEventListener(){},setAttribute(){},after(){},closest:()=>null,replaceChildren(){},add(){}});return map.get(id);};return {map,get,document:{getElementById:get,createElement:()=>({hidden:true,textContent:'',addEventListener(){}})}};}
const flush=async()=>{for(let n=0;n<4;n++)await new Promise(r=>setImmediate(r));};

test('generated BG parses and exact actual P04 route binds before legacy dispatch',async()=>{
  const bg=source('background.js');new vm.Script(bg);
  const sid='f482f7b7-42bc-4289-b18d-3d246e64eedc',jid='774484db-4649-40b6-bd89-26577e9b544b',id='a'.repeat(32);
  const bytes=new Uint8Array([1,2,3]),sha=Buffer.from(await webcrypto.subtle.digest('SHA-256',bytes)).toString('hex');
  const selected={selected_indices:[0],selected_names:['Owned fixture'],selected_count:1,triangles:12,texture_count:0};
  const row={id:sid,phase:'done',reviewTabId:7,tabId:3,documentId:'private-source-document',bytes,sha256:sha,selection:selected,receiverJobId:jid,result:{mode:'clean',status:'CLEAN_PASS',job_id:jid}};
  const ready={status:'READY',session_id:sid,job_uuid:jid,source_glb_sha256:sha,receipt_sha256:'c'.repeat(64),maya_mode:'clean',import_status:'CLEAN_PASS',selected:{schema:'mesh-scout-review/v1',session_id:sid,engine:'webglripper-1.3.2',...selected}};
  const requests=[];const context=vm.createContext({crypto:webcrypto,URL,Uint8Array,AbortSignal,chrome:{runtime:{id},storage:{local:{get:async()=>({bridgeToken:'s'.repeat(40)})}}},P03ReviewStore:{get:async()=>row},fetch:async(url,options)=>{requests.push({url,wire:JSON.parse(options.body)});return {ok:true,text:async()=>JSON.stringify(ready)}}});
  const marker='/* P04 bundled source: authenticated by the closed thirteen-file current cohort. */';
  assert.equal(bg.split(marker).length,2);vm.runInContext(bg.slice(bg.indexOf(marker)+marker.length),context);
  const start=bg.indexOf('chrome.runtime.onMessage.addListener((message,sender,sendResponse)=>{');
  const stop=bg.indexOf("if(String(message?.type).startsWith('P04_FORGE_'))",start);assert.ok(start>=0&&stop>start);
  const end=bg.indexOf('\n',stop);const prefix=bg.slice(start,end).replace('chrome.runtime.onMessage.addListener(','');
  const route=vm.runInContext('('+prefix+'\nthrow Error("LEGACY_DISPATCH_REACHED");})',context);
  const result=await new Promise(resolve=>assert.equal(route({type:'P04_FORGE_STATUS',sessionId:sid},{id,url:`chrome-extension://${id}/review.html?session=${sid}`,frameId:0,documentId:'owned-review-doc',tab:{id:7}},resolve),true));
  assert.equal(result.ok,true);assert.equal(result.result.status,'READY');assert.equal(requests.length,1);
  assert.equal(requests[0].url,'http://127.0.0.1:17557/v1/forge/status');assert.deepEqual(Object.keys(requests[0].wire).sort(),['job_uuid','session_id','source_glb_sha256']);
  assert.doesNotMatch(bg,/importScripts\('forge-controller\.js','forge-background\.js'\)/);
});

test('merged review UI executes both original Review and P04 UI with valid DOM/global order',async()=>{
  const dom=elements(),messages=[];
  const context=vm.createContext({document:dom.document,URLSearchParams,location:{search:'?session=f482f7b7-42bc-4289-b18d-3d246e64eedc'},setInterval(){},chrome:{runtime:{sendMessage:async m=>{messages.push(m);return m.type==='P03_REVIEW_GET'?{ok:true,result:{phase:'staged',selection:{selected_count:1,triangles:12,texture_count:0,selected_names:['Owned']},sha256:'a'.repeat(64)}}:{ok:false,error:'HOLD_NO_LOCAL_LEDGER'}}}}});
  vm.runInContext(source('review-ui.js'),context);await flush();
  assert.ok(messages.some(m=>m.type==='P03_REVIEW_GET'));assert.ok(messages.some(m=>m.type==='P04_FORGE_STATUS'));
  assert.equal(typeof dom.get('review-clean').onclick,'function');assert.equal(typeof dom.get('forge-inspect').onclick,'function');
  assert.equal(dom.get('forge-inspect').disabled,true);assert.match(dom.get('forge-status').textContent,/HOLD_NO_LOCAL_LEDGER/);
  assert.doesNotMatch(source('review.html'),/<script src="forge-ui\.js"><\/script>/);
});

async function popup(phase){
  const dom=elements(),messages=[],writes=[];let mode=phase;
  const context=vm.createContext({document:dom.document,URLSearchParams,location:{search:''},Option:function(text,value){this.text=text;this.value=value},setInterval(){},chrome:{
    runtime:{id:'a'.repeat(32),getURL:n=>'chrome-extension://'+'a'.repeat(32)+'/'+n,sendMessage:async m=>{messages.push(m);if(m.type==='GET_STATE')return {ok:true,result:{engine:'ripper',enabled:false,models:[],resources:[]}};if(m.type==='P03_REVIEW_STATUS')return {ok:true,result:{phase:mode,canResume:false}};if(m.type==='P03_REVIEW_START')return {ok:false,error:'REVIEW_ENABLE_RIPPER'};if(m.type==='DIRECT_SEND')return {ok:false,error:'URL_FIXTURE_HOLD'};return {ok:false};}},
    storage:{local:{get:async()=>({}),set:async v=>writes.push(v)},session:{get:async()=>({})}},tabs:{query:async()=>[{id:9,url:'https://owned.invalid/fixture'}],get:async()=>({id:9,url:'https://owned.invalid/fixture'}),create:async()=>{throw Error('NO_APP_OR_TAB_ACTION_ALLOWED')}}}});
  vm.runInContext(source('direct-popup.js'),context);await flush();
  return {...dom,messages,writes,setPhase:v=>{mode=v}};
}

test('recovery_hold with no session/job renders explicit history/source failure instead of generic Preview',async()=>{
  const f=await popup('recovery_hold'),text=f.get('direct-status').textContent;
  assert.match(text,/истории отправок или файлов расширения/);assert.match(text,/не удаляй историю/);
  assert.doesNotMatch(text,/Состояние Preview не подтверждено/);assert.equal(f.writes.length,0);
  assert.ok(!f.messages.some(m=>/ARCHIVE|RETIRE|FORGE_INSPECT|REVIEW_CONFIRM/.test(m.type)));
});

test('OFF error explains the actual Preview precondition without enabling/reloading or changing URL send mode',async()=>{
  const f=await popup('idle');await f.get('direct-send').onclick();
  assert.match(f.get('direct-status').textContent,/Захват выключен/);assert.match(f.get('direct-status').textContent,/Найти на странице/);
  assert.equal(f.writes.length,0);assert.ok(f.messages.some(m=>m.type==='P03_REVIEW_START'));
  assert.ok(!f.messages.some(m=>/START_CAPTURE|ENABLE|RELOAD|REVIEW_CONFIRM/.test(m.type)));
  f.get('direct-model').value='https://owned.invalid/fixture.glb';await f.get('direct-send').onclick();
  assert.equal(f.messages.at(-1).type,'DIRECT_SEND');assert.equal(f.get('direct-status').textContent,'URL_FIXTURE_HOLD');
});

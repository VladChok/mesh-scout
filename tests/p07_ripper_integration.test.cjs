'use strict';
const {test}=require('node:test'), assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const ROOT=path.resolve(__dirname,'..');
const read=name=>fs.readFileSync(path.join(ROOT,name),'utf8');

test('P07: WebGL Ripper is vendored with MIT notice, pinned engine and independent viewer',()=>{
  const license=read('extension/vendor/webglripper/LICENSE');
  assert.match(license,/MIT License/);
  assert.match(license,/Rilshrink/);
  assert.match(read('extension/vendor/webglripper/webglripper.js'),/WebGL Ripper - page engine/);
  assert.match(read('extension/vendor/webglripper/viewer.js'),/webglripper\.engine/);
  assert.equal(JSON.parse(read('extension/manifest.json')).version,'0.7.0');
});

test('P07: exclusive MAIN/ISOLATED scripts, no simultaneous Basic and Advanced hooks',()=>{
  const bg=read('extension/background.js');
  assert.match(bg,/advanced\s*\?\s*\['blob-hook\.js','vendor\/webglripper\/webglripper\.js','vendor\/webglripper\/viewer\.js'\]/);
  assert.match(bg,/advanced\s*\?\s*\['blob-bridge\.js','direct-page-bridge\.js','ripper-bridge\.js'\]/);
  assert.match(bg,/case 'SET_GPU_ENGINE'/);
  assert.match(bg,/await chrome\.tabs\.reload\(tabId\)/);
  assert.match(bg,/runAt:'document_start'/);
  assert.match(bg,/world:'MAIN'/);
});

test('P07: direct Ripper transport uses existing bounded Blender Bridge',()=>{
  const vendor=read('extension/vendor/webglripper/webglripper.js');
  const direct=read('extension/direct-bridge.js');
  const page=read('extension/direct-page-bridge.js');
  assert.match(vendor,/meshScoutWireGLB/);
  assert.match(vendor,/if \(!\/\\\.glb\$\/i\.test\(filename\)\)/);
  assert.match(vendor,/32 \* 1024 \* 1024/);
  assert.match(vendor,/256 \* 1024/);
  assert.match(vendor,/glb_compact/); // upstream option exists: adapter forces it off in ripper-bridge
  assert.match(page,/meshscout:ripper-direct/);
  assert.match(direct,/engine\.startsWith\('ripper'\)/);
  assert.equal(direct,read('extractor-extension/direct-bridge.js'),'Keep shared transport equal');
});

test('P07: command bridge requests uncompressed GLB and relays bounded progress',()=>{
  const pageEvents=[],windowEvents=[],listeners={};
  const chrome={runtime:{
    id:'ext-test',
    onMessage:{addListener:fn=>{listeners.onMessage=fn;}},
    sendMessage:async x=>{listeners.lastMessage=x;}
  }};
  const sandbox={
    chrome,JSON,CustomEvent:class {constructor(type,options){this.type=type;this.detail=options.detail;}},
    document:{
      dispatchEvent:e=>{pageEvents.push(e);},
      addEventListener:(type,fn)=>{listeners[type]=fn;}
    },
    window:{addEventListener:(type,fn)=>{windowEvents.push({type,fn});}}
  };
  vm.runInNewContext(read('extension/ripper-bridge.js'),sandbox,{filename:'ripper-bridge.js'});
  let replied=null;
  listeners.onMessage({type:'MESH_RIPPER_TRIGGER',action:'preview'},{id:'ext-test'},v=>replied=v);
  assert.equal(replied.ok,true);
  const cmd=JSON.parse(pageEvents.at(-1).detail);
  assert.equal(cmd.type,'capture');
  assert.equal(cmd.settings.show_preview,true);
  assert.equal(cmd.settings.glb_compact,false);
  assert.equal(cmd.settings.export_format,'glb');
  const handler=windowEvents.find(e=>e.type==='meshscout:ripper-direct').fn;
  handler({detail:{rid:'00000000-0000-4000-8000-000000000000',pick:true}});
  const pick=JSON.parse(pageEvents.at(-1).detail);
  assert.equal(pick.type,'pick');
  assert.equal(pick.settings.show_preview,false);
  assert.equal(pick.bridgeRid,'00000000-0000-4000-8000-000000000000');
  handler({detail:{rid:'INVALID',pick:false}});
  assert.equal(pageEvents.length,3,'Reject malformed direct request IDs');
});

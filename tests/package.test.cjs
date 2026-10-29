const test = require('node:test');
const assert = require('node:assert/strict');
const {Blob,TextEncoder,TextDecoder} = globalThis;
const {planGltf,planObj,planMtl,sameOrigin,uriAllowed} = require('../extension/package-core.js');
const {makeZip,zipFilename} = require('../extension/zip-store.js');

test('glTF graph collects BIN and image, rewrites URLs without tokens',()=>{
  const input={asset:{version:'2.0'},buffers:[{uri:'mesh.bin?token=SECRET',byteLength:44}],
    images:[{uri:'textures/albedo.png'},{uri:'data:image/png;base64,aaa'}]};
  const plan=planGltf(new TextEncoder().encode(JSON.stringify(input)),'https://site.test/viewer/scene.gltf?auth=TOPSECRET');
  assert.equal(plan.deps.length,2);
  assert.equal(plan.deps[0].url,'https://site.test/viewer/mesh.bin?token=SECRET');
  assert.ok(plan.deps[0].target.startsWith('assets/'));
  const after=JSON.parse(new TextDecoder().decode(plan.bytes));
  assert.equal(after.buffers[0].uri,plan.deps[0].target);
  assert.equal(after.images[1].uri,'data:image/png;base64,aaa');
  assert.ok(!JSON.stringify(after).includes('SECRET'));
});
test('glTF refuses non glTF JSON',()=>{
  assert.throws(()=>planGltf(new TextEncoder().encode('{"hello":"world"}'),'https://x.test/'),/валидный glTF/);
});
test('OBJ + MTL dependency path maps to valid locations',()=>{
  const scene=planObj(new TextEncoder().encode('mtllib mat/skin.mtl\nv 0 0 0\n'),'https://x.test/models/a.obj');
  assert.equal(scene.deps.length,1);
  assert.equal(scene.deps[0].target,'materials/001_skin.mtl');
  const mtl=planMtl(new TextEncoder().encode('newmtl skin\nmap_Kd diffuse.png\nmap_Bump -bm 0.5 normals.png'),'https://x.test/models/mat/skin.mtl');
  assert.equal(mtl.deps.length,2);
  assert.equal(mtl.deps[0].target,'textures/001_diffuse.png');
  assert.match(new TextDecoder().decode(mtl.bytes),/\.\.\/textures\/001_diffuse\.png/);
});
test('insecure URI blocked',()=>{
  for(const uri of ['data:image/png;base64,X','blob:https://test/x','//external.site/a.png','javascript:1','file:///etc/passwd'])
    assert.equal(uriAllowed(uri),false,uri);
  assert.equal(sameOrigin('https://a.test/x','https://a.test/y'),true);
  assert.equal(sameOrigin('https://a.test/x','https://b.test/y'),false);
});
test('ZIP maker constructs a valid archive with correct header and UTF-8 paths',async()=>{
  const blob=makeZip([{name:'scene.gltf',text:'{}'},{name:'textures/ёж.png',bytes:new Uint8Array([1,2,3,4])}]);
  assert.ok(blob instanceof Blob);
  const bytes=new Uint8Array(await blob.arrayBuffer());
  const view=new DataView(bytes.buffer);
  assert.equal(view.getUint32(0,true),0x04034b50);
  const end=bytes.length-22;
  assert.equal(view.getUint32(end,true),0x06054b50);
  assert.equal(view.getUint16(end+10,true),2);
  assert.equal(zipFilename('../evil/scene.gltf'),'evil/scene.gltf');
  assert.throws(()=>makeZip([{name:'same',text:'1'},{name:'same',text:'2'}]),/Повтор/);
});

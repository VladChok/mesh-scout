'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
require('../extractor-extension/bridge-core.js');
const bridge=globalThis.ExtractorBridge;
const enc=new TextEncoder();
const json=u=>enc.encode(JSON.stringify(u));
const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScL/nwAAAABJRU5ErkJggg==','base64');
const tri=Buffer.alloc(42); tri.writeFloatLE(0.5,0); tri.writeFloatLE(1.2,4);
const doc={asset:{version:'2.0'}, buffers:[{uri:'triangle.bin',byteLength:tri.length}],images:[{uri:'textures/albedo.png'}],meshes:[{primitives:[{attributes:{POSITION:0,TEXCOORD_0:1},indices:2,material:0}]}],materials:[{pbrMetallicRoughness:{baseColorTexture:{index:0}}}], textures:[{source:0}], scenes:[{nodes:[0]}], nodes:[{mesh:0}], scene:0};
function fakeResponse(url, data) {return {ok:true,status:200,url,headers:{get:()=>String(data.byteLength||data.length||0)},arrayBuffer:async()=>Uint8Array.from(data).buffer};}
function sourceFetcher(url,opts) {
 assert.equal(opts.credentials,'omit');
 const urls={
  'https://example.test/mesh.gltf':json(doc),
  'https://example.test/triangle.bin':tri,
  'https://example.test/textures/albedo.png':png,
  'https://example.test/mesh.obj':enc.encode('mtllib mesh.mtl\no Cube\nv 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n'),
  'https://example.test/mesh.mtl':enc.encode('newmtl M1\nmap_Kd tex.png\n'),
  'https://example.test/tex.png':png,
 };
 if(!urls[url]) throw new Error('Not mocked: '+url);
 return Promise.resolve(fakeResponse(url,urls[url]));
}
function glbBytes() {
 const b=Buffer.alloc(24);
 b.write('glTF'); b.writeUInt32LE(2,4);b.writeUInt32LE(b.length,8);b.writeUInt32LE(4,12);b.write('JSON',16);b.write('{}  ',20);
 return b;
}
test('GLB source bytes unchanged: no conversion, no recompression',async()=>{
 const bytes=glbBytes();
 const got=await bridge.collectModel({url:'https://example.test/asset.bin',format:'bin'},async(url,opts)=>fakeResponse(url,bytes));
 assert.equal(got.mainPath,'model.glb');
 assert.deepEqual(Buffer.from(got.files[0].bytes),bytes);
});
test('raw .bin with no header is rejected, not sent as triangles',async()=>{
 await assert.rejects(()=>bridge.collectModel({url:'https://example.test/raw.bin',format:'bin'},async(url)=>fakeResponse(url,tri)),/BIN-буфер/);
});
test('GLTF external BIN and PNG preserved byte for byte',async()=>{
 const got=await bridge.collectModel({url:'https://example.test/mesh.gltf',format:'gltf'},sourceFetcher);
 assert.equal(got.files.length,3);
 assert.equal(got.reportedTextures,1);
 const content=JSON.parse(new TextDecoder().decode(got.files[0].bytes));
 assert.equal(content.buffers[0].uri,got.files[1].path);
 assert.equal(content.images[0].uri,got.files[2].path);
 assert.deepEqual(Buffer.from(got.files[1].bytes),tri);
 assert.deepEqual(Buffer.from(got.files[2].bytes),png);
});
test('cross origin glTF dependency is blocked',async()=>{
 const bad={...doc,images:[{uri:'https://other.test/a.png'}]};
 await assert.rejects(()=>bridge.collectModel({url:'https://example.test/mesh.gltf',format:'gltf'},async(u,opts)=>fakeResponse(u,u.endsWith('.gltf')?json(bad):tri)),/другом домене/);
});
test('OBJ + MTL + PNG links preserved and texture bytes exact',async()=>{
 const got=await bridge.collectModel({url:'https://example.test/mesh.obj',format:'obj'},sourceFetcher);
 assert.equal(got.files.length,3);
 const obj=new TextDecoder().decode(got.files[0].bytes);
 const mtl=new TextDecoder().decode(got.files.find(f=>f.path.endsWith('.mtl')).bytes);
 assert.match(obj,/mtllib assets\/asset_001.mtl/);
 assert.match(mtl,/map_Kd asset_002.png/);
 assert.deepEqual(Buffer.from(got.files.find(f=>f.path.endsWith('.png')).bytes),png);
});
test('bridge requires 32+ char key',async()=>{
 await assert.rejects(()=>bridge.bridgeFetch('/health','abc'),/ключ/);
});
test('source fetches never include credentials',async()=>{
 const got=await bridge.collectModel({url:'https://example.test/mesh.gltf',format:'gltf'},sourceFetcher);
 assert.ok(got.files.length>0);
});
test('bridge upload protocol uses raw octet stream',async()=>{
 const glb=glbBytes();let count=0;const staged=[];
 const server=async(url,opts)=>{
  if(url.endsWith('/jobs') && opts.method==='POST') {
   const manifest=JSON.parse(opts.body);
   assert.equal(manifest.files.length,1);
   assert.equal(manifest.files[0].sha256.length,64);
  }
  if(url.includes('/files/')) {staged.push(Buffer.from(opts.body)); assert.equal(opts.headers['Content-Type'],'application/octet-stream');}
  if(url.endsWith('/jobs/') && opts.method==='GET') throw new Error('wrong URL');
  if(opts.method==='GET' && url.includes('/jobs/')) return {ok:true,status:200,text:async()=>JSON.stringify({status:'imported',meshes:1,images:1,materials:1})};
  count++;
  return {ok:true,status:200,text:async()=>JSON.stringify({ok:true})};
 };
 const bundle=await bridge.collectModel({url:'https://example.test/a.glb',format:'glb'},async (url)=>fakeResponse(url,glb));
 // transferToBlender uses the same fetcher for source and bridge calls
 const dual=async(url,opts)=> url.startsWith('http://127.0.0.1')?server(url,opts):fakeResponse(url,glb);
 const receipt=await bridge.transferToBlender({url:'https://example.test/a.glb',format:'glb'},'b'.repeat(64),dual);
 assert.equal(receipt.meshes,1);
 assert.deepEqual(staged,[glb]);
 assert.equal(count,3);
});

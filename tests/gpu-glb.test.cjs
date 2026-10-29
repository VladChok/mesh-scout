'use strict';
const test=require('node:test');const assert=require('node:assert/strict');
const {write}=require('../extension/gpu-glb.js');
function parse(result){
 const b=result.arrayBuffer,dv=new DataView(b),bytes=new Uint8Array(b);
 assert.equal(dv.getUint32(0,true),0x46546c67);
 assert.equal(dv.getUint32(4,true),2);
 assert.equal(dv.getUint32(8,true),b.byteLength);
 const jsonLength=dv.getUint32(12,true);
 assert.equal(dv.getUint32(16,true),0x4e4f534a);
 const json=JSON.parse(new TextDecoder().decode(bytes.slice(20,20+jsonLength)));
 const binStart=20+jsonLength;
 assert.equal(dv.getUint32(binStart+4,true),0x004e4942);
 const binLength=dv.getUint32(binStart,true);
 assert.equal(dv.getUint32(8,true),binStart+8+binLength);
 return {json,bytes,binStart,binLength};
}
test('GLB geometry is structurally valid, aligned, includes color and metadata',()=>{
 const input={positions:new Float32Array([0,0,0,1,0,0,0,2,0]),indices:[0,1,2],
 uvs:[0,0,1,0,0,1],normals:[0,0,1,0,0,1,0,0,1],color:[.1,.8,.5,1],
 matrix:[1,0,0,0,0,1,0,0,0,0,1,0,2,3,4,1]};
 const res=write([input],{source:'https://example.com/asset'});
 const {json}=parse(res);
 assert.equal(json.meshes.length,1);
 assert.equal(json.accessors.length,4);
 assert.equal(json.accessors[0].type,'VEC3');
 assert.deepEqual(json.accessors[0].min,[0,0,0]);
 assert.deepEqual(json.accessors[0].max,[1,2,0]);
 assert.deepEqual(json.nodes[0].matrix.slice(12,15),[2,3,4]);
 assert.deepEqual(json.materials[0].pbrMetallicRoughness.baseColorFactor,[.1,.8,.5,1]);
 assert.equal(json.extras.source,'https://example.com/asset');
 for(const bv of json.bufferViews)assert.equal(bv.byteOffset%4,0);
 assert.deepEqual(res.stats.meshes,1);assert.equal(res.stats.triangles,1);
});
test('vertex colors, 32bit indices and 2 meshes',()=>{
 const positions=new Float32Array(66000*3);
 for(let i=0;i<66000;i++)positions[i*3]=i/1000;
 const res=write([
 {positions,indices:[0,65999,1],colors:new Array(66000*4).fill(1)},
 {positions:[0,0,0,0,1,0,1,0,0],indices:[0,1,2]}
 ]);
 const {json}=parse(res);assert.equal(json.meshes.length,2);
 assert.equal(json.accessors[1].componentType,5125);
 assert.ok('COLOR_0' in json.meshes[0].primitives[0].attributes);
 assert.equal(json.materials.length,1);
});
test('invalid vertices and unsupported empty input rejected',()=>{
 assert.throws(()=>write([]),/No WebGL/);
 assert.throws(()=>write([{positions:[0,0,NaN,1,0,0,0,1,0],indices:[0,1,2]}]),/Invalid position/);
 assert.throws(()=>write([{positions:[0,0,0,1,0,0,0,1,0],indices:[0,8,2]}]),/Index out of range/);
});

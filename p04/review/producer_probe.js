'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
function api(file){
 const source=fs.readFileSync(file,'utf8');
 function fn(name){const at=source.indexOf('function '+name+'(');assert.ok(at>=0);let end=source.indexOf('\nfunction ',at+1),asyncEnd=source.indexOf('\nasync function ',at+1);if(asyncEnd>=0&&(end<0||asyncEnd<end))end=asyncEnd;return source.slice(at,end);}
 const context={Blob,TextEncoder,Float32Array,Uint32Array,Uint16Array,Uint8Array,Int32Array,ArrayBuffer,DataView,Map,Set,Math,native:{Blob,TextEncoder,stringify:JSON.stringify},engineVersion:'1.3.2',pad:n=>String(n)};
 vm.createContext(context);vm.runInContext('const GLB_FLOAT=5126,GLB_UNSIGNED_SHORT=5123,GLB_UNSIGNED_INT=5125,GLB_SHORT=5122,GLB_BYTE=5120,GLB_UNSIGNED_BYTE=5121,GLB_ARRAY_BUFFER=34962,GLB_ELEMENT_ARRAY_BUFFER=34963;\n'+['dedupeRows','gatherRows','weldVertices','gltfCamera','buildGLB'].map(fn).join('\n')+'\nthis.build=buildGLB;',context);
 return context.build;
}
function mesh(offset,png){return {name:'Owned'+offset,positions:Float32Array.from([offset,0,0,offset+1,0,0,offset,1,0]),normals:Float32Array.from([0,0,1,0,0,1,0,0,1]),uvs:Float32Array.from([0,0,1,0,0,1]),triangles:Uint32Array.from([0,1,2]),vertexCount:3,triangleCount:1,material:{name:'Owned',color:[1,1,1,1],slots:[{slot:'map_Kd',entry:{index:0,png:{blob:new Blob([png]),opaque:true}}}]}};}
function decode(raw){const data=Buffer.from(raw),size=data.readUInt32LE(12);return {doc:JSON.parse(data.subarray(20,20+size).toString()),bin:data.subarray(28+size)};}
(async()=>{
 const original=api(process.argv[2]),overlay=api(process.argv[3]),png=fs.readFileSync(process.argv[4]);
 for(const offset of [null,[12,-3,4]]){
  const extras={source:'http://127.0.0.1/owned',capturedAt:'2026-11-07T00:00:00.000Z',offset};
  const first=decode(await original([mesh(0,png),mesh(3,png)],true,structuredClone(extras)).arrayBuffer());
  const second=decode(await overlay([mesh(0,png),mesh(3,png)],true,structuredClone(extras)).arrayBuffer());
  assert.deepEqual(second.bin,first.bin);assert.deepEqual(first.doc.asset.extras,extras);assert.deepEqual(second.doc.scenes[0].extras,extras);
  assert.equal(Object.hasOwn(second.doc.asset,'extras'),false);delete first.doc.asset.extras;delete second.doc.scenes[0].extras;
  assert.deepEqual(second.doc,first.doc,'Only inert metadata location may change');
 }
 process.stdout.write('PAIRED_REAL_WRITER_METADATA_ONLY_PASS\n');
})().catch(e=>{process.stderr.write(e.stack+'\n');process.exitCode=1;});

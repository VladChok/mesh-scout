// Execute both actual writers; compare semantic document and raw BIN bytes.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const repo=path.resolve(__dirname,'../..');
async function encode(file){
 const source=fs.readFileSync(file,'utf8');
 const extract=name=>{const at=source.indexOf('function '+name+'(');assert(at>=0);let end=source.indexOf('\nfunction ',at+1),a=source.indexOf('\nasync function ',at+1);if(a>=0&&(end<0||a<end))end=a;return source.slice(at,end);};
 const ctx={Blob,TextEncoder,Float32Array,Uint32Array,Uint16Array,Uint8Array,Int32Array,ArrayBuffer,DataView,Map,Set,Math,
  native:{Blob,TextEncoder,stringify:JSON.stringify},engineVersion:'1.3.2',pad:n=>String(n)};vm.createContext(ctx);
 vm.runInContext('const GLB_FLOAT=5126,GLB_UNSIGNED_SHORT=5123,GLB_UNSIGNED_INT=5125,GLB_SHORT=5122,GLB_BYTE=5120,GLB_UNSIGNED_BYTE=5121,GLB_ARRAY_BUFFER=34962,GLB_ELEMENT_ARRAY_BUFFER=34963;\n'+['dedupeRows','gatherRows','weldVertices','gltfCamera','buildGLB'].map(extract).join('\n')+'\nthis.api={buildGLB};',ctx);
 const c=require(path.join(repo,'p09/tests/p096_fixtures.js')).cube();
 const mesh={name:c.name,positions:Float32Array.from(c.positions),normals:Float32Array.from(c.normals),uvs:Float32Array.from(c.uvs),
  triangles:Uint32Array.from(c.indices),vertexCount:24,triangleCount:12,
  material:{name:'Owned',color:[1,1,1,1],slots:[{slot:'map_Kd',entry:{index:0,png:{blob:new Blob([fs.readFileSync(path.join(repo,'demo/textures/albedo.png'))]),opaque:true}}}]}};
 const raw=Buffer.from(await ctx.api.buildGLB([mesh],true,{source:'owned-fixture',capturedAt:'fixed',offset:null},{}).arrayBuffer());
 const length=raw.readUInt32LE(12);return {doc:JSON.parse(raw.subarray(20,20+length)),bin:raw.subarray(28+length)};
}
(async()=>{const a=await encode(process.argv[2]),b=await encode(process.argv[3]);assert.deepEqual(b.doc.scenes[0].extras,a.doc.asset.extras);
 delete a.doc.asset.extras;delete b.doc.scenes[0].extras;assert.deepEqual(b.doc,a.doc);assert(a.bin.equals(b.bin));console.log('PROVENANCE_ONLY_IDENTICAL_BIN');})().catch(e=>{console.error(e);process.exitCode=1;});

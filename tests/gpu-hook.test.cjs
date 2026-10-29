'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const {write}=require('../extension/gpu-glb.js');
const {Blob}=require('node:buffer');

function makeHarness(){
  const fired=[],generated=new Map(),downloads=[];
  let seq=0;
  class FakeEventTarget{
    constructor(){this.handlers=new Map();}
    addEventListener(t,h){const a=this.handlers.get(t)||[];a.push(h);this.handlers.set(t,a);}
    dispatchEvent(e){for(const h of this.handlers.get(e.type)||[])h(e);}
  }
  class FakeWebGL{
    constructor(){
      this.ARRAY_BUFFER=34962;this.ELEMENT_ARRAY_BUFFER=34963;
      this.TRIANGLES=4;this.TRIANGLE_STRIP=5;this.TRIANGLE_FAN=6;
      this.UNSIGNED_SHORT=5123;this.FLOAT=5126;this.ACTIVE_ATTRIBUTES=35721;
    }
    bindBuffer(){}
    bufferData(){}
    bufferSubData(){}
    enableVertexAttribArray(){}
    disableVertexAttribArray(){}
    vertexAttribPointer(){}
    vertexAttribIPointer(){}
    useProgram(){}
    getUniformLocation(_p,name){return {name};}
    uniformMatrix4fv(){}
    uniform4fv(){}
    uniform3fv(){}
    uniform1fv(){}
    uniform3f(){}
    uniform4f(){}
    getProgramParameter(_p,_param){return 2;}
    getActiveAttrib(_p,i){return {name:i===0?'a_position':'a_normal'};}
    getAttribLocation(_p,name){return name==='a_position'?0:1;}
    getExtension(){return null;}
    drawElements(){}
    drawArrays(){}
  }
  const window=new FakeEventTarget();
  window.WebGLRenderingContext=FakeWebGL;
  window.WebGL2RenderingContext=undefined;
  window.requestAnimationFrame=fn=>{window.__frame=fn;return 1;};
  const URL={createObjectURL(blob){const k='blob:mock/'+(++seq);generated.set(k,blob);return k;},revokeObjectURL(){}};
  const document={body:{appendChild(){}},createElement(){return {style:{},click(){downloads.push(this);},remove(){}};}};
  const sandbox={window,document,URL,location:{hostname:'example.com',origin:'https://example.com',pathname:'/3d'},
    Blob,Set,Map,WeakMap,WeakSet,ArrayBuffer,DataView,Uint8Array,Float32Array,
    TextEncoder,setTimeout:(fn,ms)=>{const t=setTimeout(fn,ms);if(ms>=5000)t.unref?.();return t;},clearTimeout,Date,Math,Number,console,CustomEvent:class{constructor(type,{detail}){this.type=type;this.detail=detail;}},
    Event:class{constructor(type){this.type=type;}},MeshScoutGLB:{write}};
  vm.runInNewContext(fs.readFileSync(require.resolve('../extension/gpu-hook.js'),'utf8'),sandbox);
  window.addEventListener('meshscout:gpu-result',e=>fired.push(e.detail));
  return {window,gl:new FakeWebGL(),fired,downloads,generated};
}

test('WebGL drawElements data is exported to GLB without a source model file',async()=>{
 const {window,gl,fired,downloads,generated}=makeHarness();
 const program={},position={},normal={},elements={};
 gl.useProgram(program);
 gl.bindBuffer(gl.ARRAY_BUFFER,position);
 gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,0,0,1,0,0,0,1,0]),0);
 gl.enableVertexAttribArray(0);
 gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,0);
 gl.bindBuffer(gl.ARRAY_BUFFER,normal);
 gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,0,1,0,0,1,0,0,1]),0);
 gl.enableVertexAttribArray(1);
 gl.vertexAttribPointer(1,3,gl.FLOAT,false,0,0);
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,elements);
 gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array([0,1,2]),0);
 const mat=gl.getUniformLocation(program,'modelMatrix');
 gl.uniformMatrix4fv(mat,false,new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,3,0,0,1]));
 gl.uniform4fv(gl.getUniformLocation(program,'diffuse'),new Float32Array([0.2,0.7,0.4,1]));
 window.dispatchEvent({type:'meshscout:gpu-request'});
 gl.drawElements(gl.TRIANGLES,3,gl.UNSIGNED_SHORT,0);
 await new Promise(resolve=>setTimeout(resolve,550));
 assert.ok(fired.some(x=>x.status==='armed'),JSON.stringify(fired));
 assert.ok(fired.some(x=>x.status==='saved'),JSON.stringify(fired));
 assert.equal(downloads.length,1);
 const blob=generated.get(downloads[0].href);assert.ok(blob);
 const buffer=Buffer.from(await blob.arrayBuffer());assert.equal(buffer.subarray(0,4).toString('ascii'),'glTF');
 const len=buffer.readUInt32LE(12),gltf=JSON.parse(buffer.subarray(20,20+len).toString());
 assert.equal(gltf.meshes.length,1);
 assert.deepEqual(gltf.nodes[0].matrix.slice(12,15),[3,0,0]);
 assert.equal(gltf.accessors[0].count,3);
 assert.equal(gltf.meshes[0].primitives[0].attributes.NORMAL,2);
});

test('empty GPU capture returns status empty without downloads',async()=>{
 const {window,fired,downloads}=makeHarness();
 window.dispatchEvent({type:'meshscout:gpu-request'});
 window.dispatchEvent({type:'meshscout:stop'});
 await new Promise(r=>setTimeout(r,15));
 assert.equal(downloads.length,0);
 assert.ok(fired.some(x=>x.status==='armed'));
});

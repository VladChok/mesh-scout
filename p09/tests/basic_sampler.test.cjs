'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../payload/extension/gpu-hook.js'),'utf8');
const start=source.indexOf('function textureFor(s)');
const end=source.indexOf('\n  function extract(',start);
assert.ok(start>=0&&end>start);
const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScL/nwAAAABJRU5ErkJggg==','base64');
function run(names,{size=1,budget=0}={}){
  const state={framebuffer:'original',pack:4,reads:0,deleted:0};
  const gl={ACTIVE_UNIFORMS:1,SAMPLER_2D:2,FRAMEBUFFER_BINDING:3,PACK_ALIGNMENT:4,FRAMEBUFFER:5,COLOR_ATTACHMENT0:6,TEXTURE_2D:7,FRAMEBUFFER_COMPLETE:8,RGBA:9,UNSIGNED_BYTE:10,
    getProgramParameter:()=>names.length,getActiveUniform:(_p,i)=>({name:names[i],type:2,size}),getUniformLocation:(_p,name)=>({name}),getUniform:()=>0,
    getParameter:k=>k===3?state.framebuffer:state.pack,createFramebuffer:()=>({temporary:true}),bindFramebuffer:(_t,v)=>{state.framebuffer=v;},
    framebufferTexture2D:()=>{},checkFramebufferStatus:()=>8,pixelStorei:(_k,v)=>{state.pack=v;},deleteFramebuffer:()=>{state.deleted++;},
    readPixels:(_x,_y,_w,_h,_f,_t,pixels)=>{state.reads++;pixels.set([255,128,64,255]);}};
  const texture={},capture={textureBytes:budget};
  const context={capture,Uint8Array,Uint8ClampedArray,atob:s=>Buffer.from(s,'base64').toString('binary'),
    ImageData:class {constructor(pixels,width,height){this.data=pixels;this.width=width;this.height=height;}},
    document:{createElement:()=>({getContext:()=>({putImageData:image=>assert.deepEqual(Array.from(image.data),[255,128,64,255])}),toDataURL:()=> 'data:image/png;base64,'+png.toString('base64')})}};
  const fn=vm.runInNewContext('('+source.slice(start,end)+')',context);
  const out=fn({gl,program:{},textures:new Map([[0,texture]]),textureSizes:new WeakMap([[texture,{width:1,height:1}]])});
  return {out,state,capture};
}
test('Basic reads one explicit BaseColor sampler including baseColor, with exact readback PNG bytes',()=>{
  for(const name of ['baseColor','uBaseColor','u_baseColor','baseColorTexture','albedo','diffuseMap','map']){
    const {out,state,capture}=run([name]);
    assert.ok(out.png,name);assert.deepEqual(Buffer.from(out.png),png);
    assert.equal(state.reads,1);assert.equal(state.deleted,1);assert.equal(state.framebuffer,'original');assert.equal(state.pack,4);assert.equal(capture.textureBytes,4);
  }
});
test('Basic still refuses unknown sampler semantics, multiple samplers and arrays',()=>{
  for(const [names,options] of [[['normalMap'],{}],[['texture0'],{}],[['baseColor','normalMap'],{}],[['baseColor'],{size:2}]]){
    const {out,state}=run(names,options);assert.equal(out.png,undefined);assert.match(out.warning,/Unverified sampler semantics/);assert.equal(state.reads,0);
  }
});
test('Basic refuses readback when the existing per-frame texture budget is exceeded',()=>{
  const {out,state}=run(['baseColor'],{budget:16*1024*1024});assert.equal(out.png,undefined);assert.match(out.warning,/budget/);assert.equal(state.reads,0);
});

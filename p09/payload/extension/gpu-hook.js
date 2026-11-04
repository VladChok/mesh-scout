/* Mesh Scout v0.3 — opt-in WebGL1/WebGL2 buffer & draw-call recorder.
   Captures visible triangles/UVs/normals/colors and reconstructs a GLB.
   Does NOT bypass auth, reconstruct source rigs, animations or GPU-only resources.
   Loaded in MAIN world at document_start on sites armed by the user. */
(() => {
  'use strict';
  if (window.__meshScoutGpuInstalled) return;
  Object.defineProperty(window,'__meshScoutGpuInstalled',{value:true});
  const MAX_BUFFER=48*1024*1024,MAX_MEMORY=192*1024*1024;
  const MAX_VERTICES=420000,MAX_DRAWS=230;
  const states=new WeakMap(),contexts=new Set(),identifiers=new WeakMap();
  let active=true,nextId=1, capture=null;
  const extensions=new WeakSet();
  const nativeRAF=window.requestAnimationFrame;
  function signal(detail){window.dispatchEvent(new CustomEvent('meshscout:gpu-result',{detail}));}
  function sid(object){if(!object)return 'none';if(!identifiers.has(object))identifiers.set(object,++nextId);return identifiers.get(object);}
  function createState(gl){
    const defaultVAO={attrs:new Map(),elementBuffer:null};
    return {gl,defaultVAO,vao:defaultVAO,vaoMap:new WeakMap(),buffers:new WeakMap(),
      arrayBuffer:null,program:null,locationInfo:new WeakMap(),uniforms:new WeakMap(),
      textureUnit:0,textures:new Map(),programAttrs:new WeakMap(),used:0,ignoredBuffers:0};
  }
  function state(gl){
    let s=states.get(gl);
    if(!s){s=createState(gl);states.set(gl,s);contexts.add(gl);}
    return s;
  }
  function bytes(value){
    if(value instanceof ArrayBuffer)return new Uint8Array(value.slice(0));
    if(ArrayBuffer.isView(value))return new Uint8Array(value.buffer,value.byteOffset,value.byteLength).slice();
    return null;
  }
  function bound(s,target){
    return target===s.gl.ARRAY_BUFFER?s.arrayBuffer:target===s.gl.ELEMENT_ARRAY_BUFFER?s.vao.elementBuffer:null;
  }
  function trackBufferData(s,target,source,srcOffset=0,length){
    const buffer=bound(s,target);if(!buffer)return;
    let data=bytes(source);
    if(typeof source==='number' && Number.isSafeInteger(source) && source>=0 && source<=MAX_BUFFER){
      data=new Uint8Array(source); // bufferData(target, byteLength, usage) + bufferSubData later
    }else if(data && ArrayBuffer.isView(source) && (srcOffset || length!==undefined)){
      const elem=source.BYTES_PER_ELEMENT || 1;
      const start=Math.max(0,Number(srcOffset)||0)*elem;
      const end=length===undefined?data.length:start+Math.max(0,Number(length)||0)*elem;
      data=data.slice(start,Math.min(end,data.length));
    }
    const prev=s.buffers.get(buffer);
    if(prev?.data)s.used-=prev.data.byteLength;
    if(!data||data.byteLength>MAX_BUFFER||s.used+data.byteLength>MAX_MEMORY){
      s.buffers.set(buffer,{data:null});s.ignoredBuffers++;return;
    }
    s.buffers.set(buffer,{data});s.used+=data.byteLength;
  }
  function trackBufferSubData(s,target,offset,source,srcOffset=0,length){
    const buffer=bound(s,target);if(!buffer)return;
    const old=s.buffers.get(buffer);if(!old?.data)return;
    let data=bytes(source);if(!data)return;
    // WebGL2 overload: srcOffset/length are in typed array elements.
    if(ArrayBuffer.isView(source) && (srcOffset||length!==undefined)){
      const start=Math.max(0,srcOffset|0)*source.BYTES_PER_ELEMENT;
      const end=length===undefined?data.length:start+Math.max(0,length|0)*source.BYTES_PER_ELEMENT;
      data=data.subarray(start,Math.min(end,data.length));
    }
    if(!Number.isInteger(offset)||offset<0||offset+data.length>old.data.length)return;
    old.data.set(data,offset);
  }
  function vao(s,object){
    if(!object)return s.defaultVAO;
    let v=s.vaoMap.get(object);
    if(!v){v={attrs:new Map(),elementBuffer:null};s.vaoMap.set(object,v);}
    return v;
  }
  function attrNames(s){
    const program=s.program;
    if(!program)return new Map();
    if(s.programAttrs.has(program))return s.programAttrs.get(program);
    const attrs=new Map();
    try{
      const count=Math.min(32,s.gl.getProgramParameter(program,s.gl.ACTIVE_ATTRIBUTES)||0);
      for(let i=0;i<count;i++){
        const info=s.gl.getActiveAttrib(program,i);
        if(info){const location=s.gl.getAttribLocation(program,info.name);if(location>=0)attrs.set(location,info.name);}
      }
    }catch(_){}
    s.programAttrs.set(program,attrs);return attrs;
  }
  function chooseAttr(s,re,fallback){
    const names=attrNames(s),list=[...s.vao.attrs.entries()]
      .filter(([,a])=>a.enabled && a.buffer && s.buffers.get(a.buffer)?.data);
    const match=list.find(([index])=>re.test(names.get(index)||''));
    return match?match[1]:(fallback?list.find(([,a])=>fallback(a))?.[1]:null);
  }
  function halfToFloat(h){
    const sign=(h&0x8000)?-1:1, exponent=(h>>>10)&31, fraction=h&1023;
    if(exponent===0)return sign*Math.pow(2,-14)*fraction/1024;
    if(exponent===31)return fraction?NaN:sign*Infinity;
    return sign*Math.pow(2,exponent-15)*(1+fraction/1024);
  }
  function typeDetails(gl,type){
    switch(type){
      case 0x1400:return [1,'getInt8',127]; // BYTE
      case 0x1401:return [1,'getUint8',255]; // UNSIGNED_BYTE
      case 0x1402:return [2,'getInt16',32767];
      case 0x1403:return [2,'getUint16',65535];
      case 0x1404:return [4,'getInt32',2147483647];
      case 0x1405:return [4,'getUint32',4294967295];
      case 0x1406:return [4,'getFloat32',0];
      case 0x140B:return [2,'half',0];
      default:return null;
    }
  }
  function reader(s,a){
    if(!a)return null;
    const rec=s.buffers.get(a.buffer),spec=typeDetails(s.gl,a.type);
    if(!rec?.data||!spec||a.size<1||a.size>4)return null;
    const [unit,method,max]=spec;
    const stride=a.stride||a.size*unit;
    if(!Number.isInteger(stride)||stride<unit*a.size || stride>2048 ||a.offset<0)return null;
    const dv=new DataView(rec.data.buffer,rec.data.byteOffset,rec.data.byteLength);
    return index=>{
      const offset=a.offset+index*stride;
      if(offset<0||offset+a.size*unit>dv.byteLength)return null;
      const row=[];
      for(let i=0;i<a.size;i++){
        let v=method==='half'?halfToFloat(dv.getUint16(offset+i*unit,true)):dv[method](offset+i*unit,true);
        if(a.normalized && max){
          v=method.includes('Int')?Math.max(-1,v/max):v/max;
        }
        if(!Number.isFinite(v))return null;
        row.push(v);
      }
      return row;
    };
  }
  function readIndices(s,mode,count,type,offset,first=0){
    if(count<3||count>MAX_VERTICES*3)return null;
    const gl=s.gl;let input=[];
    if(type!==null){
      const spec=typeDetails(gl,type),rec=s.buffers.get(s.vao.elementBuffer);
      if(!spec||!rec?.data||![0x1401,0x1403,0x1405].includes(type))return null;
      const [size,method]=spec;
      if(offset<0||offset+count*size>rec.data.byteLength||offset%size!==0)return null;
      const dv=new DataView(rec.data.buffer,rec.data.byteOffset,rec.data.byteLength);
      for(let i=0;i<count;i++)input.push(dv[method](offset+i*size,true));
    }else{
      if(first<0||first+count>MAX_VERTICES*3)return null;
      for(let i=0;i<count;i++)input.push(first+i);
    }
    const out=[];
    if(mode===gl.TRIANGLES){
      for(let i=0;i+2<input.length;i+=3){
        const a=input[i],b=input[i+1],c=input[i+2];if(a!==b&&b!==c&&c!==a)out.push(a,b,c);
      }
    }else if(mode===gl.TRIANGLE_STRIP){
      for(let i=0;i+2<input.length;i++){
        const a=input[i],b=input[i+1],c=input[i+2];if(a!==b&&b!==c&&c!==a){
          if(i%2)out.push(b,a,c);else out.push(a,b,c);
        }
      }
    }else if(mode===gl.TRIANGLE_FAN){
      for(let i=1;i+1<input.length;i++){
        const a=input[0],b=input[i],c=input[i+1];if(a!==b&&b!==c&&c!==a)out.push(a,b,c);
      }
    }else{return null;}
    return out.length?out:null;
  }
  function uniform(s,regex){
    const m=s.program && s.uniforms.get(s.program);
    if(!m)return null;
    // Prefer exact names in order, and reject array suffixes.
    for(const [name,v] of m)if(regex.test(name)&&v.length)return v;
    return null;
  }
  function matrix(s){
    const preferred=uniform(s,/^(?:modelMatrix|uModelMatrix|u_ModelMatrix|model|uModel|u_Model|worldMatrix|uWorld|u_World|unity_ObjectToWorld|u_world|world)$/i);
    if(preferred?.length===16)return {data:preferred};
    const fallback=uniform(s,/^(?:modelViewMatrix|uModelViewMatrix|u_ModelViewMatrix|uMVMatrix|modelView|u_modelView)$/i);
    if(fallback?.length===16)return {data:fallback,warning:'ModelView matrix used; objects are in camera coordinates.'};
    return {data:null};
  }
  function getColor(s){
    const u=uniform(s,/^(?:diffuse|diffuseColor|uDiffuse|color|uColor|u_color|baseColor|baseColorFactor|uBaseColor|materialColor)$/i);
    if(u&&u.length>=3)return [Number(u[0]),Number(u[1]),Number(u[2]),u.length>3?Number(u[3]):1];
    return [0.83,0.89,0.93,1];
  }
  function textureFor(s){
    const gl=s.gl;
    if(!s.program)return null;
    const samplers=[];
    for(let i=0;i<Math.min(64,gl.getProgramParameter(s.program,gl.ACTIVE_UNIFORMS)||0);i++){
      const u=gl.getActiveUniform(s.program,i);
      if(u?.type===gl.SAMPLER_2D)samplers.push(u);
    }
    if(!samplers.length)return null;
    if(samplers.length!==1||samplers[0].size!==1||!/^(?:u_?)?(?:albedo|baseColor|baseColorTexture|diffuseMap|map)$/i.test(samplers[0].name))return {warning:'Unverified sampler semantics; texture not assigned.'};
    const loc=gl.getUniformLocation(s.program,samplers[0].name);
    const unit=gl.getUniform(s.program,loc),tex=s.textures.get(unit);
    if(!tex)return {warning:'Sampler texture unavailable.'};
    const record=s.textureSizes?.get(tex);
    if(!record||record.width*record.height*4>8*1024*1024||record.width>4096||record.height>4096)return {warning:'Texture unsupported or exceeds 8 MiB / 4096 px.'};
    if(capture.textureBytes+record.width*record.height*4>16*1024*1024)return {warning:'Frame texture budget 16 MiB exceeded.'};
    const fb=gl.getParameter(gl.FRAMEBUFFER_BINDING),pack=gl.getParameter(gl.PACK_ALIGNMENT);
    const read=typeof gl.READ_FRAMEBUFFER_BINDING==='number'?gl.getParameter(gl.READ_FRAMEBUFFER_BINDING):null;
    const pixelState=[];
    for(const key of ['PACK_ROW_LENGTH','PACK_SKIP_ROWS','PACK_SKIP_PIXELS'])if(typeof gl[key]==='number'){pixelState.push([gl[key],gl.getParameter(gl[key])]);gl.pixelStorei(gl[key],0);}
    const packBuffer=typeof gl.PIXEL_PACK_BUFFER_BINDING==='number'?gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING):null;
    if(typeof gl.PIXEL_PACK_BUFFER==='number')gl.bindBuffer(gl.PIXEL_PACK_BUFFER,null);
    const tmp=gl.createFramebuffer();
    try{
      gl.bindFramebuffer(gl.FRAMEBUFFER,tmp);
      gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,tex,0);
      if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)return {warning:'Texture not framebuffer-readable.'};
      const pixels=new Uint8Array(record.width*record.height*4);
      gl.pixelStorei(gl.PACK_ALIGNMENT,1);
      gl.readPixels(0,0,record.width,record.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
      const canvas=document.createElement('canvas');canvas.width=record.width;canvas.height=record.height;
      const ctx=canvas.getContext('2d');ctx.putImageData(new ImageData(new Uint8ClampedArray(pixels.buffer),record.width,record.height),0,0);
      capture.textureBytes+=pixels.length;
      const raw=atob(canvas.toDataURL('image/png').split(',')[1]);
      return {png:Uint8Array.from(raw,c=>c.charCodeAt(0)),warning:'GPU reconstruction: albedo sampler only; shader lighting, skin, animation and instancing unsupported.'};
    }catch(_){return {warning:'Texture readback denied or unsupported.'};}
    finally{
      gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
      if(typeof gl.READ_FRAMEBUFFER==='number')gl.bindFramebuffer(gl.READ_FRAMEBUFFER,read);
      gl.pixelStorei(gl.PACK_ALIGNMENT,pack);for(const [key,value] of pixelState)gl.pixelStorei(key,value);
      if(typeof gl.PIXEL_PACK_BUFFER==='number')gl.bindBuffer(gl.PIXEL_PACK_BUFFER,packBuffer);gl.deleteFramebuffer(tmp);
    }
  }
  function extract(s,mode,count,type,offset,first){
    const gl=s.gl;
    const pos=chooseAttr(s,/^(?:a_?)?(?:in_?)?(?:position\d*|vertexPosition|pos|aPos|POSITION\d*)$/i,a=>a.size>=3);
    if(!pos||pos.size<2)return null;
    const getPos=reader(s,pos);if(!getPos)return null;
    const normal=chooseAttr(s,/(?:normal|norm)$/i),uv=chooseAttr(s,/(?:^uv$|uv\d*|texcoord|tex_coord|texturecoord|a_uv)/i);
    const color=chooseAttr(s,/(?:color|colour|col)$/i);
    const getNormal=normal?reader(s,normal):null,getUv=uv?reader(s,uv):null,getVertColor=color?reader(s,color):null;
    const original=readIndices(s,mode,count,type,offset,first);
    if(!original)return null;
    const unique=new Map(),indices=[];
    const positions=[],normals=[],uvs=[],colors=[];
    let normalOK=!!getNormal,uvOK=!!getUv,colorOK=!!getVertColor;
    for(const i of original){
      if(!unique.has(i)){
        if(unique.size>=MAX_VERTICES)return null;
        const p=getPos(i);if(!p)return null;
        unique.set(i,unique.size);positions.push(p[0],p[1],p[2]??0);
        const n=getNormal&&getNormal(i);if(n&&n.length>=3)normals.push(...n.slice(0,3));else normalOK=false;
        const t=getUv&&getUv(i);if(t&&t.length>=2)uvs.push(t[0],t[1]);else uvOK=false;
        const c=getVertColor&&getVertColor(i);if(c&&c.length>=3)colors.push(c[0],c[1],c[2],c[3]??1);else colorOK=false;
      }
      indices.push(unique.get(i));
    }
    const mat=matrix(s);
    const texture=uvOK?textureFor(s):null;
    return {positions,indices,normals:normalOK?normals:null,uvs:uvOK?uvs:null,colors:colorOK?colors:null,
      matrix:mat.data,color:getColor(s),texture:texture?.png,warning:[mat.warning,texture?.warning].filter(Boolean).join(' '),name:`webgl_${sid(gl)}_draw_${capture.draws+1}`};
  }
  function onDraw(gl,mode,count,type,offset,first){
    if(!capture?.armed||!active||capture.finished)return;
    const s=state(gl);
    if(capture.draws>=MAX_DRAWS||capture.vertices>=MAX_VERTICES)return;
    if(![gl.TRIANGLES,gl.TRIANGLE_STRIP,gl.TRIANGLE_FAN].includes(mode))return;
    try{
      const mesh=extract(s,mode,count,type,offset,first);
      if(!mesh)return;
      const modelKey=(mesh.matrix||[]).map(n=>Number(n).toFixed(3)).join(',');
      // Skips redraws from adjacent rAF frames or depth passes. Different transforms remain distinct.
      const posBuffer=chooseAttr(s,/^(?:a_?)?(?:in_?)?(?:position\d*|vertexPosition|pos|aPos|POSITION\d*)$/i,a=>a.size>=3)?.buffer;
      const sig=`${sid(s.vao)}|${sid(posBuffer)}|${sid(s.vao.elementBuffer)}|${sid(s.program)}|${mode}|${count}|${offset}|${first}|${mesh.positions.length}|${modelKey}`;
      if(capture.signatures.has(sig))return;
      capture.signatures.add(sig);
      capture.meshes.push(mesh);capture.draws++;capture.vertices+=mesh.positions.length/3;
      if(!capture.firstDrawAt){capture.firstDrawAt=Date.now();
        capture.fallback=setTimeout(()=>finish('timer'),400);
      }
    }catch(e){capture.errors++;}
  }
  function saveBlob(output){
    const url=URL.createObjectURL(new Blob([output.arrayBuffer],{type:'model/gltf-binary'}));
    const host=location.hostname.replace(/[^a-z0-9._-]/gi,'_').slice(0,45)||'page';
    const stamp=new Date().toISOString().replace(/[:.]/g,'-').slice(0,19);
    const filename=`mesh-scout-gpu-${host}-${stamp}.glb`;
    const a=document.createElement('a');a.download=filename;a.href=url;a.style.display='none';
    (document.body||document.documentElement).appendChild(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),45000);
    return filename;
  }
  let directBuffer=null,directRid=null,directAt=0;
  function readDirect(){
    if(!directBuffer)return;
    const end=Math.min(directAt+256*1024,directBuffer.length);
    let raw='';for(let i=directAt;i<end;i++)raw+=String.fromCharCode(directBuffer[i]);
    directAt=end;const last=end===directBuffer.length;
    window.dispatchEvent(new CustomEvent('meshscout:direct-data',{detail:{rid:directRid,data:btoa(raw),last}}));
    if(last)directBuffer=null;
  }
  window.addEventListener('meshscout:direct-read',ev=>{if(ev.detail?.rid===directRid)readDirect();});
  function finish(reason){
    const c=capture;if(!c||c.finished)return;
    c.finished=true;capture=null;
    clearTimeout(c.deadline);clearTimeout(c.fallback);
    if(!c.meshes.length){if(c.rid)window.dispatchEvent(new CustomEvent('meshscout:direct-data',{detail:{rid:c.rid,error:'Нет читаемых WebGL draw calls. Подвигай сцену.'}}));signal({status:'empty',reason:'No readable triangle draw calls. Rotate the model or click an interactive element.',
      draws:0,errors:c.errors});return;}
    try{
      const source=`${location.origin}${location.pathname}`.slice(0,500);
      const output=MeshScoutGLB.write(c.meshes,{source});
      let filename='direct.glb';
      if(c.rid){
        if(output.arrayBuffer.byteLength>32*1024*1024)throw Error('GPU GLB превышает 32 MiB');
        directBuffer=new Uint8Array(output.arrayBuffer);directRid=c.rid;directAt=0;readDirect();
        setTimeout(()=>{if(directRid===c.rid)directBuffer=null;},10000);
      }else filename=saveBlob(output);
      signal({status:'saved',filename,reason,startedAt:c.startedAt,draws:c.draws,
        errors:c.errors,...output.stats});
    }catch(error){if(c.rid)window.dispatchEvent(new CustomEvent('meshscout:direct-data',{detail:{rid:c.rid,error:String(error.message||error)}}));signal({status:'error',reason:String(error?.message||error).slice(0,250),draws:c.draws,errors:c.errors});}
  }
  // Hook only sites the user armed; no collector is installed on unrelated sites.
  function patch(proto,name,after){
    if(!proto||!Object.prototype.hasOwnProperty.call(proto,name))return;
    const original=proto[name];if(typeof original!=='function'||original.__meshScoutHook)return;
    function wrapped(...args){
      let ret;
      // Drawing buffers must be read *before* WebGL mutates its state; draw is otherwise unaffected.
      try {if(active && capture?.armed && name.startsWith('draw')){
        if(name==='drawElements'||name==='drawElementsInstanced')onDraw(this,args[0],args[1],args[2],args[3],0);
        else if(name==='drawArrays'||name==='drawArraysInstanced')onDraw(this,args[0],args[2],null,0,args[1]);
      }}catch(_){}
      ret=original.apply(this,args);
      if(active)try{after?.(state(this),args,ret);}catch(_){}
      return ret;
    }
    Object.defineProperty(wrapped,'__meshScoutHook',{value:true});
    try{proto[name]=wrapped;}catch(_){}
  }
  function hookContext(proto){
    patch(proto,'activeTexture',(s,[unit])=>{s.textureUnit=s.gl.getParameter(s.gl.ACTIVE_TEXTURE)-s.gl.TEXTURE0;});
    patch(proto,'bindTexture',(s,[target,tex])=>{if(target===s.gl.TEXTURE_2D)s.textures.set(s.textureUnit,tex);});
    patch(proto,'texImage2D',(s,a)=>{
      if(a[0]!==s.gl.TEXTURE_2D||a[1]!==0)return;
      if(!s.textureSizes)s.textureSizes=new WeakMap();
      const tex=s.textures.get(s.textureUnit);if(!tex)return;
      const source=a[5];
      const width=a.length>=9?a[3]:(source?.videoWidth||source?.naturalWidth||source?.width);
      const height=a.length>=9?a[4]:(source?.videoHeight||source?.naturalHeight||source?.height);
      const format=a.length>=9?a[6]:a[3],type=a.length>=9?a[7]:a[4];
      const payload=a.length>=9?a[8]:source;
      const uploadOK=payload===null||(ArrayBuffer.isView(payload)?payload.byteLength>=width*height*4:typeof payload==='object'&&payload!==null);
      if(uploadOK&&width>0&&height>0&&[s.gl.RGBA,s.gl.RGBA8,s.gl.SRGB8_ALPHA8].includes(a[2])&&format===s.gl.RGBA&&type===s.gl.UNSIGNED_BYTE)s.textureSizes.set(tex,{width,height});
      else s.textureSizes.delete(tex);
    });
    patch(proto,'texStorage2D',(s,[target,levels,format,width,height])=>{
      const tex=s.textures.get(s.textureUnit);
      if(tex&&target===s.gl.TEXTURE_2D&&[s.gl.RGBA8,s.gl.SRGB8_ALPHA8].includes(format)){
        if(!s.textureSizes)s.textureSizes=new WeakMap();s.textureSizes.set(tex,{width,height});
      }
    });
    patch(proto,'deleteTexture',(s,[tex])=>{s.textureSizes?.delete(tex);});
    patch(proto,'bindBuffer',(s,[target,buffer])=>{
      if(target===s.gl.ARRAY_BUFFER)s.arrayBuffer=buffer;
      else if(target===s.gl.ELEMENT_ARRAY_BUFFER)s.vao.elementBuffer=buffer;
    });
    patch(proto,'bufferData',(s,[target,source,_usage,srcOffset,length])=>trackBufferData(s,target,source,srcOffset,length));
    patch(proto,'bufferSubData',(s,[target,offset,source,srcOffset,length])=>trackBufferSubData(s,target,offset,source,srcOffset,length));
    patch(proto,'bindVertexArray',(s,[v])=>{s.vao=vao(s,v);});
    patch(proto,'enableVertexAttribArray',(s,[index])=>{const a=s.vao.attrs.get(index)||{};a.enabled=true;s.vao.attrs.set(index,a);});
    patch(proto,'disableVertexAttribArray',(s,[index])=>{const a=s.vao.attrs.get(index)||{};a.enabled=false;s.vao.attrs.set(index,a);});
    for(const name of ['vertexAttribPointer','vertexAttribIPointer']){
      patch(proto,name,(s,args)=>{
        const [index,size,type]=args;
        const integer=name==='vertexAttribIPointer';
        const normalized=integer?false:args[3];
        const stride=integer?args[3]:args[4];
        const offset=integer?args[4]:args[5];
        const previous=s.vao.attrs.get(index)||{};
        s.vao.attrs.set(index,{...previous,size,type,normalized,stride,offset,buffer:s.arrayBuffer});
      });
    }
    patch(proto,'useProgram',(s,[program])=>{s.program=program;});
    patch(proto,'getUniformLocation',(s,[program,name],location)=>{
      if(location)s.locationInfo.set(location,{program,name:String(name).replace(/\[0\]$/,'')});
    });
    for(const name of ['uniformMatrix4fv','uniform3fv','uniform4fv','uniform1fv','uniform3f','uniform4f']){
      patch(proto,name,(s,args)=>{
        const info=s.locationInfo.get(args[0]);if(!info)return;
        const value=name==='uniformMatrix4fv'?args[2]:name.endsWith('fv')?args[1]:args.slice(1);
        if(!value)return;
        const copy=Array.from(value,Number).slice(0,16);
        if(!copy.every(Number.isFinite))return;
        let m=s.uniforms.get(info.program);if(!m){m=new Map();s.uniforms.set(info.program,m);}
        m.set(info.name,copy);
      });
    }
    for(const name of ['drawArrays','drawElements','drawArraysInstanced','drawElementsInstanced'])patch(proto,name);
    patch(proto,'getExtension',(s,[name],ext)=>{
      if(!ext||extensions.has(ext))return;
      if(/OES_vertex_array_object/i.test(name)){
        const original=ext.bindVertexArrayOES;
        if(typeof original==='function')ext.bindVertexArrayOES=function(v){const out=original.call(this,v);if(active)s.vao=vao(s,v);return out;};
      }
      if(/ANGLE_instanced_arrays/i.test(name)){
        for(const method of ['drawElementsInstancedANGLE','drawArraysInstancedANGLE']){
          const original=ext[method];if(typeof original!=='function')continue;
          ext[method]=function(...args){
            if(active && capture?.armed){
              if(method==='drawElementsInstancedANGLE')onDraw(s.gl,args[0],args[1],args[2],args[3],0);
              else onDraw(s.gl,args[0],args[2],null,0,args[1]);
            }
            return original.apply(this,args);
          };
        }
      }
      extensions.add(ext);
    });
  }
  // WebGL2-specific entrypoints can live on WebGL2RenderingContextBase,
  // WebGLRenderingContextBase, or the public prototype. Walk the entire chain.
  const seenPrototypes=new Set();
  for(const Constructor of [window.WebGLRenderingContext,window.WebGL2RenderingContext]){
    let proto=Constructor?.prototype;
    while(proto&&proto!==Object.prototype&&!seenPrototypes.has(proto)){
      seenPrototypes.add(proto);hookContext(proto);proto=Object.getPrototypeOf(proto);
    }
  }
  // Record the first draw-producing animation callback after the user presses Capture Frame.
  if(typeof nativeRAF==='function'){
    window.requestAnimationFrame=function(callback){
      return nativeRAF.call(this,function(...args){
        const c=capture;
        try{return callback.apply(this,args);}
        finally{
          // Finish only after a rAF callback that produced geometry.
          if(c===capture && c.draws>0 && !c.finished)finish('animation-frame');
        }
      });
    };
  }
  window.addEventListener('meshscout:gpu-request',(ev)=>{
    if(!active){signal({status:'error',reason:'GPU capture was stopped. Start Capture + Reload.'});return;}
    if(capture&&!capture.finished){signal({status:'busy',reason:'A frame is already being captured.'});return;}
    capture={textureBytes:0,rid:ev.detail?.rid,armed:true,meshes:[],signatures:new Set(),draws:0,vertices:0,errors:0,
      finished:false,firstDrawAt:0,startedAt:new Date().toISOString(),deadline:null,fallback:null};
    capture.deadline=setTimeout(()=>finish('timeout'),5000);
    signal({status:'armed',reason:'Waiting for WebGL draw calls. Move the model if static.'});
  });
  window.addEventListener('meshscout:stop',()=>{active=false;if(capture){clearTimeout(capture.deadline);clearTimeout(capture.fallback);}capture=null;});
})();

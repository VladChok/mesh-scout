/* Mesh Scout GPU GLB writer v0.3. Self-contained. No third-party dependencies. */
(function(root,factory){
  const api=factory();
  if (typeof module==='object' && module.exports) module.exports=api;
  else Object.defineProperty(root,'MeshScoutGLB',{value:api,configurable:false});
})(typeof globalThis==='object'?globalThis:this,function(){
  'use strict';
  const HEADER_LENGTH=12;
  const CHUNK_HEADER=8;
  const align4=n=>(n+3)&~3;
  function isArray(v){return v && (Array.isArray(v)||ArrayBuffer.isView(v));}
  function vec(v,components,name){
    if(!isArray(v)||v.length%components!==0||!v.length)throw new Error(`Invalid ${name} array.`);
    const out=new Float32Array(v.length);
    for(let i=0;i<out.length;i++){
      const n=Number(v[i]);if(!Number.isFinite(n))throw new Error(`Invalid ${name} value`);
      out[i]=n;
    }
    return out;
  }
  function write(meshes,meta={}){
    if(!Array.isArray(meshes)||meshes.length<1)throw new Error('No WebGL meshes recorded.');
    if(meshes.length>320)throw new Error('Too many draw calls.');
    const gltf={asset:{version:'2.0',generator:'Mesh Scout GPU Capture 0.3'},
      scene:0,scenes:[{nodes:[]}],nodes:[],meshes:[],materials:[],
      accessors:[],bufferViews:[],buffers:[{byteLength:0}]};
    if(meta.source) gltf.extras={source:String(meta.source).slice(0,500),
      note:'WebGL rendered mesh reconstruction. Not the original source, rig or animations.'};
    const blobs=[];let totalBytes=0;
    function view(array,target){
      if(totalBytes+array.byteLength>192*1024*1024)throw new Error('GPU capture exceeds GLB memory limit.');
      const byteOffset=align4(totalBytes);
      blobs.push({bytes:new Uint8Array(array.buffer,array.byteOffset,array.byteLength),offset:byteOffset});
      totalBytes=byteOffset+array.byteLength;
      const obj={buffer:0,byteOffset,byteLength:array.byteLength};
      if(target)obj.target=target;
      return gltf.bufferViews.push(obj)-1;
    }
    function accessor(data,components,type,target,withBounds=false){
      const bv=view(data,target);
      const out={bufferView:bv,byteOffset:0,componentType:type,
        count:data.length/components,type:{1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4'}[components]};
      if(withBounds){
        const min=Array(components).fill(Infinity),max=Array(components).fill(-Infinity);
        for(let i=0;i<data.length;i+=components)for(let j=0;j<components;j++){
          min[j]=Math.min(min[j],data[i+j]);max[j]=Math.max(max[j],data[i+j]);
        }
        out.min=min;out.max=max;
      }
      return gltf.accessors.push(out)-1;
    }
    const matByColor=new Map();
    const warnings=new Set();
    let tris=0,vertices=0;
    for(let k=0;k<meshes.length;k++){
      const m=meshes[k];if(!m||!m.positions)continue;
      const position=vec(m.positions,3,'position');
      const count=position.length/3;
      if(count<3)continue;
      const indicesRaw=m.indices;
      if(!isArray(indicesRaw)||indicesRaw.length<3)continue;
      let maxIndex=0;
      for(const index of indicesRaw){if(!Number.isSafeInteger(index)||index<0||index>=count)throw new Error('Index out of range.');maxIndex=Math.max(index,maxIndex);}
      const elementType=maxIndex>65535?5125:5123;
      const indices=elementType===5125?Uint32Array.from(indicesRaw):Uint16Array.from(indicesRaw);
      const primitive={attributes:{POSITION:accessor(position,3,5126,34962,true)},
        indices:accessor(indices,1,elementType,34963),mode:m.mode===1?1:m.mode===0?0:4};
      if(m.normals && m.normals.length===count*3)primitive.attributes.NORMAL=accessor(vec(m.normals,3,'normal'),3,5126,34962);
      if(m.uvs && m.uvs.length===count*2)primitive.attributes.TEXCOORD_0=accessor(vec(m.uvs,2,'uv'),2,5126,34962);
      if(m.colors && m.colors.length===count*4)primitive.attributes.COLOR_0=accessor(vec(m.colors,4,'color'),4,5126,34962);
      const color=Array.isArray(m.color)&&m.color.length===4 ? m.color.map(n=>Math.max(0,Math.min(1,Number(n)||0))) : [0.83,0.89,0.93,1];
      const key=color.map(n=>n.toFixed(4)).join(':')+(m.texture?':texture:'+k:'');
      if(!matByColor.has(key)){
        const id=gltf.materials.push({name:`webgl_color_${gltf.materials.length+1}`,pbrMetallicRoughness:{
          baseColorFactor:color,metallicFactor:0,roughnessFactor:1},
          doubleSided:true,alphaMode:color[3]<0.999?'BLEND':'OPAQUE'})-1;
        matByColor.set(key,id);
      }
      primitive.material=matByColor.get(key);
      if(m.texture && primitive.attributes.TEXCOORD_0!==undefined){
        const png=m.texture;
        if(!(png instanceof Uint8Array)||png.length>8*1024*1024||png[0]!==137||png[1]!==80)throw Error('Invalid/oversized PNG');
        gltf.images=gltf.images||[];gltf.textures=gltf.textures||[];
        const image=gltf.images.push({bufferView:view(png),mimeType:'image/png'})-1;
        const texture=gltf.textures.push({source:image})-1;
        const mat=gltf.materials[primitive.material];
        mat.pbrMetallicRoughness.baseColorTexture={index:texture};
        mat.pbrMetallicRoughness.baseColorFactor=[1,1,1,1];
        mat.alphaMode='BLEND';
      }
      const meshIndex=gltf.meshes.push({name:String(m.name||`draw_${k+1}`).slice(0,80),primitives:[primitive]})-1;
      const node={name:String(m.name||`draw_${k+1}`).slice(0,80),mesh:meshIndex};
      if(m.matrix && isArray(m.matrix) && m.matrix.length===16){
        const matrix=Array.from(m.matrix,Number);
        if(matrix.every(Number.isFinite))node.matrix=matrix;
      }
      gltf.scenes[0].nodes.push(gltf.nodes.push(node)-1);
      vertices+=count;tris+=Math.floor(indices.length/3);
      if(m.warning)warnings.add(String(m.warning));
    }
    if(!gltf.meshes.length)throw new Error('No triangle meshes could be exported.');
    gltf.extras={...gltf.extras,meshScoutWarnings:['Experimental WebGL reconstruction: shader appearance, skin, animation, instancing and unknown textures are not preserved.',...warnings]};
    gltf.buffers[0].byteLength=align4(totalBytes);
    const jsonData=new TextEncoder().encode(JSON.stringify(gltf));
    const jsonLen=align4(jsonData.length);
    const binLen=align4(totalBytes);
    const totalLength=HEADER_LENGTH+CHUNK_HEADER+jsonLen+CHUNK_HEADER+binLen;
    if(totalLength>220*1024*1024)throw new Error('GLB too large.');
    const raw=new ArrayBuffer(totalLength);
    const bytes=new Uint8Array(raw),dv=new DataView(raw);
    dv.setUint32(0,0x46546c67,true); // 'glTF'
    dv.setUint32(4,2,true);
    dv.setUint32(8,totalLength,true);
    dv.setUint32(12,jsonLen,true);dv.setUint32(16,0x4E4F534A,true);
    bytes.fill(0x20,20,20+jsonLen);bytes.set(jsonData,20);
    const binStart=20+jsonLen;
    dv.setUint32(binStart,binLen,true);dv.setUint32(binStart+4,0x004e4942,true);
    for(const b of blobs)bytes.set(b.bytes,binStart+8+b.offset);
    return {arrayBuffer:raw,stats:{meshes:gltf.meshes.length,triangles:tris,vertices,images:gltf.images?.length||0,uv:gltf.meshes.filter(m=>m.primitives[0].attributes.TEXCOORD_0!==undefined).length,bytes:raw.byteLength,warnings:[...warnings]},document:gltf};
  }
  return Object.freeze({write});
});

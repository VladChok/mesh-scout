/* Dependency graph collector for glTF + OBJ. Pure functions for tests. */
(function(root){
'use strict';
const textDecoder=new TextDecoder();
const textEncoder=new TextEncoder();
function uriAllowed(uri){
  return typeof uri==='string' && !!uri && !/^(?:data|blob|file|javascript):/i.test(uri)
    && !uri.startsWith('//');
}
function safeSlug(text){
  return String(text||'asset').replace(/[^a-z0-9._-]+/gi,'_').slice(0,95)||'asset';
}
function bareUrl(url){try{const u=new URL(url);return `${u.origin}${u.pathname}`;}catch(_){return '';}}
function sameOrigin(url,base){try{return new URL(url).origin===new URL(base).origin;}catch(_){return false;}}
function parseGltf(bytes){
  const parsed=JSON.parse(textDecoder.decode(bytes));
  if(typeof parsed!=='object'||!parsed?.asset||!/^2\./.test(String(parsed.asset.version||'')))
    throw Error('Это не валидный glTF 2.0 JSON.');
  const refs=[];
  for(const [kind,values] of [['buffer',parsed.buffers||[]],['image',parsed.images||[]]]){
    for(let i=0;i<values.length;i++){
      const uri=values[i]?.uri;
      if(uriAllowed(uri))refs.push({kind,index:i,uri});
    }
  }
  return {parsed,refs};
}
function planGltf(bytes,baseUrl){
  const {parsed,refs}=parseGltf(bytes);
  const seen=new Map();const deps=[];
  for(const ref of refs){
    let url;
    try{url=new URL(ref.uri,baseUrl);}catch(_){continue;}
    if(!['http:','https:'].includes(url.protocol))continue;
    let target=seen.get(url.href);
    if(!target){
      let pathName=url.pathname.split('/').pop()||'asset';
      try {pathName=decodeURIComponent(pathName);}catch(_){}
      pathName=pathName.slice(0,100);
      target=`assets/${String(deps.length+1).padStart(3,'0')}_${safeSlug(pathName)}`;
      seen.set(url.href,target);
      deps.push({url:url.href,target});
    }
    if(ref.kind==='buffer')parsed.buffers[ref.index].uri=target;
    else parsed.images[ref.index].uri=target;
  }
  return {deps,bytes:textEncoder.encode(JSON.stringify(parsed,null,2))};
}
function planObj(bytes,baseUrl){
  const src=textDecoder.decode(bytes);
  const refs=[...src.matchAll(/^\s*mtllib\s+(.+)$/gmi)];
  const deps=[];let patched=src;
  for(let i=0;i<refs.length;i++){
    const value=refs[i][1].trim();
    if(!uriAllowed(value))continue;
    const url=new URL(value,baseUrl);
    if(!['http:','https:'].includes(url.protocol))continue;
    const target=`materials/${String(deps.length+1).padStart(3,'0')}_${safeSlug(value.split('/').pop())}`;
    deps.push({url:url.href,target,kind:'mtl'});
    patched=patched.replace(refs[i][0],`mtllib ${target}`);
  }
  return {deps,bytes:textEncoder.encode(patched)};
}
function planMtl(bytes,baseUrl){
  const src=textDecoder.decode(bytes);
  const lines=src.split(/\r?\n/);
  const deps=[];
  for(let i=0;i<lines.length;i++){
    const m=lines[i].match(/^\s*(map_Ka|map_Kd|map_Ks|map_Bump|bump|disp|norm|map_d|refl)\s+(.+)$/i);
    if(!m)continue;
    // Basic OBJ MTL paths. Multi-word filenames and options remain unsupported.
    const tokens=m[2].trim().split(/\s+/);
    const raw=tokens[tokens.length-1];
    if(!uriAllowed(raw))continue;
    let url;
    try{url=new URL(raw,baseUrl);}catch(_){continue;}
    if(!['http:','https:'].includes(url.protocol))continue;
    const target=`../textures/${String(deps.length+1).padStart(3,'0')}_${safeSlug(raw.split('/').pop())}`;
    deps.push({url:url.href,target:`textures/${target.split('/').pop()}`,kind:'texture'});
    tokens[tokens.length-1]=target;
    lines[i]=`${m[1]} ${tokens.join(' ')}`;
  }
  return {deps,bytes:textEncoder.encode(lines.join('\n'))};
}
const api={uriAllowed,safeSlug,bareUrl,sameOrigin,planGltf,planObj,planMtl};
root.MeshPackage=api;
if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof globalThis!=='undefined'?globalThis:self);

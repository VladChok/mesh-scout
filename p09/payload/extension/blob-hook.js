/* MAIN world. Registered only after the user turns on capture for a site. */
(() => {
  'use strict';
  if (window.__meshScoutBlobHookInstalled) return;
  Object.defineProperty(window,'__meshScoutBlobHookInstalled',{value:true,configurable:false});
  const nativeCreate=URL.createObjectURL;
  const nativeRevoke=URL.revokeObjectURL;
  const blobs=new Map();
  let active=true;
  let count=0;
  const MAX_BLOBS=80;
  function inferFormat(head,mime) {
    if (head.length>=4 && head[0]===0x67 && head[1]===0x6c && head[2]===0x54 && head[3]===0x46) return 'GLB';
    const text=new TextDecoder().decode(head.slice(0,130)).trimStart();
    if (/^\{\s*"asset"\s*:\s*\{/.test(text)) return 'GLTF';
    if (/^(?:#.*\n)?(?:v |mtllib |o |g )/.test(text)) return 'OBJ';
    if (/^ply\r?\n/.test(text)) return 'PLY';
    if (/^solid[ \t]+/.test(text)) return 'STL';
    if (mime.includes('gltf-binary')) return 'GLB';
    if (mime.includes('gltf+json')) return 'GLTF';
    if (mime.includes('model/obj')) return 'OBJ';
    if (mime.includes('model/stl')) return 'STL';
    if (mime.includes('usdz')) return 'USDZ';
    return '';
  }
  URL.createObjectURL = function(value) {
    const url=nativeCreate.apply(this,arguments);
    if (!active || !(value instanceof Blob) || value.size<16 || value.size>250*1024*1024 || count>=MAX_BLOBS) return url;
    const currentIndex=++count;
    // A small format signature only; never read full page blobs or secrets.
    void value.slice(0,180).arrayBuffer().then(bytes=>{
      if (!active) return;
      const format=inferFormat(new Uint8Array(bytes),String(value.type||'').toLowerCase());
      if (!format) return;
      blobs.set(url,value);
      window.dispatchEvent(new CustomEvent('meshscout:blob-found',{detail:{
        url,format,bytes:value.size,mime:value.type||'',filename:`blob-${currentIndex}.${format.toLowerCase()}`
      }}));
    }).catch(()=>{});
    return url;
  };
  URL.revokeObjectURL=function(url) {
    blobs.delete(url);
    return nativeRevoke.apply(this,arguments);
  };
  let direct=null;
  async function readDirect(){
    if(!direct)return;
    const d=direct;
    const bytes=new Uint8Array(await d.blob.slice(d.at,d.at+256*1024).arrayBuffer());
    d.at+=bytes.length;let raw='';for(const b of bytes)raw+=String.fromCharCode(b);
    const last=d.at>=d.blob.size;
    window.dispatchEvent(new CustomEvent('meshscout:direct-data',{detail:{rid:d.rid,data:btoa(raw),last}}));
    if(last)direct=null;
  }
  window.addEventListener('meshscout:direct-read',e=>{if(e.detail?.rid===direct?.rid)void readDirect();});
  window.addEventListener('meshscout:direct-blob',e=>{
    const blob=active&&blobs.get(e.detail?.url);
    if(!blob||blob.size>32*1024*1024){window.dispatchEvent(new CustomEvent('meshscout:direct-data',{detail:{rid:e.detail?.rid,error:'BLOB удалён или превышает 32 MiB'}}));return;}
    direct={blob,rid:e.detail.rid,at:0};void readDirect();
    setTimeout(()=>{direct=null;},11000);
  });
  window.addEventListener('meshscout:stop' ,()=>{active=false;blobs.clear();});
  window.addEventListener('meshscout:download-blob',ev=>{
    if (!active || !ev.detail || typeof ev.detail.url!=='string') return;
    const blob=blobs.get(ev.detail.url);
    if (!blob) return;
    const newUrl=nativeCreate.call(URL,blob);
    const anchor=document.createElement('a');
    anchor.href=newUrl;
    anchor.download=String(ev.detail.filename||'model.glb').replace(/[/\\:*?"<>|]/g,'_').slice(0,115);
    anchor.style.display='none';
    (document.body||document.documentElement).appendChild(anchor);
    anchor.click();anchor.remove();
    setTimeout(()=>nativeRevoke.call(URL,newUrl),20000);
  });
})();

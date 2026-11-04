/* Shared, dependency-free source policy. No requests or page-controlled settings. */
(function(root){
  function privateHost(host) {
    host=host.toLowerCase().replace(/^\[|\]$/g,'').replace(/\.$/,'');
    return host==='localhost'||host.endsWith('.localhost')||host.endsWith('.local')||
      host==='metadata.google.internal'||host.endsWith('.internal')||!host.includes('.')||
      /^(0|10|127)\./.test(host)||/^169\.254\./.test(host)||/^192\.168\./.test(host)||
      /^172\.(1[6-9]|2\d|3[01])\./.test(host)||/^(22[4-9]|23\d|24\d|25[0-5])\./.test(host)||
      /^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\./.test(host)||host.includes(':');
  }
  function validate(url, page, origins=[]) {
    const u=new URL(url),p=new URL(page);
    if(!['http:','https:'].includes(u.protocol)||u.username||u.password)throw Error('SOURCE_POLICY: HTTP(S) without credentials required');
    for(const key of u.searchParams.keys())if(/^(?:token|access_token|auth|authorization|key|api_key|signature|sig|x-amz-.+|x-goog-.+)$/i.test(key))throw Error('SOURCE_POLICY: signed/authenticated URLs are not transferred');
    const localFixture=['localhost','127.0.0.1'].includes(p.hostname)&&u.origin===p.origin;
    if(privateHost(u.hostname)&&!localFixture)throw Error('SOURCE_POLICY: private/local address rejected');
    const allowed=new Set([p.origin,...origins.slice(0,8)]);
    if(!allowed.has(u.origin))throw Error('SOURCE_POLICY: origin requires owner allowlist: '+u.origin);
    return u.href;
  }
  function sniff(bytes, hint='') {
    if(bytes.length>=4&&new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength).getUint32(0,true)===0x46546c67){
      const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
      if(bytes.length<20||v.getUint32(4,true)!==2||v.getUint32(8,true)!==bytes.length)throw Error('Malformed GLB length/version');
      return 'GLB';
    }
    const text=new TextDecoder().decode(bytes.subarray(0,256));
    if(text.startsWith('Kaydara FBX Binary  \u0000\u001a\u0000'))return 'FBX';
    if(/^\s*\{/.test(text)){
      try{if(JSON.parse(new TextDecoder().decode(bytes)).asset?.version==='2.0')return 'GLTF';}catch{}
    }
    if(hint.toUpperCase()==='OBJ'&&/^\s*v\s+[-+.\d]/m.test(new TextDecoder().decode(bytes)))return 'OBJ';
    throw Error('BIN_NEEDS_GLTF_METADATA: no verified model signature; raw bytes are never triangles');
  }
  const api={validate,sniff,privateHost};root.MeshSourcePolicy=api;
  if(typeof module!=='undefined')module.exports=api;
})(globalThis);

'use strict';
const P04Forge=createP04ForgeController({chrome,store:P03ReviewStore,transport:async(operation,wire)=>{
  const {bridgeToken}=await chrome.storage.local.get('bridgeToken');
  if(typeof bridgeToken!=='string'||!/^[A-Za-z0-9_-]{32,128}$/.test(bridgeToken))throw Error('HOLD_LOCAL_HOST_UNPAIRED');
  const response=await fetch('http://127.0.0.1:17557/v1/forge/'+operation,{method:'POST',headers:{'Authorization':'Bearer '+bridgeToken,'Content-Type':'application/json'},body:JSON.stringify(wire),credentials:'omit',redirect:'error',cache:'no-store',signal:AbortSignal.timeout(5000)});
  const text=await response.text();if(text.length>32768)throw Error('HOLD_LOCAL_RESPONSE');
  const result=JSON.parse(text);if(!response.ok)throw Error(/^HOLD_[A-Z_]+$/.test(result.reason)?result.reason:'HOLD_LOCAL_HOST');
  return result;
}});

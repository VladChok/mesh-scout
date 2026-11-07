/* Extension service worker only. MAIN and content scripts have no FORGE capability. */
'use strict';
function createP04ForgeController({chrome,store,transport}){
  const keys=['type','sessionId'],uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  const hold=code=>{throw Error(code);};
  function trusted(sender,session){
    let url;try{url=new URL(sender.url);}catch{hold('HOLD_EXTENSION_ORIGIN');}
    if(sender.id!==chrome.runtime.id||sender.tab?.incognito||url.protocol!=='chrome-extension:'||url.host!==chrome.runtime.id||url.pathname!=='/review.html'||url.search!=='?session='+session||url.hash)hold('HOLD_EXTENSION_ORIGIN');
    if(!Number.isSafeInteger(sender.tab?.id)||sender.frameId!==0||!sender.documentId)hold('HOLD_EXTENSION_DOCUMENT');
  }
  async function handle(message,sender){
    try{
      if(!message||Object.keys(message).some(k=>!keys.includes(k))||!uuid.test(message.sessionId||'')||!['P04_FORGE_STATUS','P04_FORGE_INSPECT','P04_FORGE_CANCEL'].includes(message.type))hold('HOLD_WIRE');
      trusted(sender,message.sessionId);
      const row=await store.get(message.sessionId);
      if(row?.id!==message.sessionId||row.phase!=='done'||row.reviewTabId!==sender.tab.id||!row.documentId||!Number.isSafeInteger(row.tabId)||!row.bytes||!/^[0-9a-f]{64}$/.test(row.sha256||'')||row.receiverJobId!==row.result?.job_id||!uuid.test(row.receiverJobId||''))hold('HOLD_P03_TERMINAL');
      const clean=row.result.mode==='clean'&&row.result.status==='CLEAN_PASS',raw=row.result.mode==='raw_preserve'&&row.result.status==='RAW_IMPORTED_WITH_WARNINGS';
      if(!clean&&!raw)hold('HOLD_P03_TERMINAL');
      // Source can be released after done; its private document binding must still be
      // present in the immutable extension row. No MAIN-supplied fields are read here.
      const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',row.bytes)),x=>x.toString(16).padStart(2,'0')).join('');
      if(actual!==row.sha256)hold('HOLD_STAGED_SHA');
      const wire={session_id:row.id,job_uuid:row.receiverJobId,source_glb_sha256:row.sha256};
      const status=await transport('status',wire);
      const p=status.selected,s=row.selection;
      if(status.session_id!==row.id||status.job_uuid!==row.receiverJobId||status.source_glb_sha256!==row.sha256||!/^[0-9a-f]{64}$/.test(status.receipt_sha256||'')||status.maya_mode!==row.result.mode||status.import_status!==row.result.status||p?.session_id!==row.id||p?.schema!=='mesh-scout-review/v1'||p?.engine!=='webglripper-1.3.2'||!s||p.selected_count!==s.selected_count||p.triangles!==s.triangles||p.texture_count!==s.texture_count||JSON.stringify(p.selected_indices)!==JSON.stringify(s.selected_indices)||JSON.stringify(p.selected_names)!==JSON.stringify(s.selected_names))hold('HOLD_RECEIPT_BINDING');
      if(message.type==='P04_FORGE_STATUS')return {ok:true,result:status};
      // No authorization is inferred from SHA; native host separately rechecks live
      // receiver ledger, same private session and exact on-disk receipt bytes.
      const operation=message.type==='P04_FORGE_INSPECT'?'inspect':'cancel';
      const result=await transport(operation,{...wire,receipt_sha256:status.receipt_sha256});
      return {ok:true,result};
    }catch(e){return {ok:false,error:/^HOLD_[A-Z_]+$/.test(e.message)?e.message:'HOLD_FORGE_UNCONFIRMED'};}
  }
  return {handle};
}
if(typeof module!=='undefined')module.exports={createP04ForgeController};

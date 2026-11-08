/* MAIN may stage data, never authorize a DCC job. Only review.html can confirm. */
'use strict';
function createP03ReviewController({store,chrome,bridge,recovery=null,now=()=>Date.now(),random=()=>crypto.randomUUID()}){
  const LIMIT=128*1024*1024,CHUNK=256*1024,MAX_CHUNKS=Math.ceil(LIMIT/CHUNK),REVIEW_MS=20*60*1000,TRANSFER_MS=120000,STAGED_MS=10*60*1000;
  const capturePhases=['arming','capturing','transferring','assembling','staged','held'];
  const protectedPhases=['importing','cancelling','unconfirmed'];
  const terminalPhases=['done','cancelled','expired'];
  const knownPhase=p=>[...capturePhases,...protectedPhases,...terminalPhases].includes(p);
  const blocks=r=>!knownPhase(r.phase)||protectedPhases.includes(r.phase)||!terminalPhases.includes(r.phase)&&r.expires>now();
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
  const error=code=>{throw Error(code);};
  function trusted(sender,page){if(sender.id!==chrome.runtime.id||sender.tab?.incognito||!sender.url)error('REVIEW_UNTRUSTED');let u;try{u=new URL(sender.url);}catch(_){error('REVIEW_UNTRUSTED');}if(u.protocol!=='chrome-extension:'||u.host!==chrome.runtime.id||u.pathname!=='/'+page)error('REVIEW_UNTRUSTED');}
  function live(row){if(!row||row.expires<=now())error('REVIEW_EXPIRED');return row;}
  function source(row,sender){live(row);if(sender.id!==chrome.runtime.id||sender.tab?.id!==row.tabId||sender.frameId!==0||!sender.documentId||sender.documentId!==row.documentId)error('REVIEW_DOCUMENT_HOLD');}
  function selection(value){
    if(!value||Object.keys(value).some(k=>!['selected_indices','selected_names','selected_count','triangles','texture_count'].includes(k)))error('REVIEW_SELECTION_HOLD');
    const {selected_indices:a,selected_names:n,selected_count:c,triangles:t,texture_count:p}=value;
    if(!Number.isSafeInteger(c)||c<1||c>128||!Array.isArray(a)||a.length!==c||new Set(a).size!==c||a.some(i=>!Number.isSafeInteger(i)||i<0||i>1000000)||!Array.isArray(n)||n.length!==c||!Number.isSafeInteger(t)||t<1||t>2000000||!Number.isSafeInteger(p)||p<0||p>150)error('REVIEW_SELECTION_HOLD');
    const clean={selected_indices:a,selected_names:n.map((x,i)=>typeof x==='string'&&/^[\p{L}\p{N} _.()\-]{1,80}$/u.test(x)?x:'Mesh '+(i+1)),selected_count:c,triangles:t,texture_count:p};
    if(new TextEncoder().encode(JSON.stringify(clean)).length>7000)error('REVIEW_SELECTION_HOLD');return clean;
  }
  function glb(bytes){
    if(bytes.byteLength<20||bytes.byteLength>LIMIT)error('REVIEW_GLB_HOLD');const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
    if(v.getUint32(0,true)!==0x46546c67||v.getUint32(4,true)!==2||v.getUint32(8,true)!==bytes.length)error('REVIEW_GLB_HOLD');
    let at=12,doc,bin=false;
    while(at<bytes.length){if(at+8>bytes.length)error('REVIEW_GLB_HOLD');const size=v.getUint32(at,true),kind=v.getUint32(at+4,true);at+=8;if(size%4||at+size>bytes.length)error('REVIEW_GLB_HOLD');
      if(!doc){if(kind!==0x4e4f534a||size>4*1024*1024)error('REVIEW_GLB_HOLD');try{doc=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes.subarray(at,at+size)));}catch(_){error('REVIEW_GLB_HOLD');}}
      else if(kind===0x004e4942&&!bin)bin=true;else error('REVIEW_GLB_HOLD');at+=size;
    }
    if(!bin||doc?.asset?.version!=='2.0'||!Array.isArray(doc.meshes)||!doc.meshes.length||doc.meshes.length>10000||!Array.isArray(doc.buffers)||doc.buffers.length!==1||doc.buffers.some(b=>b.uri)||[...(doc.images||[])].some(i=>i.uri||!Number.isSafeInteger(i.bufferView)))error('REVIEW_GLB_HOLD');
    if(doc.meshes.some(m=>!Array.isArray(m.primitives)||!m.primitives.length||m.primitives.some(p=>(p.mode??4)!==4||!Number.isSafeInteger(p.attributes?.POSITION))))error('REVIEW_GLB_HOLD');
    return {mesh_count:doc.meshes.length,primitives:doc.meshes.reduce((n,m)=>n+m.primitives.length,0),images:(doc.images||[]).length};
  }
  function summary(row){if(!row)return null;return {id:row.id,phase:row.phase,expires:row.expires,sha256:row.sha256,selection:row.selection,glb:row.glb,result:row.result,code:row.code,attempts:row.attempts||[]};}
  // Popup metadata is deliberately smaller than the trusted confirmation summary.
  async function currentInfo(){
    const policy=recovery?await recovery.policy():null;if(policy?.hold)return {phase:'recovery_hold',canResume:false};
    const rows=(policy?policy.rows:await store.all()).filter(r=>!policy?.retained.has(r.id)&&blocks(r));
    if(rows.length!==1)return {phase:rows.length?'multiple':bridge.busy()?'bridge_busy':'idle',canResume:false,...(recovery?await recovery.publicStatus():{})};
    const r=rows[0],phase=!knownPhase(r.phase)?'unknown':r.phase==='importing'&&!bridge.busy()?'unconfirmed':r.phase;
    return {id:uuid.test(r.id||'')?r.id:undefined,phase,
      receiverJobId:uuid.test(r.receiverJobId||(['staged','held','done'].includes(r.phase)?r.result?.job_id:'')||'')?(r.receiverJobId||r.result.job_id):undefined,
      canResume:capturePhases.includes(phase)&&Boolean(r.documentId)&&Boolean(['staged','held'].includes(phase)?r.reviewTabId:r.tabId)};
  }
  async function resume(message,sender){
    trusted(sender,'popup.html');
    const info=await currentInfo();
    if(!uuid.test(message.sessionId||'')||info.id!==message.sessionId||!info.canResume)error('REVIEW_RESUME_HOLD');
    const row=live(await store.get(info.id));
    const tab=await chrome.tabs.get(row.tabId).catch(()=>null);
    if(!tab||tab.incognito||!/^https?:\/\//.test(tab.url||''))error('REVIEW_DOCUMENT_HOLD');
    const probe=await chrome.tabs.sendMessage(row.tabId,{type:'P03_REVIEW_PROBE',sessionId:row.id},{frameId:0,documentId:row.documentId}).catch(()=>null);
    if(!probe?.ok||probe.sessionId!==row.id)error('REVIEW_DOCUMENT_HOLD');
    const current=live(await store.get(row.id));
    if(!capturePhases.includes(current.phase)||current.documentId!==row.documentId)error('REVIEW_RESUME_HOLD');
    let focusId=current.tabId;
    if(['staged','held'].includes(current.phase)){
      const review=await chrome.tabs.get(current.reviewTabId).catch(()=>null);
      if(!review||review.incognito||review.url!==chrome.runtime.getURL('review.html?session='+current.id))error('REVIEW_DOCUMENT_HOLD');
      focusId=review.id;
    }
    await chrome.tabs.update(focusId,{active:true});
    return currentInfo();
  }
  async function releaseDocument(row){await chrome.tabs.sendMessage(row.tabId,{type:'MESH_P03_REVIEW_CANCEL',sessionId:row.id},{frameId:0,...(row.documentId?{documentId:row.documentId}:{})}).catch(()=>{});}
  async function cancelRow(row,code='REVIEW_CANCELLED'){
    if(!row)return;
    const claim=await store.change(row.id,(r,s,c)=>{
      if(!r||!knownPhase(r.phase)||['done','cancelled','cancelling','expired'].includes(r.phase))return null;
      const uncertain=['importing','unconfirmed'].includes(r.phase);
      s.put({...r,phase:uncertain?'cancelling':'cancelled',code:uncertain?'REVIEW_IMPORT_UNCONFIRMED':code,bytes:undefined,expires:uncertain?Number.MAX_SAFE_INTEGER:now()});store.clearChunks(c,r.id);return {row:r,uncertain};
    });if(!claim)return;
    row=claim.row;
    await releaseDocument(row);
    if(claim.uncertain){const verdict=await bridge.cancelPrepared?.(row.id);await store.change(row.id,(r,s)=>{if(r?.phase==='cancelling')s.put({...r,phase:verdict?.confirmed===true?'cancelled':'unconfirmed',code:verdict?.confirmed===true?'REVIEW_CANCELLED':'REVIEW_IMPORT_UNCONFIRMED',expires:verdict?.confirmed===true?now():Number.MAX_SAFE_INTEGER});});}
  }
  async function start(message,sender){
    trusted(sender,'popup.html');if(bridge.busy())error('REVIEW_BUSY');
    if(!Number.isSafeInteger(message.tabId))error('REVIEW_TAB_HOLD');const tab=await chrome.tabs.get(message.tabId);
    if(tab.incognito||!/^https?:\/\//.test(tab.url||''))error('REVIEW_TAB_HOLD');
    const oldRows=await store.all();
    const row={id:random(),wireRid:random(),tabId:tab.id,phase:'arming',created:now(),expires:now()+REVIEW_MS,next:0,size:0,attempts:[]};await store.create(row,now());
    try{
      // A throttled content timer must not retain a disposed stage and block the next capture.
      for(const old of oldRows)if(Number.isSafeInteger(old.tabId)&&!recovery?.permanent(old.id))await releaseDocument(old);
      // The source content binds the browser-assigned documentId before exposing wireRid.
      const reply=await chrome.tabs.sendMessage(tab.id,{type:'P03_REVIEW_CAPTURE',sessionId:row.id,wireRid:row.wireRid},{frameId:0});if(!reply?.ok)error('REVIEW_CAPTURE_HOLD');
      const reviewTab=await chrome.tabs.create({url:chrome.runtime.getURL('review.html?session='+row.id),active:false});
      const current=await store.change(row.id,(r,s)=>{if(r){const linked={...r,reviewTabId:reviewTab.id};s.put(linked);return linked;}});
      if(current?.phase==='staged')await chrome.tabs.update(reviewTab.id,{active:true}).catch(()=>{});return summary(current);
    }catch(e){await cancelRow(row,'REVIEW_CAPTURE_HOLD');throw Error('REVIEW_CAPTURE_HOLD');}
  }
  async function bind(message,sender){
    if(!uuid.test(message.sessionId||''))error('REVIEW_UNTRUSTED');
    return store.change(message.sessionId,(r,s)=>{live(r);if(r.phase!=='arming'||sender.id!==chrome.runtime.id||sender.tab?.id!==r.tabId||sender.frameId!==0||!sender.documentId)error('REVIEW_DOCUMENT_HOLD');s.put({...r,documentId:sender.documentId,phase:'capturing'});return {ok:true};});
  }
  async function chunk(message,sender){
    let final=false;
    await store.change(message.sessionId,(r,s,c)=>{
      source(r,sender);if(!['capturing','transferring'].includes(r.phase))error('REVIEW_REPLAY_HOLD');
      if(r.transferStarted&&now()-r.transferStarted>TRANSFER_MS)error('REVIEW_TRANSFER_EXPIRED');
      if(message.index!==r.next||message.index>=MAX_CHUNKS||message.index===MAX_CHUNKS-1&&!message.last||typeof message.data!=='string'||message.data.length>4*Math.ceil(CHUNK/3)||!/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(message.data)||typeof message.last!=='boolean')error('REVIEW_CHUNK_HOLD');
      const bytes=Uint8Array.from(atob(message.data),x=>x.charCodeAt(0));if(!bytes.length||bytes.length>CHUNK||r.size+bytes.length>LIMIT)error('REVIEW_SIZE_HOLD');
      const selected=r.next===0?selection(message.selection):r.selection;if(r.next!==0&&message.selection!==undefined)error('REVIEW_SELECTION_HOLD');
      c.add({sessionId:r.id,index:r.next,bytes});final=message.last;s.put({...r,next:r.next+1,size:r.size+bytes.length,selection:selected,phase:final?'assembling':'transferring',transferStarted:r.transferStarted||now()});
    });
    if(final){
      const r=live(await store.get(message.sessionId));source(r,sender);const parts=await store.parts(r.id),bytes=new Uint8Array(r.size);let at=0;for(const p of parts){bytes.set(p,at);at+=p.length;}if(at!==r.size)error('REVIEW_STORAGE_HOLD');
      const facts=glb(bytes);if(facts.mesh_count!==r.selection.selected_count||facts.primitives!==r.selection.selected_count)error('REVIEW_SELECTION_HOLD');
      const sha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
      await store.change(r.id,(current,s,c)=>{source(current,sender);if(current.phase!=='assembling')error('REVIEW_REPLAY_HOLD');s.put({...current,bytes,sha256,glb:facts,phase:'staged',expires:now()+STAGED_MS});store.clearChunks(c,r.id);});
      const staged=await store.get(r.id);if(staged?.reviewTabId)await chrome.tabs.update(staged.reviewTabId,{active:true}).catch(()=>{});
    }return {ok:true};
  }
  async function confirm(message,sender){
    trusted(sender,'review.html');if(!['clean','raw_preserve'].includes(message.mode)||message.mode==='raw_preserve'&&message.rawAcknowledged!==true)error('REVIEW_MODE_HOLD');
    let row=live(await store.get(message.sessionId));if(row.sha256!==message.sha256||!row.bytes||!['staged','held'].includes(row.phase)||row.attempts.includes(message.mode))error('REVIEW_REPLAY_HOLD');
    if(row.result?.rejected_before_queue===true)error('REVIEW_REJECTED_SOURCE');
    // A staged page cannot be swapped/reloaded then silently imported.
    const probe=await chrome.tabs.sendMessage(row.tabId,{type:'P03_REVIEW_PROBE',sessionId:row.id},{frameId:0,documentId:row.documentId}).catch(()=>null);if(!probe?.ok||probe.sessionId!==row.id)error('REVIEW_DOCUMENT_HOLD');
    if(bridge.busy())error('REVIEW_BUSY');
    row=await store.change(row.id,(r,s)=>{live(r);if(r.result?.rejected_before_queue===true)error('REVIEW_REJECTED_SOURCE');if(!['staged','held'].includes(r.phase)||r.sha256!==message.sha256||r.attempts.includes(message.mode))error('REVIEW_REPLAY_HOLD');const claimed={...r,phase:'importing',receiverJobId:undefined,attempts:[...r.attempts,message.mode],expires:Number.MAX_SAFE_INTEGER};s.put(claimed);return claimed;});
    // Persist the claim before I/O. Worker interruption is never an automatic retry.
    const provenance={schema:'mesh-scout-review/v1',session_id:row.id,engine:'webglripper-1.3.2',...row.selection};
    const assetName=String(message.assetName||'CapturedAsset').replace(/[^\p{L}\p{N}_ -]/gu,'').slice(0,80)||'CapturedAsset';
    void bridge.sendPrepared(row.tabId,row.bytes,{sessionId:row.id,sha256:row.sha256,reviewProvenance:provenance,mayaMode:message.mode,assetName,onJobAssigned:async id=>{if(!uuid.test(id))error('REVIEW_INTERNAL_HOLD');await store.change(row.id,(r,s)=>{if(r?.phase!=='importing')error('REVIEW_IMPORT_UNCONFIRMED');s.put({...r,receiverJobId:id});});}}).then(async receipt=>{
      const clean=message.mode==='clean',ok=clean?receipt?.clean_status==='CLEAN_PASS'&&receipt?.clean_delivered===true&&receipt?.rollback?.status==='NOT_REQUIRED'&&receipt?.status==='done':receipt?.maya_mode==='raw_preserve'&&receipt?.raw_status==='RAW_IMPORTED_WITH_WARNINGS'&&receipt?.raw_delivered===true&&receipt?.status==='done'&&receipt?.rollback?.status==='NOT_REQUIRED';
      const safeHold=receipt?.rollback?.status==='PASS'&&(receipt?.clean_delivered===false||receipt?.raw_delivered===false);
      const completed=await store.change(row.id,(r,s)=>{
        if(!r||r.phase!=='importing')return false;
        const proofAttempt=receipt?.proofschema!==undefined||receipt?.import_outcome==='REJECTED_BEFORE_QUEUE';
        const rejected=bridge.isPrequeueRejection?.(receipt,{jobId:r.receiverJobId,sha256:r.sha256,sessionId:r.id,mode:message.mode})===true;
        const delivered=ok&&!proofAttempt,held=rejected||safeHold&&!proofAttempt;
        s.put({...r,phase:delivered?'done':held?'held':'unconfirmed',result:{mode:message.mode,
          status:delivered?(clean?'CLEAN_PASS':'RAW_IMPORTED_WITH_WARNINGS'):rejected?'REJECTED_BEFORE_QUEUE':'HOLD',
          ...(rejected?{rejected_before_queue:true,rejection_code:receipt.error_code}:{}),
          job_id:typeof receipt?.job_id==='string'?receipt.job_id:undefined,
          text:proofAttempt&&!rejected?'HOLD · Подтверждение отказа не прошло проверку. Ничего не повторяй.':bridge.formatReceipt(receipt,'maya',clean)},
          expires:delivered||held?now()+STAGED_MS:Number.MAX_SAFE_INTEGER});return delivered;
      });
      if(completed)await releaseDocument(row);
    }).catch(async()=>{await store.change(row.id,(r,s)=>{if(r?.phase==='importing')s.put({...r,phase:'unconfirmed',code:'REVIEW_IMPORT_UNCONFIRMED',expires:Number.MAX_SAFE_INTEGER});});});
    return summary(row);
  }
  async function handle(message,sender){
    if(!message||!String(message.type).startsWith('P03_REVIEW_'))return undefined;
    try{
      if((message.sessionId==='fc90f416-1e6f-4eb9-a528-48b7774ccc6f'||recovery?.permanent(message.sessionId))&&message.type!=='P03_REVIEW_GET')error('REVIEW_HISTORICAL_NO_RETRY');
      if(message.type==='P03_REVIEW_START')return {ok:true,result:await start(message,sender)};
      if(message.type==='P03_REVIEW_STATUS'){trusted(sender,'popup.html');return {ok:true,result:await currentInfo()};}
      if(message.type==='P03_REVIEW_RESUME')return {ok:true,result:await resume(message,sender)};
      if(message.type==='P03_REVIEW_BIND')return await bind(message,sender);
      if(message.type==='P03_REVIEW_CHUNK')return await chunk(message,sender);
      if(message.type==='P03_REVIEW_EVENT'){
        const row=await store.get(message.sessionId);source(row,sender);if(!['capturing','transferring','assembling','arming'].includes(row.phase))error('REVIEW_REPLAY_HOLD');
        // Never forward page-supplied error strings to extension UI or logs.
        await cancelRow(row,message.event==='cancel'?'REVIEW_CANCELLED':'REVIEW_CAPTURE_HOLD');return {ok:true};
      }
      trusted(sender,'review.html');if(!uuid.test(message.sessionId||''))error('REVIEW_UNTRUSTED');
      if(message.type==='P03_REVIEW_GET'&&message.sessionId==='fc90f416-1e6f-4eb9-a528-48b7774ccc6f'){const p=recovery?await recovery.policy():null;const r=await store.get(message.sessionId);if(r?.phase==='archived_unresolved')return {ok:true,result:{id:message.sessionId,phase:p?.hold?'recovery_hold':'archived_unresolved',reason:'UNRESOLVED_HISTORICAL_IMPORT',retryAllowed:false}};}
      if(message.type==='P03_REVIEW_GET'){let r=await store.get(message.sessionId);if(r?.phase==='importing'&&!bridge.busy()){r=await store.change(r.id,(current,s)=>{if(current?.phase!=='importing')return current;const recovered={...current,phase:'unconfirmed',code:'REVIEW_IMPORT_UNCONFIRMED',expires:Number.MAX_SAFE_INTEGER};s.put(recovered);return recovered;});}return {ok:true,result:r&&(r.expires>now()||['done','cancelled'].includes(r.phase))?summary(r):{phase:'expired',code:'REVIEW_EXPIRED'}};}
      if(message.type==='P03_REVIEW_CONFIRM')return {ok:true,result:await confirm(message,sender)};
      if(message.type==='P03_REVIEW_CANCEL'){await cancelRow(await store.get(message.sessionId));return {ok:true};}
      error('REVIEW_COMMAND_HOLD');
    }catch(e){const code=/^REVIEW_[A-Z_]+$/.test(e.message)?e.message:'REVIEW_INTERNAL_HOLD';return {ok:false,error:code,...(code==='REVIEW_BUSY'&&message.type==='P03_REVIEW_START'?{review:await currentInfo()}: {})};}
  }
  async function invalidate(tabId,removed=false){for(const row of await store.all())if(!recovery?.permanent(row.id)&&(row.tabId===tabId||removed&&row.reviewTabId===tabId)&&!['done','cancelled','expired'].includes(row.phase))await cancelRow(row,'REVIEW_DOCUMENT_HOLD');}
  async function busy(){const p=recovery?await recovery.policy():null;return p?.hold|| (p?p.rows:await store.all()).some(r=>!p?.retained.has(r.id)&&blocks(r));}
  async function standaloneAllowed(){const policy=recovery?await recovery.policy():null;if(bridge.busy()||recovery&&!(recovery.downloadAllowed?await recovery.downloadAllowed():!await recovery.maintenance()))return false;return !(await store.all()).some(r=>!policy?.retained?.has(r.id)&&(capturePhases.includes(r.phase)||['importing','cancelling'].includes(r.phase)||r.phase==='unconfirmed'&&r.id!=='fc90f416-1e6f-4eb9-a528-48b7774ccc6f'));}
  return {handle,invalidate,busy,standaloneAllowed,selection,glb};
}
if(typeof module!=='undefined')module.exports={createP03ReviewController};

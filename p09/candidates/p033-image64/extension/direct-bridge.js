/* Extension service worker only. Website messages cannot start these jobs. */
const DirectBridge = (() => {
  const LIMIT=32*1024*1024, REVIEW_GLB_LIMIT=128*1024*1024, CHUNK=256*1024;
  const ENDPOINTS=Object.freeze({blender:'http://127.0.0.1:17553/v1',maya:'http://127.0.0.1:17556/v1'});
  let running=null,latestJob=null;
  const pending=new Map();
  const NATIVE_HOST='com.meshscout.bridge';
  const PREQUEUE_TEXT=Object.freeze({
    PAYLOAD_IMAGE_LIMIT:'Текстура не прошла проверку размера и объёма памяти.',
    PAYLOAD_IMAGE_BUDGET:'Текстуры вместе превышают допустимый объём памяти.',
    PAYLOAD_IMAGE_BYTES_LIMIT:'Встроенная текстура превышает допустимый размер файла.'
  });
  function isPrequeueRejection(receipt,expected){
    return Boolean(expected?.sessionId&&expected?.jobId&&expected?.sha256&&
      receipt?.proofschema==='mesh-scout-prequeue-rejection/v1'&&
      receipt.status==='error'&&receipt.result==='REJECTED'&&
      receipt.failure_stage==='payload_validation'&&receipt.import_outcome==='REJECTED_BEFORE_QUEUE'&&
      receipt.scene_import_started===false&&receipt.no_scene_changes===true&&receipt.no_scene_changes_scope==='this_job'&&
      receipt.clean_delivered===false&&receipt.raw_delivered===false&&receipt.rollback===undefined&&
      receipt.job_id===expected.jobId&&receipt.payload_sha256===expected.sha256&&
      receipt.review_provenance?.session_id===expected.sessionId&&
      ['clean','raw_preserve'].includes(expected.mode)&&receipt.requested_mode===expected.mode&&
      Object.hasOwn(PREQUEUE_TEXT,receipt.error_code));
  }
  // Diagnostic vocabulary only: never expose page errors, source paths or keys.
  const FAILURE_TEXT=Object.freeze({
    SOURCE_URL_UNAVAILABLE:'Источник модели недоступен. Проверь страницу и выбранный файл.',
    CAPTURE_SOURCE_UNAVAILABLE:'Нет результата захвата WebGL. Включи поиск и дождись отрисовки сцены.',
    CAPTURE_TIMEOUT:'Истекло время ожидания захвата WebGL. Проверь отрисовку сцены.',
    CAPTURE_TRANSFER_INVALID:'Данные захвата WebGL не прошли проверку.',
    SOURCE_DATA_INVALID:'Исходные данные модели не прошли проверку.',
    OPERATION_CANCELLED:'Отменено',
    CANCELLATION_UNCONFIRMED:'Отмена не подтверждена. Импорт мог уже начаться; проверь выбранную программу.',
    RECEIVER_UNAVAILABLE:'Получатель не подтвердил подключение. Проверь выбранную программу и Bridge.',
    TRANSFER_RESULT_UNCONFIRMED:'Не удалось подтвердить результат передачи. Проверь состояние задания.'
  });
  function failure(code){return Object.assign(Error(FAILURE_TEXT[code]),{meshScoutFailure:code});}
  async function bootstrap(force=false){
    const saved=await chrome.storage.local.get('bridgeToken');
    if(saved.bridgeToken && !force)return {paired:true,source:'saved'};
    if(!chrome.runtime.sendNativeMessage)throw Error('Native Messaging недоступен в Chrome.');
    let answer;
    try{answer=await chrome.runtime.sendNativeMessage(NATIVE_HOST,{cmd:'bootstrap'});}
    catch(e){throw Error('Установщик Mesh Scout не найден. Запусти MeshScout-Setup-P09.exe: '+String(e.message||e).slice(0,150));}
    if(!answer?.ok || typeof answer.token!=='string' || !/^[a-zA-Z0-9_-]{32,128}$/.test(answer.token))
      throw Error('Native Bridge: нет действующего ключа. Запусти Repair в Mesh Scout Setup.');
    await chrome.storage.local.set({bridgeToken:answer.token});
    return {paired:true,source:'native'};
  }

  async function status(value,job=running){
    if(job&&job!==latestJob)return;
    if(job?.cancelRequested&&!['OPERATION_CANCELLED','CANCELLATION_UNCONFIRMED'].includes(value.code))return;
    await chrome.storage.session.set({directStatus:{...value,target:job?.target||'blender',cleanRequested:job?.cleanMaya===true,stage:job?.stage||null}});
  }
  async function request(path,options={},job=running){
    const target=job?.target||'blender',signal=job?.controller.signal;
    let {bridgeToken}=await chrome.storage.local.get('bridgeToken');
    if(!bridgeToken){await bootstrap();bridgeToken=(await chrome.storage.local.get('bridgeToken')).bridgeToken;}
    try {
      signal?.throwIfAborted();
      let r=await fetch(ENDPOINTS[target]+path,{method:'POST',...options,headers:{Authorization:'Bearer '+bridgeToken,...options.headers},
        signal:AbortSignal.any([AbortSignal.timeout(12000),...(signal?[signal]:[])])});
      // An installer repair may have rotated the key. Retry health only to avoid repeating an upload.
      if(r.status===403 && path==='/health'){
        try{await bootstrap(true);bridgeToken=(await chrome.storage.local.get('bridgeToken')).bridgeToken;
          r=await fetch(ENDPOINTS[target]+path,{method:'POST',...options,headers:{Authorization:'Bearer '+bridgeToken,...options.headers},
            signal:AbortSignal.any([AbortSignal.timeout(12000),...(signal?[signal]:[])])});}catch(_){}
      }
      const data=await r.json();signal?.throwIfAborted();if(!r.ok)throw Error(data.error||'Bridge HTTP '+r.status);return data;
    }catch(e){if(e instanceof TypeError)throw Error((target==='maya'?'Maya':'Blender')+' не запущена или Bridge не активен. Открой DCC после установки.');throw e;}
  }
  async function fetchAsset(url){
    url=MeshSourcePolicy.validate(url,running.page,running.origins);
    let r;
    try{r=await fetch(url,{redirect:'error',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.any([running.controller.signal,AbortSignal.timeout(20000)])});}
    catch(error){if(running.controller.signal.aborted)throw error;throw failure('SOURCE_URL_UNAVAILABLE');}
    if(!r.ok)throw failure('SOURCE_URL_UNAVAILABLE');
    if(Number(r.headers.get('Content-Length'))>LIMIT)throw Error('Лимит 32 MiB');
    const reader=r.body.getReader(),pieces=[];let size=0;
    while(true){let result;
      try{result=await reader.read();}catch(error){if(running.controller.signal.aborted)throw error;throw failure('SOURCE_URL_UNAVAILABLE');}
      const {done,value}=result;if(done)break;size+=value.length;
      if(size>LIMIT){await reader.cancel();throw Error('Лимит 32 MiB');}pieces.push(value);}
    return new Uint8Array(await new Blob(pieces).arrayBuffer());
  }
  async function packageAsset(item){
    const main=await fetchAsset(item.url);
    item={...item,format:MeshSourcePolicy.sniff(main,item.format)};
    if(item.format==='GLB')return {blob:new Blob([main]),kind:'glb'};
    if(item.format==='FBX')throw Error('FBX_DIRECT_HOLD: external paths in arbitrary FBX require isolated local import');
    const entries=[],warnings=[],rewrites=[];let total=main.length;
    entries.push({name:'originals/model.source',bytes:main});total+=main.length;
    async function dep(url,name){
      if(entries.length>=145)throw Error('Лимит 150 файлов');
      // Dependencies may be publicly hosted elsewhere, but never include credentials.
      const bytes=await fetchAsset(url);total+=bytes.length;if(total>LIMIT)throw Error('Пакет больше 32 MiB');
      entries.push({name,bytes});rewrites.push({source_path:new URL(url).pathname,target:name,sha256:new MeshSHA256().update(bytes).hex()});return bytes;
    }
    let plan,root;
    if(item.format==='GLTF'){
      plan=MeshPackage.planGltf(main,item.url);root='scene.gltf';
      const document=JSON.parse(new TextDecoder().decode(plan.bytes)),missing=new Set();
      const imagePaths=new Set((document.images||[]).map(i=>i.uri));
      for(const d of plan.deps){
        try{await dep(d.url,d.target);}catch(e){
          if(!imagePaths.has(d.target)||/лимит|MiB|150/i.test(e.message))throw e;
          missing.add(d.target);warnings.push('Missing texture: '+d.target);
        }
      }
      if(missing.size){
        const imageMap=new Map(),textureMap=new Map();
        document.images=(document.images||[]).filter((image,i)=>{if(missing.has(image.uri))return false;imageMap.set(i,imageMap.size);return true;});
        document.textures=(document.textures||[]).filter((texture,i)=>{if(texture.source!==undefined&&!imageMap.has(texture.source))return false;textureMap.set(i,textureMap.size);if(texture.source!==undefined)texture.source=imageMap.get(texture.source);return true;});
        for(const material of document.materials||[]){
          for(const owner of [material,material.pbrMetallicRoughness||{}])for(const key of ['baseColorTexture','metallicRoughnessTexture','normalTexture','occlusionTexture','emissiveTexture']){
            if(owner[key]){const index=textureMap.get(owner[key].index);if(index===undefined)delete owner[key];else owner[key].index=index;}
          }
        }
        plan.bytes=new TextEncoder().encode(JSON.stringify(document));
      }
    }else if(item.format==='OBJ'){
      plan=MeshPackage.planObj(main,item.url);root='scene.obj';
      for(const d of plan.deps){
        let data;
        try{data=await fetchAsset(d.url);}catch(e){
          if(/лимит|MiB/i.test(e.message))throw e;
          warnings.push('Missing material: '+d.target);
          plan.bytes=new TextEncoder().encode(new TextDecoder().decode(plan.bytes).split('\n').filter(line=>line.trim()!=='mtllib '+d.target).join('\n'));
          continue;
        }
        total+=data.length;if(total>LIMIT||entries.length>=145)throw Error('Лимит пакета 32 MiB / 150 файлов');
        entries.push({name:'originals/'+MeshPackage.safeSlug(d.target)+'.source',bytes:data});total+=data.length;
        const mtl=MeshPackage.planMtl(data,d.url),missing=[];
        for(const t of mtl.deps){
          try{await dep(t.url,t.target.replace('textures/','textures/'+MeshPackage.safeSlug(d.target)+'_'));}
          catch(e){if(/лимит|MiB|150/i.test(e.message))throw e;missing.push('../'+t.target);warnings.push('Missing texture: '+t.target);}
        }
        let text=new TextDecoder().decode(mtl.bytes).split('\n').filter(line=>!missing.some(path=>line.trim().endsWith(path))).join('\n');
        text=text.replaceAll('../textures/','../textures/'+MeshPackage.safeSlug(d.target)+'_');
        entries.push({name:d.target,text});
      }
    }else throw Error('Прямой импорт: GLB, GLTF, OBJ или текущая WebGL-сцена');
    entries.unshift({name:root,bytes:plan.bytes});
    entries.push({name:'mesh-scout-manifest.json',text:JSON.stringify({protocol:'mesh-scout/v1',root_asset:root,warnings,rewrites,original_root:'originals/model.source',
      source_host:new URL(item.url).hostname,license:'unverified'})});
    const blob=MeshZip.makeZip(entries);if(blob.size>LIMIT)throw Error('Пакет больше 32 MiB');
    return {blob,kind:'zip'};
  }
  /* P09.3: Fidelity warnings do not imply missing images. This is also
   * compatible with old installed Maya bridges that report missing_assets
   * as warnings.length until their addon is upgraded. */
  function missingWarningsCount(warnings){
    const prefixes=/^(?:missing texture:|missing material:|NO_ORIGINAL_IMAGE_BYTES:|INVALID_TEXTURE:)/i;
    return new Set(warnings.map(w=>String(w).trim()).filter(w=>prefixes.test(w))).size;
  }
  function formatReceipt(receipt,target='blender',cleanRequested=false){
    if(receipt?.proofschema==='mesh-scout-prequeue-rejection/v1'&&Object.hasOwn(PREQUEUE_TEXT,receipt.error_code))
      return 'Импорт не запускался. '+PREQUEUE_TEXT[receipt.error_code]+' Закрой эту попытку; Raw не обходит проверку текстур.';
    if(target==='maya'&&(receipt?.maya_mode==='raw_preserve'||receipt?.raw_status)){
      return receipt?.maya_mode==='raw_preserve'&&receipt?.raw_status==='RAW_IMPORTED_WITH_WARNINGS'&&receipt?.raw_delivered===true&&receipt?.status==='done'&&receipt?.rollback?.status==='NOT_REQUIRED'
        ?'Raw импортирован с предупреждениями · Без сварки и нормализации · Точность FBX проверена в пределах поддерживаемой геометрии'
        :'Raw не подтверждён · HOLD · Проверь результат и журнал задания';
    }
    if(target==='maya'&&(cleanRequested||receipt?.clean_maya===true||receipt?.clean_status)){
      const code=receipt?.clean_status;
      if(code==='CLEAN_PASS'&&receipt?.clean_delivered===true&&receipt?.status==='done'&&receipt?.rollback?.status==='NOT_REQUIRED'){
        const count=value=>Number.isSafeInteger(value)&&value>=0?value:0;
        return 'Clean Maya Import завершён · FBX: fidelity PARTIAL · Материал: только BaseColor · Мешей: '+count(receipt.meshes)+' · Привязано карт: '+count(receipt.linked_images);
      }
      if(code==='CLEAN_ROLLBACK_HOLD'||receipt?.rollback?.status==='HOLD'){
        return 'Clean Maya Import не выполнен · Требуется ручная проверка · Очистка не подтверждена';
      }
      const reasons={CLEAN_UNITS_HOLD:'Нужны cm и ось Y вверх',TOPOLOGY_WELD_HOLD:'Неоднозначная топология',
        CLEAN_SOURCE_ATTRIBUTES_HOLD:'Недостаточно исходных UV или нормалей',MATERIAL_HOLD:'Не подтверждены материал или текстура',
        CLEAN_OWNERSHIP_HOLD:'Не подтверждено владение нодами',CLEAN_BUILD_ERROR:'Ошибка сборки',
        CLEAN_VERIFY_HOLD:'Проверка модели не пройдена',CLEAN_NAMING_HOLD:'Конфликт имён',
        CLEAN_SCENE_PRESERVATION_HOLD:'Изменилось состояние сцены',CLEAN_STATIC_ONLY_HOLD:'Поддерживаются статические модели'};
      if(['CLEAN_HOLD','CLEAN_ERROR','HOLD'].includes(code)){
        const text=['Clean Maya Import не выполнен',Object.hasOwn(reasons,receipt?.clean_reason)?reasons[receipt.clean_reason]:'Проверка импорта не пройдена'];
        if(receipt?.clean_delivered===false&&receipt?.rollback?.status==='PASS')text.push('Объекты этого импорта очищены');
        return text.join(' · ');
      }
      return 'Clean Maya Import не подтверждён · Получатель не поддерживает текущий протокол · Требуется ручная проверка';
    }
    const warnings=Array.isArray(receipt?.warnings)?receipt.warnings:[];
    const isMaya=target==='maya';
    const missing=isMaya ? missingWarningsCount(warnings)
      : Number.isSafeInteger(receipt?.missing_assets) && receipt.missing_assets>0 ? receipt.missing_assets : 0;
    const partial=receipt?.result==='PARTIAL';
    const heading=partial && isMaya ? 'Импортировано в Maya · FBX: частичная точность'
      : partial ? 'Импортировано частично'
      : warnings.length ? 'Импортировано с предупреждениями' : 'Импортировано';
    const lines=[heading,
      'Мешей: '+(receipt?.meshes??0),
      'UV: '+(receipt?.uv_layers??receipt?.uv??0),
      'Текстур: '+(receipt?.images??0),
      'Привязано: '+(receipt?.linked_images??0)];
    if(missing>0)lines.push('Отсутствует файлов: '+missing);
    if(warnings.length)lines.push('Предупреждений: '+warnings.length);
    return lines.join(' · ');
  }
  async function upload(blob,kind,host,limit=LIMIT){
    const sizeError='Лимит передачи '+(limit/(1024*1024))+' MiB';
    let reader;
    if(typeof blob==='string'){
      blob=MeshSourcePolicy.validate(blob,running.page,running.origins);
      const response=await fetch(blob,{redirect:'error',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.any([running.controller.signal,AbortSignal.timeout(30000)])});
      if(!response.ok)throw Error('Модель HTTP '+response.status);
      if(Number(response.headers.get('Content-Length'))>limit)throw Error(sizeError);
      reader=response.body.getReader();
    }else{
      if(blob.size>limit)throw Error(sizeError);
      reader=blob.stream().getReader();
    }
    const id=crypto.randomUUID();running.id=id;
    // Persist the receiver identity before any upload POST; a worker restart is HOLD.
    if(running.onJobAssigned)await running.onJobAssigned(id);
    await request('/uploads/'+id,{method:'POST',body:JSON.stringify({kind,source_host:host||'page',
      ...(running.target==='maya'&&running.cleanMaya?{clean_maya:true,asset_name:running.assetName}:{}),
      ...(running.mayaMode==='raw_preserve'?{maya_mode:'raw_preserve'}:{}),
      ...(running.reviewProvenance?{review_provenance:running.reviewProvenance}:{})})});
    await status({text:'Отправка'});
    const hash=new MeshSHA256();let offset=0;
    try{
      while(true){
        const {done,value}=await reader.read();if(done)break;
        for(let at=0;at<value.length;at+=CHUNK){
          const bytes=value.subarray(at,at+CHUNK);
          if(offset+bytes.length>limit)throw Error(sizeError);
          hash.update(bytes);
          await request('/uploads/'+id,{method:'PUT',headers:{'X-Offset':String(offset)},body:bytes});
          offset+=bytes.length;
        }
      }
    }finally{await reader.cancel().catch(()=>{});}
    const digest=hash.hex();
    const expected={jobId:id,sha256:digest,sessionId:running.reviewSessionId,mode:running.mayaMode};
    const committed=await request('/commit/'+id,{method:'POST',body:JSON.stringify({sha256:digest})});
    if(committed?.status==='error'||committed?.proofschema!==undefined||committed?.import_outcome==='REJECTED_BEFORE_QUEUE'){
      if(!isPrequeueRejection(committed,expected))throw failure('TRANSFER_RESULT_UNCONFIRMED');
      await status({text:formatReceipt(committed,'maya'),receipt:committed,error:true});return committed;
    }
    for(let i=0;i<180;i++){
      const receipt=await request('/jobs/'+id);
      if(receipt?.proofschema!==undefined||receipt?.import_outcome==='REJECTED_BEFORE_QUEUE'){
        if(!isPrequeueRejection(receipt,expected))throw failure('TRANSFER_RESULT_UNCONFIRMED');
        await status({text:formatReceipt(receipt,'maya'),receipt,error:true});return receipt;
      }
      if(running.reviewSessionId&&['done','error','cancelled'].includes(receipt.status)&&
        (receipt.job_id!==id||receipt.payload_sha256!==digest||receipt.review_provenance?.session_id!==running.reviewSessionId))throw failure('TRANSFER_RESULT_UNCONFIRMED');
      if(running.mayaMode==='raw_preserve'&&['done','error'].includes(receipt.status)){
        const ok=receipt.maya_mode==='raw_preserve'&&receipt.raw_status==='RAW_IMPORTED_WITH_WARNINGS'&&receipt.raw_delivered===true&&receipt.status==='done'&&receipt.rollback?.status==='NOT_REQUIRED';
        await status({text:formatReceipt(receipt,'maya'),receipt,error:!ok});return receipt;
      }
      if(running.target==='maya'&&(running.cleanMaya||receipt.clean_maya===true||receipt.clean_status)&&['done','error'].includes(receipt.status)){
        const ok=receipt.clean_status==='CLEAN_PASS'&&receipt.clean_delivered===true&&receipt.status==='done'&&receipt.rollback?.status==='NOT_REQUIRED';
        await status({text:formatReceipt(receipt,'maya',true),receipt,error:!ok});return receipt;
      }
      if(receipt.status==='done'){
        await status({text:formatReceipt(receipt,running?.target||'blender'),receipt});return receipt;
      }
      if(['error','cancelled'].includes(receipt.status))throw Error(receipt.error||'Отменено');
      await new Promise(r=>setTimeout(r,600));
    }
    throw Error('Импорт не завершён. Проверь выбранную программу и журнал Mesh Scout.');
  }
  async function captured(tabId,item,engine='basic'){
    const rid=crypto.randomUUID();
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>{pending.delete(rid);reject(failure('CAPTURE_TIMEOUT'));},engine.startsWith('ripper')?120000:12000);
      pending.set(rid,{tabId,frame:item?.frameId??0,next:0,size:0,parts:[],resolve,reject,timer});
      chrome.tabs.sendMessage(tabId,{type:'MESH_DIRECT_CAPTURE',rid,blobUrl:item?.url,engine},{frameId:item?.frameId??0}).catch(()=>{clearTimeout(timer);pending.delete(rid);reject(failure('CAPTURE_SOURCE_UNAVAILABLE'));});
    });
  }
  function chunk(message,sender){
    const p=pending.get(message.rid);
    if(!p||sender.tab?.id!==p.tabId||sender.frameId!==p.frame)return;
    try{
      if(message.error)throw failure('CAPTURE_SOURCE_UNAVAILABLE');
      if(message.index!==p.next++||typeof message.data!=='string'||message.data.length>CHUNK*1.34)throw Error('Invalid chunk');
      const data=Uint8Array.from(atob(message.data),c=>c.charCodeAt(0));p.size+=data.length;
      if(p.size>LIMIT)throw Error('GPU/BLOB больше 32 MiB');p.parts.push(data);
      if(message.last){clearTimeout(p.timer);pending.delete(message.rid);p.resolve(new Blob(p.parts));}
    }catch(e){clearTimeout(p.timer);pending.delete(message.rid);p.reject(Object.hasOwn(FAILURE_TEXT,e?.meshScoutFailure)?e:failure('CAPTURE_TRANSFER_INVALID'));}
  }
  async function start(tabId,item,candidates=[],engine='basic',target='blender',options={}){
    if(!['blender','maya'].includes(target))throw Error('Unknown DCC target');
    if(running)throw Error('Передача уже выполняется');
    const job=latestJob=running={controller:new AbortController(),target,stage:'receiver_health'};
    try{
      const saved=await chrome.storage.local.get('meshScoutCleanMaya');
      running.cleanMaya=target==='maya'&&(options.cleanMaya??saved.meshScoutCleanMaya)===true;
      running.assetName=String(options.assetName||item?.filename||'CapturedAsset').replace(/\.(glb|gltf|obj)$/i,'').slice(0,160);
      await status({text:'Подключение'});await request('/health');
      if(job.cancelRequested)throw failure('OPERATION_CANCELLED');
      running.stage='source_acquisition';
      const tab=await chrome.tabs.get(tabId);
      if(job.cancelRequested)throw failure('OPERATION_CANCELLED');
      running.page=tab.url;running.origins=(await chrome.storage.local.get('bridgeAllowedOrigins')).bridgeAllowedOrigins||[];
      if(job.cancelRequested)throw failure('OPERATION_CANCELLED');
      // A BIN is associated only when an observed glTF explicitly references its URL.
      if(item&&['BIN','UNKNOWN'].includes(item.format.toUpperCase())){
        const bytes=await fetchAsset(item.url);let isGlb=false;
        try{isGlb=MeshSourcePolicy.sniff(bytes)==='GLB';}catch(e){if(!e.message.startsWith('BIN_NEEDS_GLTF_METADATA'))throw e;}
        if(isGlb)item={...item,format:'GLB'};
        else{let match=null;
          for(const candidate of candidates.filter(x=>x.format.toUpperCase()==='GLTF').slice(0,12)){
            const bytes=await fetchAsset(candidate.url),doc=JSON.parse(new TextDecoder().decode(bytes));
            if(doc.asset?.version==='2.0'&&(doc.buffers||[]).some(b=>b.uri&&new URL(b.uri,candidate.url).href===item.url)){match=candidate;break;}
          }
          if(!match)throw Error('BIN_NEEDS_GLTF_METADATA: no observed glTF references this buffer');item=match;
        }
      }
      let payload;
      if(!item||item.source==='blob'){
        const blob=await captured(tabId,item,engine);
        if(item?.format==='GLTF'){
          const bytes=new Uint8Array(await blob.arrayBuffer());
          const plan=MeshPackage.planGltf(bytes,item.url);
          if(plan.deps.length)throw Error('BLOB GLTF: внешние зависимости недоступны; выбери сетевой GLTF.');
          payload={kind:'zip',blob:MeshZip.makeZip([{name:'scene.gltf',bytes},{name:'mesh-scout-manifest.json',text:JSON.stringify({root_asset:'scene.gltf',warnings:[]})}])};
        }else payload={blob,kind:'glb'};
      }
      else payload=await packageAsset(item);
      if(job.cancelRequested)throw failure('OPERATION_CANCELLED');
      running.stage='upload_and_import';
      return await upload(payload.blob,payload.kind,new URL(tab.url).hostname);
    }catch(e){
      // cancel() owns the only cancellation verdict. Keep this job busy until
      // its acknowledgement settles; an aborted poll cannot prove rollback.
      if(job.cancelRequested){await job.cancelPromise;throw e;}
      const code=job.cancelRequested?'OPERATION_CANCELLED':Object.hasOwn(FAILURE_TEXT,e?.meshScoutFailure)?e.meshScoutFailure:
        job.stage==='receiver_health'?'RECEIVER_UNAVAILABLE':
        job.stage==='source_acquisition'?'SOURCE_DATA_INVALID':'TRANSFER_RESULT_UNCONFIRMED';
      const text=code==='OPERATION_CANCELLED'?'Отменено':job.cleanMaya?
        (job.stage==='upload_and_import'?'Clean Maya Import не подтверждён · ':'Clean Maya Import не выполнен · ')+FAILURE_TEXT[code]:
        FAILURE_TEXT[code];
      await status({text,error:code!=='OPERATION_CANCELLED',code},job);throw e;
    }
    finally{if(job.cancelPromise)await job.cancelPromise;if(running===job)running=null;}
  }
  async function cancel(){
    if(!running)return;
    const current=running,id=current.id;
    if(current.cancelPromise)return current.cancelPromise;
    current.cancelRequested=true;current.controller.abort();
    for(const [rid,p] of pending){clearTimeout(p.timer);p.reject(failure('OPERATION_CANCELLED'));pending.delete(rid);}
    current.cancelPromise=(async()=>{
      let confirmed=!id;
      if(id){
        // A separate bounded request must never revive the upload controller.
        const cancelContext={target:current.target,controller:new AbortController()};
        try{confirmed=(await request('/cancel/'+id,{method:'POST'},cancelContext))?.status==='cancelled';}catch(_){}
      }
      const code=confirmed?'OPERATION_CANCELLED':'CANCELLATION_UNCONFIRMED';
      await status({text:FAILURE_TEXT[code],error:!confirmed,code},current);
      return {confirmed,code};
    })();
    return current.cancelPromise;
  }
  async function sendPrepared(tabId,bytes,options){
    if(running)throw failure('TRANSFER_RESULT_UNCONFIRMED');
    if(!(bytes instanceof Uint8Array)||bytes.length>REVIEW_GLB_LIMIT||!['clean','raw_preserve'].includes(options?.mayaMode))throw failure('SOURCE_DATA_INVALID');
    const actual=new MeshSHA256().update(bytes).hex();if(actual!==options.sha256)throw failure('SOURCE_DATA_INVALID');
    const job=latestJob=running={controller:new AbortController(),target:'maya',stage:'receiver_health',
      cleanMaya:options.mayaMode==='clean',mayaMode:options.mayaMode,assetName:options.assetName,
      reviewSessionId:options.sessionId,reviewProvenance:options.reviewProvenance,onJobAssigned:options.onJobAssigned};
    try{
      await status({text:'Подключение после подтверждения выбора'});
      const health=await request('/health');
      if(job.cancelRequested)throw failure('OPERATION_CANCELLED');
      if(!Array.isArray(health.features)||!health.features.includes('review_provenance_v1')||job.mayaMode==='raw_preserve'&&!health.features.includes('maya_raw_preserve_v1')){
        const receipt={status:'error',maya_mode:job.mayaMode,clean_status:job.cleanMaya?'CLEAN_HOLD':undefined,
          clean_delivered:false,raw_delivered:false,raw_status:job.cleanMaya?undefined:'RAW_UNSUPPORTED_HOLD',rollback:{status:'PASS'}};
        await status({text:'HOLD · Bridge не поддерживает подтверждённый Preview · Обновление требуется отдельно',receipt,error:true});return receipt;
      }
      job.stage='upload_and_import';return await upload(new Blob([bytes]),'glb','review',REVIEW_GLB_LIMIT);
    }catch(e){
      if(job.cancelRequested){await job.cancelPromise;throw e;}
      await status({text:'Результат отправки не подтверждён · Повторная отправка заблокирована',error:true,code:'TRANSFER_RESULT_UNCONFIRMED'},job);throw e;
    }finally{if(job.cancelPromise)await job.cancelPromise;if(running===job)running=null;}
  }
  async function cancelPrepared(sessionId){return running?.reviewSessionId===sessionId?cancel():{confirmed:false,code:'CANCELLATION_UNCONFIRMED'};}
  return {start,sendPrepared,cancelPrepared,cancel,chunk,request,bootstrap,formatReceipt,isPrequeueRejection,busy:()=>!!running};
})();

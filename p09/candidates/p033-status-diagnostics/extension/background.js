/* Mesh Scout v0.3: opt-in per-tab request inspector, model catalog and blob bridge. */
importScripts('detector.js');
importScripts('source-policy.js','package-core.js','zip-store.js','sha256.js','direct-bridge.js');
importScripts('review-store.js','review-controller.js','recovery-codec.js','recovery-core.js','recovery-diagnostics.js','recovery-machine.js','review-retirement.js');
const diagnosticTabs=new Set();
const P032Diagnostics=createP032ReadonlyDiagnostics({chrome,onAuthorized:tabId=>diagnosticTabs.add(tabId)});
async function invalidateExistingReview(tabId,removed=false){if(diagnosticTabs.has(tabId)){if(removed)diagnosticTabs.delete(tabId);return;}if(!(await indexedDB.databases()).some(x=>x.name==='mesh-scout-review-v1'))return;await P03Review.invalidate(tabId,removed);}
const P031Recovery=createP031Recovery({store:P03ReviewStore,chrome,bridge:DirectBridge,captureIdle:()=>Array.from(stateCache.values()).every(s=>s.recoveryCapturePending!==true&&['idle','ready','done','error','stopped'].includes(s.ripper?.status)&&['idle','ready','saved','empty','error','stopped'].includes(s.gpu?.status))});
const P032Machine=createP032MachineRecovery({store:P03ReviewStore,diagnostics:P032Diagnostics,recovery:P031Recovery,chrome});
P031Recovery.attachMachine(P032Machine);
const P033Retirement=createP033ReviewRetirement({store:P03ReviewStore,chrome,recovery:P031Recovery,machine:P032Machine});
P031Recovery.attachRetirement(P033Retirement);
P032Diagnostics.attachMachineVerifier(P032Machine.diagnostic);
const P03Review=createP03ReviewController({store:P03ReviewStore,chrome,bridge:DirectBridge,recovery:P031Recovery});
chrome.tabs.onUpdated.addListener((tabId,change,tab)=>{if((change.url||tab?.url)===chrome.runtime.getURL('recovery.html')){diagnosticTabs.add(tabId);return;}diagnosticTabs.delete(tabId);if(change.status==='loading'||change.url)void invalidateExistingReview(tabId).catch(()=>{});if(change.status==='complete')void putInQueue(tabId,async()=>{await restored;const s=stateCache.get(tabId);if(s?.enabled===false&&s.recoveryStopPending===true){s.recoveryCapturePending=false;s.recoveryStopPending=false;await storeState(s);}});});
const MAX_PER_ROLE = 200;
const MAX_REQUESTS = 350;
const TAB_PREFIX = 'mesh_scout_tab_';
const stateCache = new Map();
const queues = new Map();
const knownBlobFormats = new Set(['GLB','GLTF','OBJ','STL','PLY','USDZ','FBX','BIN']);

const restored = chrome.storage.session.get(null).then(snapshot => {
  for (const [key, state] of Object.entries(snapshot)) {
    if (!key.startsWith(TAB_PREFIX)) continue;
    const tabId = Number(key.slice(TAB_PREFIX.length));
    if (Number.isInteger(tabId) && !stateCache.has(tabId)) stateCache.set(tabId, normalizeState(state, tabId));
  }
}).catch(() => {});
function blankState(tabId, pageUrl = '') {
  return {tabId, enabled:false, engine:'ripper', pageUrl, startedAt:null, models:[], resources:[], requests:[], gpu:{status:'idle'},ripper:{status:'idle'}};
}
function normalizeState(state, tabId) {
  return {...blankState(tabId), ...state, models:state.models || [], resources:state.resources || [], requests:state.requests || [], gpu:state.gpu || {status:'idle'},engine:state.engine==='basic'?'basic':'ripper',ripper:state.ripper || {status:'idle'}};
}
function putInQueue(tabId, fn) {
  const last = queues.get(tabId) || Promise.resolve();
  const next = last.catch(() => {}).then(fn);
  queues.set(tabId, next);
  void next.finally(() => { if (queues.get(tabId) === next) queues.delete(tabId); }).catch(() => {});
  return next;
}
async function storeState(state) {
  stateCache.set(state.tabId, state);
  await chrome.storage.session.set({[`${TAB_PREFIX}${state.tabId}`]:state});
  const count = state.models.length;
  await chrome.action.setBadgeText({tabId:state.tabId,text:count ? String(Math.min(count,999)) : ''}).catch(()=>{});
  await chrome.action.setBadgeBackgroundColor({tabId:state.tabId,color:state.enabled ? '#57D6A0' : '#758398'}).catch(()=>{});
}
function mergeAsset(state, asset) {
  const bucket = asset.role === 'model' ? state.models : state.resources;
  const existing = bucket.find(item => item.url === asset.url);
  if (existing) {
    if (asset.bytes) existing.bytes = asset.bytes;
    if (asset.mime) existing.mime = asset.mime;
    if (asset.source === 'network') existing.source = 'network';
    return;
  }
  if (bucket.length < MAX_PER_ROLE) bucket.push(asset);
}
function mergeRequest(state, entry) {
  const existingIndex = state.requests.findIndex(item => item.url === entry.url);
  if (existingIndex >= 0) {
    const old = state.requests.splice(existingIndex,1)[0];
    if (!entry.bytes) entry.bytes = old.bytes;
  }
  state.requests.push(entry);
  if (state.requests.length > MAX_REQUESTS) state.requests.shift();
}
function resetIfNavigated(state, url) {
  if (state.pageUrl !== url) {
    state.pageUrl = url;
    state.models = []; state.resources = []; state.requests = [];
    state.gpu={status:state.enabled?'ready':'idle'};state.ripper={status:state.enabled?'ready':'idle'};
  }
}
chrome.webRequest.onHeadersReceived.addListener(details => {
  if (details.tabId < 0 || (details.method && details.method !== 'GET')) return;
  if (details.statusCode >= 400 || details.statusCode < 200) return;
  // Keep headers out of storage: some servers send sensitive values.
  const req = MeshDetect.inspectRequest({
    url:details.url, headers:details.responseHeaders, method:details.method,
    statusCode:details.statusCode, type:details.type
  });
  if (!req) return;
  const asset = MeshDetect.detect({url:details.url,headers:details.responseHeaders,source:'network'});
  void putInQueue(details.tabId, async () => {
    await restored;
    const state = stateCache.get(details.tabId);
    if (!state || !state.enabled) return;
    if (details.type === 'main_frame') resetIfNavigated(state, details.url);
    if (asset) mergeAsset(state,asset);
    if (details.type !== 'main_frame') mergeRequest(state,req);
    await storeState(state);
  });
},{urls:['http://*/*','https://*/*']},['responseHeaders']);

chrome.tabs.onRemoved.addListener(tabId => {
  if(diagnosticTabs.delete(tabId))return;
  void invalidateExistingReview(tabId,true).catch(()=>{});
  void putInQueue(tabId,async () => {
    await restored;
    stateCache.delete(tabId);
    await chrome.storage.session.remove(`${TAB_PREFIX}${tabId}`);
    await cleanupScripts();
  });
});

function scanDocumentForModels() {
  const found = new Set();
  const attrs = ['src','href','data-src','data-model','data-url','data-file','data-asset','data-geometry'];
  const elements = document.querySelectorAll('a, source, model-viewer, a-scene, a-asset-item, [data-model], [data-src], [data-url], [data-file], link, iframe');
  for (const node of Array.from(elements).slice(0,4500)) {
    for (const attr of attrs) {
      const raw = node.getAttribute(attr);
      if (!raw || raw.length > 2048) continue;
      try {
        const u = new URL(raw,document.baseURI);
        if (u.protocol === 'http:' || u.protocol === 'https:') found.add(u.href);
      } catch (_) {}
      if (found.size >= 500) break;
    }
    if (found.size >= 500) break;
  }
  // Also detects models referenced by module scripts, JS config, and JSON-LD.
  // Only literal URLs are harvested. Never execute script content.
  for (const node of Array.from(document.querySelectorAll('script')).slice(0,80)) {
    const s = (node.textContent || '').slice(0,100000);
    const matches = s.match(/(?:https?:\/\/[^'"\s<>\\]+|[\w./-]+\.(?:glb|gltf|fbx|obj|stl|usdz|ply|3mf)(?:\?[^'"\s<>\\]*)?)/gi) || [];
    for (const raw of matches.slice(0,70)) {
      try {
        const u = new URL(raw,document.baseURI);
        if (u.protocol === 'http:' || u.protocol === 'https:') found.add(u.href);
      } catch (_) {}
      if (found.size >= 700) break;
    }
    if (found.size >= 700) break;
  }
  return Array.from(found).slice(0,700);
}
async function scanDom(tabId) {
  let result;
  try {
    result = await chrome.scripting.executeScript({target:{tabId,allFrames:true},func:scanDocumentForModels});
  } catch (_) {
    result = await chrome.scripting.executeScript({target:{tabId},func:scanDocumentForModels});
  }
  return result.flatMap(entry => Array.isArray(entry.result) ? entry.result : []).slice(0,1000);
}
function ensureTabId(id) { if (!Number.isInteger(id) || id < 0) throw new Error('Не удалось определить вкладку.'); }
function scriptId(url,world) {
  const u = MeshDetect.legalHttpUrl(url);
  if (!u) throw new Error('Для захвата нужна обычная страница.');
  let hash = 2166136261;
  for (const ch of `${u.protocol}//${u.hostname}`) hash = Math.imul(hash ^ ch.charCodeAt(0),16777619) >>> 0;
  return `meshscout_${world}_${hash.toString(16)}`;
}
function scriptMatch(url) {
  const u = MeshDetect.legalHttpUrl(url);
  if (!u) throw new Error('Неподдерживаемый адрес.');
  return `${u.protocol}//${u.hostname}/*`; // Match patterns omit custom ports.
}
async function registerSiteScripts(url,engine='basic') {
  const match = scriptMatch(url);
  // Exclusive hook engines per origin; never install both on the same new document.
  const advanced=engine==='ripper';
  const main=advanced ? ['blob-hook.js','vendor/webglripper/webglripper.js','vendor/webglripper/viewer.js'] : ['blob-hook.js','gpu-glb.js','gpu-hook.js'];
  const bridge=advanced ? ['blob-bridge.js','direct-page-bridge.js','ripper-bridge.js','p03-review-content.js'] : ['blob-bridge.js','gpu-bridge.js','direct-page-bridge.js'];
  const list = [
    {id:scriptId(url,'main'),js:main,world:'MAIN'},
    {id:scriptId(url,'bridge'),js:bridge,world:'ISOLATED'}
  ].map(row=>({...row,matches:[match],runAt:'document_start',allFrames:true,
    matchOriginAsFallback:true,persistAcrossSessions:false}));
  const available=await chrome.scripting.getRegisteredContentScripts();
  const existing=new Set(available.map(x=>x.id));
  const updates=list.filter(x=>existing.has(x.id));
  const additions=list.filter(x=>!existing.has(x.id));
  // Migrates existing v0.2 dynamic registrations without silently retaining old JS.
  if (updates.length) await chrome.scripting.updateContentScripts(updates);
  if (additions.length) await chrome.scripting.registerContentScripts(additions);
}
async function cleanupScripts() {
  const keep = new Set();
  for (const state of stateCache.values()) {
    if (state.enabled && MeshDetect.legalHttpUrl(state.pageUrl)) {
      keep.add(scriptId(state.pageUrl,'main'));
      keep.add(scriptId(state.pageUrl,'bridge'));
    }
  }
  const all = await chrome.scripting.getRegisteredContentScripts();
  const redundant = all.map(x=>x.id).filter(id=>id.startsWith('meshscout_') && !keep.has(id));
  if (redundant.length) await chrome.scripting.unregisterContentScripts({ids:redundant});
}
async function downloadAsset(tabId,url,saveAs=true) {
  const state = stateCache.get(tabId);
  const item = [...(state?.models||[]),...(state?.resources||[])].find(r=>r.url===url);
  if (!item) throw new Error('Файл больше не находится в списке.');
  if (item.source === 'blob') {
    const result = await chrome.scripting.executeScript({
      target:{tabId,frameIds:[item.frameId ?? 0]},world:'MAIN',
      func:(uri,name)=>window.dispatchEvent(new CustomEvent('meshscout:download-blob',{detail:{url:uri,filename:name}})),
      args:[item.url,MeshDetect.safeFilename(item.filename)]
    });
    return result.length ? -1 : -2; // Native anchor is handled in the model's origin.
  }
  const origin = MeshDetect.legalHttpUrl(item.url);
  if (!origin) throw new Error('Неподдерживаемая ссылка.');
  const host = origin.hostname.replace(/[^a-zA-Z0-9._-]/g,'_').slice(0,70);
  return chrome.downloads.download({
    url:item.url,filename:`MeshScout/${host}/${MeshDetect.safeFilename(item.filename)}`,
    conflictAction:'uniquify',saveAs
  });
}

async function handleMessage(message){const native=['DIRECT_SEND','DIRECT_RIPPER_PICK'],capture=['BRIDGE_AUTO_SETUP','START_CAPTURE','SET_GPU_ENGINE','RIPPER_TRIGGER','GPU_GRAB','GPU_CAPTURE','CAPTURE_GPU','CLEAR'];return native.includes(message.type)||capture.includes(message.type)?P031Recovery.gate(message.type==='RIPPER_TRIGGER'&&message.action==='preview'?'download':native.includes(message.type)?'native':'capture',()=>dispatchMessage(message)):dispatchMessage(message);}
async function dispatchMessage(message) {
  await restored;
  const tabId = message?.tabId;
  ensureTabId(tabId);
  switch (message.type) {
    case 'BRIDGE_AUTO_SETUP': return await DirectBridge.bootstrap();
    case 'DIRECT_SEND': {
      if(await P03Review.busy())throw Error('Заверши или отмени открытый Preview.');
      if(DirectBridge.busy())throw Error('Передача уже выполняется');
      const state=stateCache.get(tabId);
      const item=message.url ? [...(state?.models||[]),...(state?.resources||[])].find(m=>m.url===message.url) : null;
      if(!message.url&&!state?.enabled)throw Error('Включи «Захват + перезагрузка» для WebGL-сцены.');
      if(message.url&&!item)throw Error('Выбранная модель исчезла; обнови список');
      const target=['blender','maya'].includes(message.target)?message.target:'blender';
      void DirectBridge.start(tabId,item,state?.models||[],state?.engine||'basic',target,
        {cleanMaya:message.cleanMaya===true,assetName:typeof message.assetName==='string'?message.assetName.slice(0,160):''}).catch(()=>{});
      return {started:true};
    }
    case 'DIRECT_CANCEL': await DirectBridge.cancel(); return {cancelled:true};
    case 'GET_STATE': return stateCache.get(tabId) || blankState(tabId);
    case 'START_CAPTURE': return putInQueue(tabId,async()=>{
      const tab = await chrome.tabs.get(tabId);
      if (!MeshDetect.legalHttpUrl(tab.url)) throw new Error('Открой обычную http(s)-страницу.');
      const state = stateCache.get(tabId) || blankState(tabId);
      await registerSiteScripts(tab.url,state.engine);
      resetIfNavigated(state,tab.url);
      state.enabled = true;
      state.startedAt = new Date().toISOString();
      state.gpu = {status:'ready',message:'Готов к захвату WebGL после перезагрузки.'};
      await storeState(state);
      await chrome.tabs.reload(tabId);
      return state;
    });
    case 'SET_GPU_ENGINE': return putInQueue(tabId,async()=>{
      const engine=message.engine;
      if(!['basic','ripper'].includes(engine))throw Error('Unknown GPU engine');
      const tab=await chrome.tabs.get(tabId);
      if(!MeshDetect.legalHttpUrl(tab.url))throw Error('Нужна обычная WebGL-страница.');
      const state=stateCache.get(tabId)||blankState(tabId);
      resetIfNavigated(state,tab.url);state.engine=engine;state.enabled=true;
      state.gpu={status:'ready'};state.ripper={status:'ready',text:'Перезагрузка страницы для раннего WebGL hook.'};
      await registerSiteScripts(tab.url,engine);
      await storeState(state);
      await chrome.tabs.reload(tabId);
      return state;
    });
    case 'RIPPER_TRIGGER': {
      if(!await P03Review.standaloneAllowed()||Array.from(stateCache.values()).some(s=>['waiting','capturing','exporting','preview','picking'].includes(s.ripper?.status)||['armed','busy'].includes(s.gpu?.status)))throw Error('Preview или отправка уже выполняется');
      const state=stateCache.get(tabId);
      if(!state?.enabled||state.engine!=='ripper')throw Error('Выбери WebGL Ripper и перезагрузи страницу.');
      if(!['preview','pick'].includes(message.action))throw Error('Unknown Ripper action');
      state.recoveryCapturePending=true;state.ripper={status:'waiting',text:'Ожидание Preview'};await storeState(state);
      const delivered=await chrome.tabs.sendMessage(tabId,{type:'MESH_RIPPER_TRIGGER',action:message.action})
        .catch(()=>{throw Error('Advanced Ripper не загружен. Перезагрузи вкладку.');});
      if(!delivered?.ok)throw Error('Advanced Ripper не ответил');
      return {armed:true};
    }
    case 'DIRECT_RIPPER_PICK': {
      if(await P03Review.busy())throw Error('Заверши или отмени открытый Preview.');
      const state=stateCache.get(tabId);
      if(!state?.enabled||state.engine!=='ripper')throw Error('Активируй WebGL Ripper');
      if(DirectBridge.busy())throw Error('Передача уже выполняется');
      const target=['blender','maya'].includes(message.target)?message.target:'blender';
      void DirectBridge.start(tabId,null,state.models||[],'ripper-pick',target).catch(()=>{});
      return {started:true};
    }
    case 'STOP_CAPTURE': return putInQueue(tabId,async()=>{
      const state = stateCache.get(tabId) || blankState(tabId);
      const wasRipper=state.engine==='ripper';
      state.enabled = false;
      state.recoveryStopPending=state.recoveryCapturePending===true;
      state.gpu={status:'stopped'};state.ripper={status:'stopped'};
      await storeState(state);
      try {
        await chrome.scripting.executeScript({target:{tabId,allFrames:true},world:'MAIN',
          func:()=>window.dispatchEvent(new Event('meshscout:stop'))});
      } catch (_) {}
      await cleanupScripts();
      if(wasRipper||state.recoveryStopPending)await chrome.tabs.reload(tabId).catch(()=>{});
      return state;
    });
    case 'CLEAR': return putInQueue(tabId,async()=>{
      const state = stateCache.get(tabId) || blankState(tabId);
      state.models=[];state.resources=[];state.requests=[];state.gpu={status:'ready'};
      await storeState(state);
      return state;
    });
    case 'SCAN_DOM': {
      const urls = await scanDom(tabId);
      return putInQueue(tabId,async()=>{
        const tab = await chrome.tabs.get(tabId);
        const state = stateCache.get(tabId) || blankState(tabId);
        if (!state.pageUrl) state.pageUrl=tab.url;
        for (const url of urls) {
          const asset = MeshDetect.detect({url,source:'dom'});
          if (asset) mergeAsset(state,asset);
        }
        await storeState(state);
        return {models:state.models.length,resources:state.resources.length};
      });
    }
    case 'PROMOTE_REQUEST': return putInQueue(tabId,async()=>{
      const state=stateCache.get(tabId);
      const req=state?.requests.find(r=>r.url===message.url);
      if (!req) throw new Error('Запрос исчез из журнала.');
      const format=String(message.format||'BIN').toUpperCase();
      if (!/^(GLB|GLTF|FBX|OBJ|STL|PLY|USD|USDZ|DAE|3MF|ZIP|BIN|OTHER)$/.test(format)) throw new Error('Неверный формат.');
      const rawName=MeshDetect.urlName(req.url)||'unknown';
      const filename=MeshDetect.safeFilename(`${rawName.replace(/\.[a-z0-9]{2,9}$/i,'')}.${format==='OTHER'?'bin':format.toLowerCase()}`);
      mergeAsset(state,{url:req.url,filename,format,role:'model',mime:req.mime,
        bytes:req.bytes,source:'manual',discoveredAt:new Date().toISOString()});
      await storeState(state);return state;
    });
    case 'CAPTURE_GPU': return putInQueue(tabId,async()=>{
      const state=stateCache.get(tabId);
      if(!state?.enabled)throw new Error('Нажми «Захват + перезагрузка» перед GPU Capture.');
      if(state.engine==='ripper')throw new Error('В Advanced режиме используй Ripper Preview или «В Blender».');
      const tab=await chrome.tabs.get(tabId);
      if(!MeshDetect.legalHttpUrl(tab.url))throw new Error('WebGL доступен только на обычных страницах.');
      state.recoveryCapturePending=true;state.gpu={status:'armed',message:'Ожидание WebGL'};await storeState(state);
      let delivered;
      try{delivered=await chrome.tabs.sendMessage(tabId,{type:'MESH_GPU_CAPTURE'});}
      catch(_){throw new Error('WebGL-сборщик ещё не загружен. Включи захват и перезагрузи страницу.');}
      if(!delivered?.ok)throw new Error('3D-сборщик не ответил. Перезагрузи страницу.');
      state.gpu={status:'armed',message:'Ожидание отрисовки WebGL (до 5 секунд)...'};
      await storeState(state);
      return {armed:true};
    });
    case 'DOWNLOAD': return {downloadId:await downloadAsset(tabId,message.url,true)};
    case 'DOWNLOAD_ALL': {
      const state=stateCache.get(tabId)||blankState(tabId);
      const items=state.models.slice(0,30);
      const report={started:0,failed:[]};
      for (const item of items) {
        try {await downloadAsset(tabId,item.url,false);report.started++;}
        catch(e){report.failed.push({file:item.filename,error:String(e.message||e)});}
      }
      return report;
    }
    case 'OPEN_PACKAGE': {
      const state=stateCache.get(tabId)||blankState(tabId);
      const item=state.models.find(x=>x.url===message.url);
      if (!item || !['GLTF','OBJ','GLB'].includes(item.format) || item.source==='blob')
        throw new Error('Пакетирование поддерживает только URL GLTF, OBJ и GLB.');
      await chrome.tabs.create({url:chrome.runtime.getURL(`collector.html?tab=${tabId}&id=${state.models.indexOf(item)}`)});
      return {opened:true};
    }
    case 'GET_PACKAGE_ITEM': {
      const state=stateCache.get(tabId)||blankState(tabId);
      const index=Number(message.index);
      const item=state.models[index];
      if (!Number.isSafeInteger(index)||index<0||!item||!['GLTF','OBJ','GLB'].includes(item.format)||item.source==='blob')
        throw new Error('Модель не найдена.');
      return {item,pageUrl:state.pageUrl};
    }
    default: throw new Error('Неизвестная команда.');
  }
}
chrome.runtime.onMessage.addListener((message,sender,sendResponse)=>{
  if (sender.id!==chrome.runtime.id) return false;
  if(message?.type==='P033_REVIEW_RETIRE_STATUS'){void restored.then(()=>P033Retirement.readStatus(message,sender)).then(sendResponse).catch(()=>sendResponse({ok:false,error:'RETIREMENT_STATUS_HOLD'}));return true;}
  if(message?.type==='P033_REVIEW_RETIRE_ONCE'){void restored.then(()=>P033Retirement.handle(message,sender)).then(sendResponse).catch(()=>sendResponse({ok:false,error:'RETIREMENT_UNCONFIRMED_HOLD'}));return true;}
  if(message?.type==='P032_RECOVERY_ARCHIVE_ONCE'){void restored.then(()=>P032Machine.handle(message,sender)).then(sendResponse).catch(()=>sendResponse({ok:false,error:'MACHINE_UNCONFIRMED_HOLD'}));return true;}
  if(message?.type==='P032_READONLY_DIAGNOSTICS'){void P032Diagnostics.handle(message,sender).then(sendResponse);return true;}
  if(String(message?.type).startsWith('P031_RECOVERY_')){sendResponse({ok:false,error:'RECOVERY_DIAGNOSTIC_ONLY_HOLD'});return false;}
  if(String(message?.type).startsWith('P03_REVIEW_')){
    void (async()=>{
      if(message.type==='P03_REVIEW_START'){
        await restored;const state=stateCache.get(message.tabId);
        if(!state?.enabled||state.engine!=='ripper')return {ok:false,error:'REVIEW_ENABLE_RIPPER'};
      }
      return ['P03_REVIEW_START','P03_REVIEW_CONFIRM','P03_REVIEW_CANCEL'].includes(message.type)?P031Recovery.gate(message.type==='P03_REVIEW_CONFIRM'?'native':'capture',()=>P03Review.handle(message,sender)):P03Review.handle(message,sender);
    })().then(sendResponse).catch(()=>sendResponse({ok:false,error:'REVIEW_INTERNAL_HOLD'}));return true;
  }
  if(message?.type==='DIRECT_CHUNK'){DirectBridge.chunk(message,sender);sendResponse({ok:true});return false;}
  if (message?.type === 'FOUND_BLOB') {
    if (!sender.tab?.id || !Number.isInteger(sender.frameId)) return false;
    const tabId=sender.tab.id;
    void putInQueue(tabId,async()=>{
      await restored;
      const state=stateCache.get(tabId);
      if (!state?.enabled) return;
      const b=message.blob;
      if (!b || typeof b.url!=='string' || !b.url.startsWith('blob:') || b.url.length>250 ||
          !knownBlobFormats.has(b.format) || !Number.isSafeInteger(b.bytes) || b.bytes<16 || b.bytes>250*1024*1024) return;
      // No blob content crosses into the extension. Only metadata.
      mergeAsset(state,{url:b.url,filename:MeshDetect.safeFilename(b.filename||`capture.${b.format.toLowerCase()}`),
        format:b.format,role:'model',mime:b.mime||'',bytes:b.bytes,source:'blob',frameId:sender.frameId,
        discoveredAt:new Date().toISOString()});
      await storeState(state);
    });
    return false;
  }
  if (message?.type==='RIPPER_STATUS') {
    if(!sender.tab?.id||!Number.isInteger(sender.frameId))return false;
    const tabId=sender.tab.id;
    void putInQueue(tabId,async()=>{
      await restored;
      const state=stateCache.get(tabId),r=message.ripper;
      if(!state?.enabled||state.engine!=='ripper'||!r||typeof r.status!=='string')return;
      state.ripper={status:r.status.slice(0,30),text:String(r.text||'').slice(0,240),
        meshes:Math.min(100000,Math.max(0,Number(r.meshes)||0)),
        textures:Math.min(100000,Math.max(0,Number(r.textures)||0)),
        failedTextures:Math.min(100000,Math.max(0,Number(r.failedTextures)||0))};
      await storeState(state);
    });
    return false;
  }
  if (message?.type==='GPU_RESULT') {
    if (!sender.tab?.id || !Number.isInteger(sender.frameId)) return false;
    const tabId=sender.tab.id;
    void putInQueue(tabId,async()=>{
      await restored;
      const state=stateCache.get(tabId);
      if(!state?.enabled || !state.gpu || !['armed','busy','ready'].includes(state.gpu.status))return;
      const gpu=message.gpu;if(!gpu || !['armed','saved','empty','error','busy'].includes(gpu.status))return;
      // Data from the website MAIN world is untrusted: clamp all string/numeric fields.
      const result={status:gpu.status,frameId:sender.frameId,
        message:String(gpu.reason||'').slice(0,240),
        timestamp:new Date().toISOString()};
      if(gpu.status==='saved'){
        result.filename=MeshDetect.safeFilename(String(gpu.filename||'webgl.glb'));
        for(const key of ['meshes','triangles','vertices','bytes','draws','errors']){
          const value=Number(gpu[key]);result[key]=Number.isSafeInteger(value)&&value>=0?Math.min(value,1e9):0;
        }
        result.warnings=Array.isArray(gpu.warnings)?gpu.warnings.slice(0,5).map(x=>String(x).slice(0,150)):[];
      }
      state.gpu=result;
      await storeState(state);
    });
    return false;
  }
  // Only our own chrome-extension:// pages (popup or collector) can issue commands.
  // Collector is an extension page hosted in a tab, so sender.tab alone isn't a rejection reason.
  if (sender.url && !sender.url.startsWith(chrome.runtime.getURL(''))) return false;
  if (!sender.url && sender.tab) return false;
  handleMessage(message).then(result=>sendResponse({ok:true,result}))
    .catch(error=>sendResponse({ok:false,error:String(error.message||error)}));
  return true;
});

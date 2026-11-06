'use strict';
let tabId=-1;
let current=null;
let view='models';
let lastSerialized='';
let noticeTimeout=0;
const el=id=>document.getElementById(id);
function notice(text,error=false){
  const toast=el('toast');toast.textContent=text;
  toast.classList.toggle('error',error);toast.classList.add('show');
  clearTimeout(noticeTimeout);noticeTimeout=setTimeout(()=>toast.classList.remove('show'),4000);
}
async function ask(type,extra={}){
  const response=await chrome.runtime.sendMessage({type,tabId,...extra});
  if(!response?.ok)throw new Error(response?.error||'Нет ответа расширения.');
  return response.result;
}
function formatSize(bytes){
  if(!bytes)return 'размер неизвестен';
  if(bytes<1024)return `${bytes} B`;
  if(bytes<1024*1024)return `${(bytes/1024).toFixed(1)} KB`;
  return `${(bytes/1024/1024).toFixed(1)} MB`;
}
function hostname(url){try{return new URL(url).hostname;}catch(_){return 'вкладка';}}
function setText(id,v){el(id).textContent=String(v);}
function button(text,label,css,handler){
  const b=document.createElement('button');b.type='button';b.textContent=text;
  b.title=label;b.className=css;b.addEventListener('click',handler);return b;
}
function selectFormat(){
  const s=document.createElement('select');s.className='format-select';s.title='Предполагаемый формат';
  for(const fmt of ['GLB','GLTF','FBX','OBJ','STL','PLY','USD','USDZ','DAE','3MF','ZIP','BIN','OTHER']){
    const o=document.createElement('option');o.value=fmt;o.textContent=fmt;s.append(o);
  }
  return s;
}
function showAssets(){
  const holder=el('items');holder.replaceChildren();
  const query=el('query').value.toLowerCase().trim();
  const onlyCandidates=el('candidates').checked;
  const filtered=[...(current?.[view]||[])].reverse().filter(item => {
    if(view==='requests' && onlyCandidates && !item.candidate)return false;
    return `${item.filename||item.name} ${item.format||item.mime} ${hostname(item.url)} ${item.url}`.toLowerCase().includes(query);
  }).slice(0,250);
  if(!filtered.length){
    const text=view==='requests' ? 'Здесь будут все запросы выбранной вкладки. Сними фильтр, чтобы увидеть остальные.' :
      view==='models' ? 'Моделей пока нет. Включи захват, перезагрузи сцену и посмотри Network.' : 'Сопутствующих файлов пока не найдено.';
    const empty=document.createElement('p');empty.className='empty';
    empty.textContent=query?'Нет совпадений.':text;holder.appendChild(empty);return;
  }
  for(const item of filtered){
    const card=document.createElement('article');card.className='asset';
    const icon=document.createElement('div');icon.className='file-icon';icon.textContent=item.format||'NET';
    if(view==='requests')icon.classList.add('network-icon');
    const copy=document.createElement('div');copy.className='asset-info';
    const name=document.createElement('div');name.className='asset-name';
    name.textContent=item.filename||item.name;name.title=item.url;
    const details=document.createElement('div');details.className='asset-meta';
    details.textContent=`${hostname(item.url)} · ${formatSize(item.bytes)} · ${item.source==='dom'?'HTML':item.source==='blob'?'BLOB':item.source==='manual'?'MANUAL':view==='requests'?item.mime||'request':'NETWORK'}`;
    const actions=document.createElement('div');actions.className='asset-actions';
    if(view==='requests'){
      const select=selectFormat();actions.append(select);
      actions.append(button('＋ В модели','Добавить запрос как 3D-файл','mini-button primary',async()=>{
        try{await ask('PROMOTE_REQUEST',{url:item.url,format:select.value});await reloadState(true);notice('Добавлен в модели.');}
        catch(e){notice(e.message,true);}
      }));
    }else{
      actions.append(button('⇩ Скачать',`Скачать ${item.filename}`,'mini-button primary',async()=>{
        try{await ask('DOWNLOAD',{url:item.url});notice('Загрузка отправлена в Chrome.');}
        catch(e){notice(e.message,true);}
      }));
      if(view==='models'&&['GLTF','OBJ','GLB'].includes(item.format)&&item.source!=='blob'){
        actions.append(button('▣ ZIP + файлы','Скачать модель с текстурами и буферами в ZIP','mini-button',async()=>{
          try{await ask('OPEN_PACKAGE',{url:item.url});}catch(e){notice(e.message,true);}
        }));
      }
    }
    actions.append(button('⧉ URL','Скопировать ссылку','mini-button ghost',async()=>{
      try{await navigator.clipboard.writeText(item.url);notice('URL скопирован.');}
      catch(_){notice('Не удалось скопировать ссылку.',true);}
    }));
    copy.append(name,details,actions);card.append(icon,copy);holder.append(card);
  }
}
function paint(state){
  current={...state,requests:state.requests||[]};
  setText('domain',hostname(state.pageUrl||''));
  setText('capture-status',state.enabled?'ON':'OFF');
  el('capture-status').classList.toggle('on',state.enabled);
  el('dot').classList.toggle('on',state.enabled);
  setText('models-num',state.models.length);
  setText('resources-num',state.resources.length);
  setText('format-num',current.requests.length);
  el('stop').disabled=!state.enabled;
  const advanced=state.engine==='ripper';
  setText('gpu-engine-label',advanced?'ADVANCED':'BASIC');
  el('gpu-engine').value=advanced?'ripper':'basic';
  el('gpu').disabled=!state.enabled||advanced;
  el('gpu').hidden=advanced;
  el('ripper-actions').hidden=!advanced;
  el('ripper-preview').disabled=!state.enabled||!advanced;
  el('download-preview').disabled=!state.enabled||!advanced;
  el('ripper-pick').disabled=!state.enabled||!advanced;
  const g=state.gpu||{status:'idle'};
  const m=el('gpu-summary'),r=state.ripper||{status:'idle'};
  m.dataset.status=advanced?r.status||'idle':g.status||'idle';
  if(advanced)m.textContent=`Advanced Ripper: ${r.status||'ожидание'} · ${r.text||'Нажми «Отправить» или «Предпросмотр GLB». Для статичной сцены подвигай камеру.'}${r.meshes?' · мешей: '+r.meshes:''}${r.textures?' · текстур: '+r.textures:''}${r.failedTextures?' · потеряно: '+r.failedTextures:''}`;
  else if(g.status==='saved')m.textContent=`🟢 ${g.filename} · ${g.meshes||0} мешей · ${g.triangles||0} треугольников · ${formatSize(g.bytes)}`;
  else if(g.status==='armed')m.textContent='🟡 Жду WebGL-отрисовку... подвигай модель или камеру.';
  else if(g.status==='empty')m.textContent='🟠 Геометрия не найдена. Двигай сцену, либо используй WebGL Ripper.';
  else if(g.status==='error')m.textContent=`🔴 ${g.message||'Ошибка WebGL-захвата'}`;
  else m.textContent=state.enabled?'🔵 Готов: нажми «Сохранить текущий WebGL-кадр» при открытой 3D-сцене.':'Включи захват и дождись перезагрузки 3D-страницы.';
  el('download-all').disabled=!state.models.length;
  el('download-all').hidden=view==='requests';
  el('candidates-wrap').hidden=view!=='requests';
  setText('download-all',`⇩ Скачать все модели (${Math.min(state.models.length,30)} из ${state.models.length})`);
  showAssets();
}
async function reloadState(force=false){
  if(tabId<0)return;
  try{
    const state=await ask('GET_STATE');const serialized=JSON.stringify(state);
    if(force||serialized!==lastSerialized){lastSerialized=serialized;paint(state);}
  }catch(e){if(force)notice(e.message,true);}
}
function buildExport(){
  if(!current)return;
  const rows=[...current.models,...current.resources].map(item=>({
    filename:item.filename,format:item.format,role:item.role,bytes:item.bytes,
    source:item.source,url_without_query:MeshDetect.sourceUrlWithoutTokens(item.url),
    discovered_at:item.discoveredAt
  }));
  const report={
    generator:'Mesh Scout v0.9',generated_at:new Date().toISOString(),
    page:MeshDetect.sourceUrlWithoutTokens(current.pageUrl),
    license:'unknown — verify permissions and attribution at source',
    note:'Full URLs, query tokens and network request log intentionally excluded.',items:rows
  };
  const blob=new Blob([JSON.stringify(report,null,2)],{type:'application/json'});
  const local=URL.createObjectURL(blob);
  const a=document.createElement('a');a.href=local;
  a.download=`mesh-scout-index-${new Date().toISOString().slice(0,10)}.json`;a.click();
  setTimeout(()=>URL.revokeObjectURL(local),5000);notice('Индекс подготовлен.');
}
function attachBlenderActions(){
  el('bridge-addon').addEventListener('click',async()=>{
    try {
      await chrome.downloads.download({
        url:chrome.runtime.getURL('mesh_scout_blender_bridge_addon.zip'),
        filename:'MeshScout/MeshScout-Blender-Bridge-P09.zip',conflictAction:'uniquify',saveAs:true
      });
      notice('Аддон скачан. Установка: Blender → Preferences → Add-ons → Install from Disk.');
    } catch(error) { notice('Не удалось скачать аддон: '+String(error.message||error),true); }
  });
  el('bridge-guide').addEventListener('click',()=>{
    chrome.tabs.create({url:chrome.runtime.getURL('blender-guide.html')}).catch(e=>notice(e.message,true));
  });
}
function attachActions(){
  attachBlenderActions();
  const act=(id,type,msg)=>el(id).addEventListener('click',async()=>{
    try{await ask(type);await reloadState(true);notice(msg);}
    catch(e){notice(e.message,true);}
  });
  act('start','START_CAPTURE','Захват включён, вкладка перезагружается.');
  act('stop','STOP_CAPTURE','Захват остановлен.');
  act('clear','CLEAR','Список очищен.');
  act('scan','SCAN_DOM','HTML проверен.');
  el('gpu-engine').addEventListener('change',async()=>{
    try{
      const mode=el('gpu-engine').value;
      await ask('SET_GPU_ENGINE',{engine:mode});
      await reloadState(true);
      notice(mode==='ripper'?'Advanced Ripper включён. Вкладка перезагружается.':'Basic GPU включён. Вкладка перезагружается.');
    }catch(e){notice(e.message,true);await reloadState(true);}
  });
  // Independent viewer/download lane: no P03 Review claim and no DCC route.
  el('download-preview').addEventListener('click',async()=>{
    const output=el('download-preview-status');
    try{
      await ask('RIPPER_TRIGGER',{action:'preview'});
      output.textContent='Выбери меши в Preview и нажми Download для скачивания GLB. Отправка в Maya остаётся отдельной.';
    }catch(e){output.textContent=e.message;}
  });
  el('ripper-preview').addEventListener('click',async()=>{
    try{
      // Same trusted P03 entry as the primary button; legacy Download stays available.
      if(await globalThis.meshScoutOpenMayaPreview?.())return;
      await ask('RIPPER_TRIGGER',{action:'preview'});notice('Риппер записывает следующий кадр; выбери меши на странице.');
    }
    catch(e){notice(e.message,true);}
  });
  el('ripper-pick').addEventListener('click',async()=>{
    try{await ask('DIRECT_RIPPER_PICK',{target:el('send-target').value});notice('Кликни по нужному объекту в 3D-сцене. Он отправится в выбранную программу.');}
    catch(e){notice(e.message,true);}
  });
  el('gpu').addEventListener('click',async()=>{
    try{
      await ask('CAPTURE_GPU');
      await reloadState(true);
      notice('GPU Capture запущен. Вернись к сцене и подвигай её.');
    }catch(e){notice(e.message,true);}
  });
  el('export').addEventListener('click',buildExport);
  el('query').addEventListener('input',showAssets);
  el('candidates').addEventListener('change',showAssets);
  for(const type of ['models','resources','requests']){
    el(`tab-${type}`).addEventListener('click',()=>{
      view=type;
      for(const id of ['models','resources','requests']){
        const active=type===id;
        el(`tab-${id}`).classList.toggle('active',active);
        el(`tab-${id}`).setAttribute('aria-selected',String(active));
        el(`tab-${id}`).tabIndex=active?0:-1;
      }
      el('items').setAttribute('aria-labelledby','tab-'+type);
      if(current)paint(current);
    });
    el(`tab-${type}`).addEventListener('keydown',event=>{
      const tabs=['models','resources','requests'],index=tabs.indexOf(type);
      const next={ArrowRight:(index+1)%3,ArrowLeft:(index+2)%3,Home:0,End:2}[event.key];
      if(next===undefined)return;
      event.preventDefault();const tab=el('tab-'+tabs[next]);tab.focus();tab.click();
    });
  }
  el('download-all').addEventListener('click',async()=>{
    const count=Math.min(current?.models.length||0,30);
    if(!count)return;
    if(!confirm(`Запустить скачивание ${count} файлов? Chrome может запросить разрешение.`))return;
    try{
      const result=await ask('DOWNLOAD_ALL');
      notice(`Запущено: ${result.started}. Ошибок: ${result.failed.length}.`,!!result.failed.length);
    }catch(e){notice(e.message,true);}
  });
}
async function initialize(){
  attachActions();
  try{
    const requested=new URLSearchParams(location.search).get('tab');
    const [tab]=requested===null?await chrome.tabs.query({active:true,currentWindow:true}):[await chrome.tabs.get(Number(requested))];
    if(!tab||!Number.isInteger(tab.id)||!/^https?:\/\//.test(tab.url||'')){
      notice('Открой обычную страницу, не chrome:// или file://.',true);
      for(const id of ['start','stop','scan','clear','export','gpu','ripper-preview','download-preview','ripper-pick','gpu-engine','send-target','direct-send'])el(id).disabled=true;
      return;
    }
    tabId=tab.id;await reloadState(true);
    if(!current.pageUrl)setText('domain',hostname(tab.url));
    setInterval(()=>reloadState(),1400);
  }catch(e){notice(e.message,true);}
}
initialize();

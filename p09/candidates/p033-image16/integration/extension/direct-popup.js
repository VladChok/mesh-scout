'use strict';
function meshScoutStatusText(value){
  // Worker text includes warning counts. Asset-supplied warnings can contain
  // private URLs/paths even on successful non-Clean imports.
  return String(value?.text||'');
}
(() => {
  const $=id=>document.getElementById(id);let tabId,signature='',submitting=false,lastStatus,ignoredStatus;
  let target='maya',captureEngine='ripper';
  const labels={blender:'Blender',maya:'Maya'};
  chrome.storage.local.get('meshScoutCleanMaya').then(s=>$('clean-maya').checked=s.meshScoutCleanMaya===true);
  $('clean-maya').addEventListener('change',()=>chrome.storage.local.set({meshScoutCleanMaya:$('clean-maya').checked===true}));
  let pendingReview;
  const reviewContext=()=>target==='maya'&&captureEngine==='ripper'&&!$('direct-model').value;
  const phaseText={arming:'Подготовка Preview. Дождись открытия.',capturing:'Preview уже открыт. Выбери меши в нём.',
    transferring:'Выбор передаётся. Дождись завершения.',assembling:'Выбор проверяется. Дождись завершения.',
    staged:'Выбор уже готов. Вернись к подтверждению Clean или Raw.',held:'HOLD · Импорт не выполнен. Вернись к результату, доступному режиму или отмене.',
    importing:'HOLD · Импорт выполняется. Новая отправка заблокирована.',cancelling:'HOLD · Отмена ещё не подтверждена.',
    unconfirmed:'HOLD · Результат импорта неизвестен. Нужна сверка Receiver.',bridge_busy:'HOLD · Другая отправка выполняется.',
    unknown:'HOLD · Неизвестное задание сохранено. Нужна диагностика.',multiple:'HOLD · Несколько незавершённых заданий. Нужна диагностика.'};
  const retireLink=document.createElement('button');retireLink.textContent='Разблокировать новую отправку';retireLink.hidden=true;retireLink.addEventListener('click',()=>chrome.tabs.create({url:chrome.runtime.getURL('recovery.html')}));$('direct-status').after(retireLink);
  function showReview(info){
    retireLink.hidden=!(info?.phase==='unconfirmed'&&info?.id==='1b1555f2-95d5-4916-b56f-f2b1f83145bd');
    pendingReview=info;
    if($('review-resume'))$('review-resume').hidden=!info?.canResume;
    if(!info||info.phase==='idle')return;
    ignoredStatus=JSON.stringify(lastStatus);
    const historical=info.phase==='unconfirmed'&&info.id==='fc90f416-1e6f-4eb9-a528-48b7774ccc6f';
    const text=historical?'HOLD · Старая отправка не подтверждена. Для Maya нужна согласованная архивация; просмотр и скачивание — отдельно.':phaseText[info.phase];
    $('direct-status').textContent=(text||'HOLD · Состояние Preview не подтверждено.')+
      (info.id?' Сессия: '+info.id:'')+(info.receiverJobId?' Job: '+info.receiverJobId:'');
  }
  if($('review-resume'))$('review-resume').onclick=async()=>{
    const r=await chrome.runtime.sendMessage({type:'P03_REVIEW_RESUME',sessionId:pendingReview?.id});
    if(r?.ok)showReview(r.result);
    else{ $('review-resume').hidden=true;$('direct-status').textContent='HOLD · Preview недоступен. Ничего не отправлено. Отмена — в окне подтверждения.'; }
  };
  // Both popup entry points use this exact operation, never a second capture/fallback.
  globalThis.meshScoutOpenMayaPreview=async()=>{
    if(!reviewContext())return false;
    await submit(false);return true;
  };
  function updateTarget(){
    const review=target==='maya'&&captureEngine==='ripper'&&!$('direct-model').value;
    $('direct-send').textContent=review?'3D Preview → Maya':'⬢ Отправить в '+labels[target];
    $('ripper-preview').textContent=review?'3D Preview → Maya':'Смотреть / Скачать GLB';
    $('direct-status').textContent='Получатель: '+labels[target];
    $('clean-options').hidden=target!=='maya'||review;
    if($('review-hint'))$('review-hint').hidden=!review;
  }
  $('send-target').addEventListener('change',async()=>{
    target=$('send-target').value;
    if(!labels[target])target='blender';
    ignoredStatus=undefined;
    updateTarget();await chrome.storage.local.set({meshScoutDccTarget:target});await refresh();
  });

  $('extension-id').textContent=chrome.runtime.id;
  chrome.storage.local.get('bridgeAllowedOrigins').then(s=>$('allowed-origins').value=(s.bridgeAllowedOrigins||[]).join(', '));
  $('pair-save').onclick=async()=>{
    const token=$('pair-token').value.trim();
    if(token.length<32){$('direct-status').textContent='Неверный код';return;}
    const bridgeAllowedOrigins=$('allowed-origins').value.split(',').map(x=>x.trim()).filter(Boolean);
    if(bridgeAllowedOrigins.length>8||bridgeAllowedOrigins.some(x=>{try{return new URL(x).origin!==x||!x.startsWith('https://');}catch{return true;}})){$('direct-status').textContent='Нужны точные HTTPS origins, максимум 8';return;}
    await chrome.storage.local.set({bridgeToken:token,bridgeAllowedOrigins});$('pair-token').value='';
    $('direct-status').textContent='Код сохранён. Получатель: '+labels[target]+'.';
  };
  async function refresh(){
    if(!tabId)return;
    const res=await chrome.runtime.sendMessage({type:'GET_STATE',tabId});
    const items=[...(res.result?.models||[]),...(res.result?.resources||[])].filter(x=>['GLB','GLTF','OBJ','BIN','FBX'].includes(x.format));
    const engine=res.result?.engine==='basic'?'Basic GPU':'WebGL Ripper';
    captureEngine=res.result?.engine==='basic'?'basic':'ripper';
    const sig=JSON.stringify([engine,items.map(x=>[x.url,x.filename,x.format])]);
    if(sig!==signature){signature=sig;const sel=$('direct-model'),previous=sel.value;
      // A discovered GLB is NOT necessarily the WebGL scene: it may be stale or lack UV/PNG.
      // Prioritize actual GPU capture unless the owner explicitly selects a downloadable file.
      sel.replaceChildren(new Option('Текущая WebGL-сцена · '+engine,''));
      for(const item of items)sel.add(new Option(`${item.filename} · ${item.format}`,item.url));
      sel.value=items.some(x=>x.url===previous)?previous:'';
    }
    const previousText=$('direct-status').textContent;updateTarget();$('direct-status').textContent=previousText;
    const {directStatus}=await chrome.storage.session.get('directStatus');
    lastStatus=directStatus;
    const active=Boolean(directStatus?.text&&!directStatus.receipt&&!directStatus.error&&directStatus.text!=='Отменено');
    setBusy(submitting||active);
    const reviewState=await chrome.runtime.sendMessage({type:'P03_REVIEW_STATUS'});
    if(reviewState?.ok){
      const info=reviewState.result;
      showReview(info.phase==='bridge_busy'&&!reviewContext()?{phase:'idle'}:info);
      // Only authenticated worker policy can classify this exact historical status.
      // A different/new status is never hidden and storage.session is never cleared.
      if(info.phase==='idle'&&info.retirementNoticeAllowed===true&&!active&&!submitting){$('direct-status').textContent='Неизвестная попытка сохранена без повтора. Можно открыть новый Preview.';return;}
      if(info.phase==='idle'&&info.historicalArchived===true&&info.historicalNoticeAllowed===true&&!active&&!submitting){
        $('direct-status').textContent='Старая отправка заархивирована; результат остаётся неизвестным. Можно открыть новый Preview.';
        return;
      }
      if(info.phase!=='idle'&&(info.id||reviewContext()))return;
    }
    if(JSON.stringify(directStatus)===ignoredStatus)return;
    if(directStatus&&directStatus.target===target)$('direct-status').textContent=meshScoutStatusText(directStatus);
    else if(active)$('direct-status').textContent='Отправка в '+(labels[directStatus.target]||'DCC')+' · '+meshScoutStatusText(directStatus);
  }
  function setBusy(busy){
    for(const id of ['direct-send','send-target','direct-model','clean-maya','clean-asset-name','direct-quick-send'])if($(id))$(id).disabled=busy;
    $('direct-status').setAttribute('aria-busy',String(busy));
  }
  $('direct-model').addEventListener('change',updateTarget);
  async function submit(quick=false){
    if(!tabId||submitting||$('direct-send').disabled)return;
    if($('direct-model').value==='choose'){$('direct-status').textContent='Выбери модель из списка';return;}
    ignoredStatus=undefined;submitting=true;setBusy(true);
    try{
      const review=!quick&&target==='maya'&&captureEngine==='ripper'&&!$('direct-model').value;
      const r=await chrome.runtime.sendMessage({type:review?'P03_REVIEW_START':'DIRECT_SEND',tabId,url:$('direct-model').value,target,
        cleanMaya:$('clean-maya').checked===true,assetName:$('clean-asset-name').value.trim()});
      submitting=false;
      if(!r.ok){ignoredStatus=JSON.stringify(lastStatus);setBusy(false);if(r.error==='REVIEW_BUSY'){showReview(r.review||{phase:'bridge_busy'});}else $('direct-status').textContent=r.error;return;}
      if(review){setBusy(false);$('direct-status').textContent='Выбери меши в Preview. Затем подтверди Clean или Raw в окне расширения.';return;}
      await refresh();
    }catch(_){ignoredStatus=JSON.stringify(lastStatus);submitting=false;setBusy(false);$('direct-status').textContent='Нет ответа расширения. Проверь диагностику.';}
  }
  $('direct-send').onclick=()=>submit(false);
  if($('direct-quick-send'))$('direct-quick-send').onclick=()=>submit(true);
  $('direct-cancel').onclick=()=>chrome.runtime.sendMessage({type:'DIRECT_CANCEL',tabId});
  const requested=new URLSearchParams(location.search).get('tab');
  (requested ? chrome.tabs.get(Number(requested)).then(t=>[t]) : chrome.tabs.query({active:true,currentWindow:true})).then(async([tab])=>{
    if(!tab||!/^https?:/.test(tab.url||''))return;
    tabId=tab.id;
    const stored=await chrome.storage.local.get('meshScoutDccTarget');
    target=labels[stored.meshScoutDccTarget]?stored.meshScoutDccTarget:'maya';
    $('send-target').value=target;updateTarget();
    try{
      const r=await chrome.runtime.sendMessage({type:'BRIDGE_AUTO_SETUP',tabId});
      if(r?.ok && r.result?.paired){
        $('direct-status').textContent='🟢 Автосопряжение готово. Запусти '+labels[target]+'.';
        const help=$('pair-token').closest('details');if(help)help.open=false;
      }
    }catch(_){/* Old/manual pairing continues working. */}
    await chrome.runtime.sendMessage({type:'SCAN_DOM',tabId});await refresh();setInterval(refresh,700);
  });
})();

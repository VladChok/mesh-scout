'use strict';
function meshScoutStatusText(value){
  const receipt=value?.receipt;
  const clean=value?.cleanRequested===true||receipt?.clean_maya===true||Boolean(receipt?.clean_status);
  const warnings=Array.isArray(receipt?.warnings)?receipt.warnings:[];
  // Clean status is already localized and reason-allowlisted by the worker.
  // Raw warnings can contain source names/paths; keep them out of clean UI.
  return String(value?.text||'')+(!clean&&warnings.length?'\n'+warnings.join('\n'):'');
}
(() => {
  const $=id=>document.getElementById(id);let tabId,signature='';
  let target='maya';
  const labels={blender:'Blender',maya:'Maya'};
  chrome.storage.local.get('meshScoutCleanMaya').then(s=>$('clean-maya').checked=s.meshScoutCleanMaya===true);
  $('clean-maya').addEventListener('change',()=>chrome.storage.local.set({meshScoutCleanMaya:$('clean-maya').checked===true}));
  function updateTarget(){
    $('direct-send').textContent='⬢ Отправить в '+labels[target];
    $('direct-status').textContent='Получатель: '+labels[target]+' · порт '+(target==='maya'?'17556':'17553');
    $('clean-options').hidden=target!=='maya';
  }
  $('send-target').addEventListener('change',async()=>{
    target=$('send-target').value;
    if(!labels[target])target='blender';
    await chrome.storage.local.set({meshScoutDccTarget:target});updateTarget();
  });

  $('extension-id').textContent=chrome.runtime.id;
  chrome.storage.local.get('bridgeAllowedOrigins').then(s=>$('allowed-origins').value=(s.bridgeAllowedOrigins||[]).join(', '));
  $('pair-save').onclick=async()=>{
    const token=$('pair-token').value.trim();
    if(token.length<32){$('direct-status').textContent='Неверный код';return;}
    const bridgeAllowedOrigins=$('allowed-origins').value.split(',').map(x=>x.trim()).filter(Boolean);
    if(bridgeAllowedOrigins.length>8||bridgeAllowedOrigins.some(x=>{try{return new URL(x).origin!==x||!x.startsWith('https://');}catch{return true;}})){$('direct-status').textContent='Нужны точные HTTPS origins, максимум 8';return;}
    await chrome.storage.local.set({bridgeToken:token,bridgeAllowedOrigins});$('pair-token').value='';
    $('direct-status').textContent='Код сохранён. Нажми Start Bridge в Blender.';
  };
  async function refresh(){
    if(!tabId)return;
    const res=await chrome.runtime.sendMessage({type:'GET_STATE',tabId});
    const items=[...(res.result?.models||[]),...(res.result?.resources||[])].filter(x=>['GLB','GLTF','OBJ','BIN','FBX'].includes(x.format));
    const sig=items.map(x=>x.url).join('|');
    if(sig!==signature){signature=sig;const sel=$('direct-model'),previous=sel.value;
      sel.replaceChildren(new Option('Текущая WebGL-сцена (весь кадр)',''));
      for(const item of items)sel.add(new Option(`${item.filename} · ${item.format}`,item.url));
      if(items.length===1)sel.value=items[0].url;
      else if(items.some(x=>x.url===previous))sel.value=previous;
      else if(items.length>1){const o=new Option('Выбери одну модель или текущий кадр','choose');sel.add(o,0);sel.value='choose';}
    }
    const {directStatus}=await chrome.storage.session.get('directStatus');
    if(directStatus&&directStatus.target===target)$('direct-status').textContent=meshScoutStatusText(directStatus);
  }
  $('direct-send').onclick=async()=>{
    if(!tabId)return;
    if($('direct-model').value==='choose'){$('direct-status').textContent='Выбери модель из списка';return;}
    const r=await chrome.runtime.sendMessage({type:'DIRECT_SEND',tabId,url:$('direct-model').value,target,
      cleanMaya:$('clean-maya').checked===true,assetName:$('clean-asset-name').value.trim()});
    if(!r.ok)$('direct-status').textContent=r.error;
    await refresh();
  };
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

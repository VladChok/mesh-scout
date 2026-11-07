'use strict';
(()=>{
  const $=id=>document.getElementById(id),sessionId=new URLSearchParams(location.search).get('session');let row,busy=false;
  const cancelLabel=$('review-cancel').textContent;
  const phases={arming:'Подготовка Preview',capturing:'Выбери меши в WebGL Ripper Preview',transferring:'Подготовка выбранного GLB',assembling:'Проверка GLB и SHA-256',staged:'Выбор готов. Подтверди Clean или Raw',importing:'Отправка в Maya. Не повторяй отправку',held:'HOLD · Импорт не выполнен; очистка подтверждена',unconfirmed:'HOLD · Результат не подтверждён. Повторная отправка заблокирована',done:'Получен результат Maya',cancelled:'Отменено',expired:'Сессия истекла. Нужен новый Preview'};
  const codes={REVIEW_BUSY:'Другая операция ещё выполняется',REVIEW_DOCUMENT_HOLD:'Исходная страница закрыта или перезагружена',REVIEW_EXPIRED:'Сессия истекла',REVIEW_REPLAY_HOLD:'Повторная отправка заблокирована',REVIEW_MODE_HOLD:'Подтверди ограничения Raw'};
  async function message(type,extra={}){return chrome.runtime.sendMessage({type,sessionId,...extra});}
  function render(){
    $('review-status').textContent=phases[row?.phase]||'HOLD · Нет подтверждённой сессии';
    const s=row?.selection;$('review-counts').textContent=s?`${s.selected_count} / ${s.triangles} / ${s.texture_count}`:'—';
    $('review-names').textContent=s?s.selected_names.join(', '):'—';$('review-sha').textContent=row?.sha256||'—';
    const rejected=row?.phase==='held'&&row?.result?.rejected_before_queue===true;
    if(rejected)$('review-status').textContent='Импорт не запускался. Закрой отклонённую попытку перед новым Preview.';
    $('review-cancel').textContent=rejected?'Закрыть отклонённую попытку':cancelLabel;
    const ready=!busy&&!rejected&&['staged','held'].includes(row?.phase),attempts=row?.attempts||[];
    $('review-clean').disabled=!ready||attempts.includes('clean');
    $('review-raw').disabled=!ready||attempts.includes('raw_preserve')||!$('review-raw-ack').checked;
    $('review-raw-ack').disabled=!ready;$('review-name').disabled=!ready;
    if(row?.result)$('review-result').textContent=row.result.text;
    else if(row?.code)$('review-result').textContent=codes[row.code]||'HOLD · Проверь результат перед новым захватом';
  }
  async function refresh(){try{const r=await message('P03_REVIEW_GET');if(r?.ok){row=r.result;render();}else $('review-result').textContent=codes[r?.error]||'HOLD · Нет подтверждённой сессии';}catch(_){$('review-result').textContent='Расширение недоступно. Ничего повторно не отправляй.';}}
  async function send(mode){if(busy)return;busy=true;render();try{const r=await message('P03_REVIEW_CONFIRM',{mode,sha256:row?.sha256,assetName:$('review-name').value,rawAcknowledged:$('review-raw-ack').checked});if(!r?.ok)$('review-result').textContent=codes[r?.error]||'HOLD · Отправка не подтверждена';}catch(_){$('review-result').textContent='HOLD · Отправка не подтверждена';}finally{busy=false;await refresh();}}
  $('review-clean').onclick=()=>send('clean');$('review-raw').onclick=()=>send('raw_preserve');$('review-raw-ack').onchange=render;
  $('review-cancel').onclick=async()=>{await message('P03_REVIEW_CANCEL');await refresh();};
  void refresh();setInterval(refresh,700);
})();

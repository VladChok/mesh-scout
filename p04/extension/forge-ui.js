'use strict';
(()=>{
  const sessionId=new URLSearchParams(location.search).get('session'),$=id=>document.getElementById(id);
  let busy=false,last=null;
  function render(result){
    last=result;
    $('forge-inspect').disabled=busy||result?.status!=='READY';
    $('forge-cancel').disabled=busy||result?.status!=='RUNNING';
    const state=result?.status||'HOLD';
    $('forge-inspect').textContent=state==='PASS'?'Проверка завершена':state==='RUNNING'?'Выполняется проверка…':'Проверить в FORGE';
    const label={READY:'Готов к отдельной проверке',RUNNING:'FORGE проверяет копию в изолированном QA',PASS:'PASS · Проверен диагностический пакет',HOLD:'HOLD · Проверка не подтверждена'}[state]||'HOLD';
    $('forge-status').textContent=label+(result?.reason?' · '+result.reason:'');
    $('forge-binding').textContent=result?`${result.import_status} · Исходный GLB: ${result.source_glb_sha256}\nReceipt: ${result.receipt_sha256}\nJob: ${result.job_uuid}`:'';
    const summary=result?.summary,lines=[];
    if(state==='PASS'&&summary){
      const source=summary.source||{},comparison=summary.comparison||{};
      for(const [key,label] of [['vertices','Вершины'],['triangles','Треугольники'],['texture_count','Текстуры']])if(Object.hasOwn(source,key))lines.push(`${label}: ${source[key]}`);
      for(const [key,label] of [['uv','UV'],['world_corner_error_cm','Ошибка world corners, см'],['max_uv_error','Максимальная ошибка UV'],['min_normal_dot','Минимальный dot нормалей']])if(Object.hasOwn(comparison,key))lines.push(`${label}: ${comparison[key]}`);
      if(summary.issues){lines.push(`Замечания сканирования: ${summary.issues.count}`);if(summary.issues.codes.length)lines.push(`Коды: ${summary.issues.codes.join(', ')}`);if(!summary.issues.codes_complete)lines.push('Показаны только доступные безопасные коды; список ограничен.');}
      else lines.push('Замечания сканирования: NOT_VERIFIED');
    }
    $('forge-report').textContent=lines.join('\n');
    $('forge-proof').textContent=state==='PASS'?[`SHA отчёта: ${result.inspection_sha256}`,`SHA диагностики: ${result.diagnostic_sha256}`,`SHA манифеста: ${result.manifest_sha256}`].join('\n'):'';
    $('forge-scope').textContent=state==='PASS'?`${result.images} кадров · Приёмка ассета и топологии: NOT_VERIFIED · ${result.import_status==='RAW_IMPORTED_WITH_WARNINGS'?'Raw / editable PARTIAL сохраняет ограничения':'Clean import не доказывает manifold topology'}`:'Только диагностика исходного GLB. Приёмка топологии и художественного результата не подтверждена.';
  }
  async function action(type){
    if(busy)return;busy=true;render(last);
    try{const reply=await chrome.runtime.sendMessage({type,sessionId});if(reply?.ok)render(reply.result);else render({status:'HOLD',reason:reply?.error||'HOLD_FORGE_UNCONFIRMED'});}catch{render({status:'HOLD',reason:'HOLD_LOCAL_HOST_UNAVAILABLE'});}finally{busy=false;$('forge-inspect').disabled=last?.status!=='READY';$('forge-cancel').disabled=last?.status!=='RUNNING';}
  }
  $('forge-inspect').onclick=()=>action('P04_FORGE_INSPECT');
  $('forge-cancel').onclick=()=>action('P04_FORGE_CANCEL');
  void action('P04_FORGE_STATUS');setInterval(()=>action('P04_FORGE_STATUS'),2000);
})();

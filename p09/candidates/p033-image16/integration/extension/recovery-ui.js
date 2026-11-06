'use strict';
(()=>{
 const target='fc90f416-1e6f-4eb9-a528-48b7774ccc6f',sha='c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911';
 const $=id=>document.getElementById(id);let challenge,tabId,busy=false,retirementReady=false,retirementPayloadRepresentation;
 $('retire-review').disabled=true;
 $('target').textContent=target+' · '+sha;
 for(const id of ['prepare','prepare-restore','abort','challenge','apply','backup','attestation','phrase','quiescence'])$(id).disabled=true;
 const send=async(type,extra={})=>chrome.runtime.sendMessage({type,ownerTabId:tabId,...extra});
 const safeResult=r=>{$('result').textContent=r?.ok?JSON.stringify(r.result?.summary||r.result,null,2):'HOLD · '+String(r?.error||'RECOVERY_RESULT_UNCONFIRMED');};
 async function prepare(event,mode){if(!event.isTrusted||!navigator.userActivation.isActive||busy)return;busy=true;challenge=undefined;$('challenge').disabled=true;$('apply').disabled=true;$('quiescence').checked=false;$('phrase').value='';try{const file=$('backup').files[0];if(!file||file.size!==3339)throw Error('Выберите точный исходный backup');const raw=await file.text();const answer=await send('P031_RECOVERY_PREPARE',{gesture:true,mode,backupRaw:raw});safeResult(answer);if(answer.ok){challenge=answer.result.challenge;$('expected').textContent=(mode==='archive'?'ARCHIVE ':'RESTORE ')+target+' '+sha;$('challenge').disabled=false;$('apply').disabled=false;}}catch(_){$('result').textContent='HOLD · Подготовка не подтверждена. Ничего не повторяйте.';}finally{busy=false;}}
 $('prepare').onclick=e=>prepare(e,'archive');$('prepare-restore').onclick=e=>prepare(e,'restore');
 $('abort').onclick=async e=>{if(!e.isTrusted||!navigator.userActivation.isActive||busy)return;busy=true;try{safeResult(await send('P031_RECOVERY_ABORT',{gesture:true,confirmation:$('phrase').value}));}finally{busy=false;challenge=undefined;$('apply').disabled=true;}};
 $('challenge').onclick=e=>{if(!e.isTrusted||!challenge)return;const url=URL.createObjectURL(new Blob([JSON.stringify(challenge)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='mesh-scout-single-recovery-challenge.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 $('apply').onclick=async event=>{if(!event.isTrusted||!navigator.userActivation.isActive||busy||!challenge)return;busy=true;$('apply').disabled=true;try{const file=$('attestation').files[0];if(!file||file.size>12000)throw Error('attestation');const attestation=JSON.parse(await file.text());safeResult(await send('P031_RECOVERY_APPLY',{gesture:true,nonce:challenge.nonce,confirmation:$('phrase').value,quiescenceAcknowledged:$('quiescence').checked,attestation}));}catch(_){$('result').textContent='HOLD · Результат неизвестен. Повтор заблокирован.';}finally{busy=false;challenge=undefined;}};
 // STATUS is observation only. Never infer a previous operation from a failed read.
 const statusReasons={
  READY_LEGACY_UNDEFINED:['ready','READY','Данные старой модели отсутствуют. Можно сохранить только оставшуюся запись без повторной отправки; её SHA не перепроверен.'],COMPLETED_LEGACY_UNDEFINED:['active','COMPLETE','Готово. Оставшаяся запись сохранена без повтора; отсутствующие данные модели не восстанавливались.'],
  TARGET_LEGACY_METADATA_UNCONFIRMED:['hold','TARGET','Запись без данных модели не совпала с согласованным старым форматом.'],
  READY:['ready','READY',''],COMPLETED:['active','COMPLETE','Готово. Исходная попытка сохранена без повтора.'],
  OWNER_CONTEXT_UNCONFIRMED:['hold','OWNER','Не подтверждён контекст этой страницы.'],REQUEST_UNSUPPORTED:['hold','REQUEST','Команда диагностики не поддерживается.'],
  STORAGE_UNCONFIRMED:['hold','STORAGE','Не удалось прочитать сохранённое состояние.'],COHORT_UNCONFIRMED:['hold','COHORT','Не подтверждён комплект файлов расширения.'],
  POLICY_UNCONFIRMED:['hold','POLICY','Не удалось проверить историю восстановления.'],SIGNED_HISTORY_UNCONFIRMED:['not_applicable','POLICY','Подписи или связи сохранённой истории требуют проверки.'],
  HISTORY_NOT_ACTIVE:['not_applicable','POLICY','Предыдущее восстановление не подтверждено как завершённое.'],TARGET_MISSING:['not_applicable','POLICY','Согласованная зависшая попытка не найдена.'],
  FOREIGN_ROWS:['not_applicable','POLICY','Есть другие сохранённые операции.'],CHUNKS_PRESENT:['not_applicable','POLICY','Есть сохранённые части передачи.'],
  EXISTING_GRANT_HELD:['hold','GRANT','Сохранённая запись завершения требует проверки. Повтор заблокирован.'],
  TARGET_METADATA_UNCONFIRMED:['hold','TARGET','Данные зависшей попытки не совпали с согласованными.'],TARGET_PAYLOAD_ABSENT:['hold','TARGET','В старой попытке отсутствует поле данных модели.'],
  TARGET_PAYLOAD_UNDEFINED:['hold','TARGET','В поле данных старой модели нет значения.'],TARGET_PAYLOAD_TYPE:['hold','TARGET','Формат сохранённых данных модели не поддерживается.'],
  TARGET_PAYLOAD_EMPTY:['hold','TARGET','Сохранённые данные модели пусты.'],TARGET_PAYLOAD_LIMIT:['hold','TARGET','Размер сохранённых данных превышает допустимый.'],
  TARGET_PAYLOAD_SHA:['hold','TARGET','SHA сохранённой модели не совпал.'],TARGET_VALIDATION_UNCONFIRMED:['hold','TARGET','Проверка сохранённой модели не завершена.'],
  LOCAL_BUSY:['hold','LOCAL_IDLE','В расширении есть незавершённая отправка или захват.'],LOCAL_IDLE_UNCONFIRMED:['hold','LOCAL_IDLE','Простой расширения не подтверждён.']
 };
 function renderRetirementStatus(answer){
  retirementReady=false;retirementPayloadRepresentation=undefined;$('retire-review').disabled=true;
  if(answer?.capability!=='P033_RETIRE_STATUS_READONLY'||answer.version!==1){$('retire-result').textContent='HOLD: диагностика недоступна — неподдерживаемый ответ. Код: STATUS_UNSUPPORTED_RESPONSE';return;}
  const r=answer.result,tuple=r&&Object.hasOwn(statusReasons,r.reason)?statusReasons[r.reason]:null;
  if(Object.keys(answer).sort().join(',')!=='capability,ok,result,version'||typeof answer.ok!=='boolean'||!r||Object.keys(r).sort().join(',')!=='reason,stage,state'||!tuple||tuple[0]!==r.state||tuple[1]!==r.stage||(['ready','active'].includes(r.state)&&answer.ok!==true)){$('retire-result').textContent='HOLD: некорректный ответ диагностики. Код: STATUS_MALFORMED_RESPONSE';return;}
  retirementReady=answer.ok&&r.state==='ready';retirementPayloadRepresentation=retirementReady?(r.reason==='READY_LEGACY_UNDEFINED'?'LEGACY_UNDEFINED':'VERIFIED_BYTES'):undefined;$('retire-review').disabled=!retirementReady;
  $('retire-review').textContent=retirementPayloadRepresentation==='LEGACY_UNDEFINED'?'Сохранить оставшуюся запись без повтора':'Завершить зависшую попытку';
  $('retire-result').textContent=['ready','active'].includes(r.state)?tuple[2]:'HOLD: '+tuple[2]+' Код: '+r.reason;
 }
 void chrome.tabs.getCurrent().then(async tab=>{
  tabId=tab?.id;renderRetirementStatus(await send('P033_REVIEW_RETIRE_STATUS'));
 }).catch(()=>{retirementReady=false;$('retire-review').disabled=true;$('retire-result').textContent='HOLD: ответ диагностики не получен. Код: STATUS_TRANSPORT_UNCONFIRMED';});
 async function diagnostics(event,privateExport=false){if(!event.isTrusted||!navigator.userActivation.isActive||busy||!Number.isSafeInteger(tabId))return;busy=true;try{const answer=await send('P032_READONLY_DIAGNOSTICS',{capability:'READONLY_DIAGNOSTICS',gesture:true,privateExport});$('diagnostic-result').textContent=answer.ok?JSON.stringify(answer.result,null,2):'HOLD · '+String(answer.error||'DIAGNOSTIC_INTERNAL_HOLD');if(answer.ok&&privateExport&&answer.privateExport){const value=answer.privateExport,actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value.raw))),v=>v.toString(16).padStart(2,'0')).join('');if(actual!==value.sha256)throw Error('PRIVATE_EXPORT_HASH_HOLD');const url=URL.createObjectURL(new Blob([value.raw],{type:'application/json'}));try{await chrome.downloads.download({url,filename:'mesh-scout-private-readonly-diagnostics.json',saveAs:true});}finally{setTimeout(()=>URL.revokeObjectURL(url),60000);}}}catch(_){$('diagnostic-result').textContent='HOLD · Диагностика не подтверждена.';}finally{busy=false;}}
 $('recover-machine').onclick=async event=>{if(!event.isTrusted||!navigator.userActivation.isActive||busy||!Number.isSafeInteger(tabId))return;if(!window.confirm('Архивировать только старую неизвестную попытку без новых отправок? Подтверждаю: до завершения Maya/Receiver не перезапускаются, других клиентов и отправок нет.'))return;busy=true;$('recover-machine').disabled=true;$('machine-result').textContent='Проверка Maya и архивирование…';try{const answer=await send('P032_RECOVERY_ARCHIVE_ONCE',{gesture:true,confirmed:true,quiescenceAcknowledged:true});$('machine-result').textContent=answer.ok?'Готово: старая попытка архивирована, новых отправок не было':'HOLD: '+({'MACHINE_RECEIVER_UNAVAILABLE_HOLD':'Maya не ответила вовремя.','MACHINE_RECEIVER_REJECTED_HOLD':'Maya не подтвердила безопасное состояние.','MACHINE_STATUS_DRIFT_HOLD':'Состояние Chrome изменилось.','MACHINE_SINGLE_USE_HOLD':'Ранее начатая попытка требует проверки.','MACHINE_PREPARED_RECONCILIATION_HOLD':'Сохранённое состояние не совпало с согласованным.'}[answer.error]||'Проверка не завершена ('+String(answer.error||'MACHINE_UNCONFIRMED_HOLD')+').')+' Не повторяйте; требуется проверка сохранённого состояния.';}catch(_){$('machine-result').textContent='HOLD: результат не подтверждён. Не повторяйте попытку.';}finally{busy=false;}};
 $('retire-review').onclick=async event=>{
  if(!event.isTrusted||!navigator.userActivation.isActive||busy||!retirementReady||!Number.isSafeInteger(tabId))return;
  const expectedPayloadRepresentation=retirementPayloadRepresentation,acknowledgeMissingPayload=expectedPayloadRepresentation==='LEGACY_UNDEFINED';
  const confirmation=acknowledgeMissingPayload?'Сохранить только оставшуюся запись этой попытки без повторной отправки? Данные GLB уже отсутствуют; SHA известен только из старой записи и не перепроверен. Результат импорта останется неизвестным. Подтверждаю: до завершения других отправок нет, Maya не перезапускаю.':'Сохранить зависшую попытку без повтора и открыть путь новым отправкам? Её результат останется неизвестным. Подтверждаю: до завершения других отправок нет, Maya не перезапускаю.';
  if(!window.confirm(confirmation))return;
  busy=true;retirementReady=false;$('retire-review').disabled=true;$('retire-result').textContent='Проверка Maya и сохранение результата…';
  try{const answer=await send('P033_REVIEW_RETIRE_ONCE',{gesture:true,confirmed:true,quiescenceAcknowledged:true,expectedPayloadRepresentation,acknowledgeMissingPayload});$('retire-result').textContent=answer?.ok?(acknowledgeMissingPayload?'Готово. Оставшаяся запись сохранена без повтора; данные модели не восстанавливались. Можно открыть новый Preview.':'Готово. Исходная попытка сохранена без повтора. Можно открыть новый Preview.'):'HOLD: проверка не завершена. Ничего не повторяйте. Код: '+String(answer?.error||'RETIREMENT_UNCONFIRMED_HOLD');}
  catch{$('retire-result').textContent='HOLD: ответ не получен. Попытка сохранена; не повторяйте действие.';}finally{busy=false;}
 };
 $('diagnose').onclick=e=>diagnostics(e,false);$('diagnostic-export').onclick=e=>diagnostics(e,true);
})();

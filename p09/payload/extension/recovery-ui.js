'use strict';
(()=>{
 const target='fc90f416-1e6f-4eb9-a528-48b7774ccc6f',sha='c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911';
 const $=id=>document.getElementById(id);let challenge,tabId,busy=false;
 $('target').textContent=target+' · '+sha;
 const send=async(type,extra={})=>chrome.runtime.sendMessage({type,ownerTabId:tabId,...extra});
 const safeResult=r=>{$('result').textContent=r?.ok?JSON.stringify(r.result?.summary||r.result,null,2):'HOLD · '+String(r?.error||'RECOVERY_RESULT_UNCONFIRMED');};
 async function prepare(event,mode){if(!event.isTrusted||!navigator.userActivation.isActive||busy)return;busy=true;challenge=undefined;$('challenge').disabled=true;$('apply').disabled=true;$('quiescence').checked=false;$('phrase').value='';try{const file=$('backup').files[0];if(!file||file.size!==3339)throw Error('Выберите точный исходный backup');const raw=await file.text();const answer=await send('P031_RECOVERY_PREPARE',{gesture:true,mode,backupRaw:raw});safeResult(answer);if(answer.ok){challenge=answer.result.challenge;$('expected').textContent=(mode==='archive'?'ARCHIVE ':'RESTORE ')+target+' '+sha;$('challenge').disabled=false;$('apply').disabled=false;}}catch(_){$('result').textContent='HOLD · Подготовка не подтверждена. Ничего не повторяйте.';}finally{busy=false;}}
 $('prepare').onclick=e=>prepare(e,'archive');$('prepare-restore').onclick=e=>prepare(e,'restore');
 $('abort').onclick=async e=>{if(!e.isTrusted||!navigator.userActivation.isActive||busy)return;busy=true;try{safeResult(await send('P031_RECOVERY_ABORT',{gesture:true,confirmation:$('phrase').value}));}finally{busy=false;challenge=undefined;$('apply').disabled=true;}};
 $('challenge').onclick=e=>{if(!e.isTrusted||!challenge)return;const url=URL.createObjectURL(new Blob([JSON.stringify(challenge)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='mesh-scout-single-recovery-challenge.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 $('apply').onclick=async event=>{if(!event.isTrusted||!navigator.userActivation.isActive||busy||!challenge)return;busy=true;$('apply').disabled=true;try{const file=$('attestation').files[0];if(!file||file.size>12000)throw Error('attestation');const attestation=JSON.parse(await file.text());safeResult(await send('P031_RECOVERY_APPLY',{gesture:true,nonce:challenge.nonce,confirmation:$('phrase').value,quiescenceAcknowledged:$('quiescence').checked,attestation}));}catch(_){$('result').textContent='HOLD · Результат неизвестен. Повтор заблокирован.';}finally{busy=false;challenge=undefined;}};
 void chrome.tabs.getCurrent().then(async tab=>{tabId=tab?.id;safeResult(await send('P031_RECOVERY_STATUS'));});
})();

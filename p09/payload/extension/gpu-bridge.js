/* ISOLATED content script. Commands are accepted only from our extension UI. */
(() => {
  'use strict';
  chrome.runtime.onMessage.addListener((message,_sender,sendResponse) => {
    if(message?.type!=='MESH_GPU_CAPTURE')return false;
    window.dispatchEvent(new Event('meshscout:gpu-request'));
    sendResponse({ok:true});
    return false;
  });
  window.addEventListener('meshscout:gpu-result',event=>{
    const d=event.detail;if(!d||typeof d.status!=='string')return;
    chrome.runtime.sendMessage({type:'GPU_RESULT',gpu:d}).catch(()=>{});
  });
})();

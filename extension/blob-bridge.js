/* ISOLATED world. Only metadata, not blob payload, is passed to the extension. */
(() => {
  'use strict';
  window.addEventListener('meshscout:blob-found', ev => {
    const b=ev.detail;
    if (!b || typeof b.url!=='string') return;
    chrome.runtime.sendMessage({type:'FOUND_BLOB',blob:b}).catch(()=>{});
  });
})();

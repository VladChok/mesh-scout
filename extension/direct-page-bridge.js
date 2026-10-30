/* Isolated world: data only in response to a pending extension command. */
(() => {
  let busy=false;
  chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
    if(msg?.type!=='MESH_DIRECT_CAPTURE'||sender.id!==chrome.runtime.id)return false;
    if(busy){reply({ok:false});return false;}busy=true;reply({ok:true});
    const rid=msg.rid;let index=0,timer;
    function cleanup(){clearTimeout(timer);busy=false;window.removeEventListener('meshscout:direct-data',onData);}
    async function onData(ev){
      const d=ev.detail;if(d?.rid!==rid)return;
      if(typeof d.data==='string'&&d.data.length>350000){cleanup();return;}
      await chrome.runtime.sendMessage({type:'DIRECT_CHUNK',rid,index:index++,data:d.data||'',last:!!d.last,error:d.error});
      if(d.last||d.error){cleanup();return;}
      window.dispatchEvent(new CustomEvent('meshscout:direct-read',{detail:{rid}}));
    }
    window.addEventListener('meshscout:direct-data',onData);
    timer=setTimeout(()=>{
      window.removeEventListener('meshscout:direct-data',onData);
      busy=false;
      chrome.runtime.sendMessage({type:'DIRECT_CHUNK',rid,error:'Transfer timeout'}).catch(()=>{});
    },String(msg.engine||'').startsWith('ripper')?120000:11000);
    const advanced=!msg.blobUrl&&String(msg.engine||'').startsWith('ripper');
    window.dispatchEvent(new CustomEvent(msg.blobUrl?'meshscout:direct-blob':advanced?'meshscout:ripper-direct':'meshscout:gpu-request',
      {detail:{rid,url:msg.blobUrl,pick:msg.engine==='ripper-pick'}}));
    return false;
  });
})();

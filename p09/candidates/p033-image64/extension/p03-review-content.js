/* Mesh Scout P03: private ISOLATED review adapter. Page events carry untrusted bytes only.
 * sessionId never enters MAIN; no page event can initiate a review or authorize a DCC send. */
(() => {
  'use strict';
  if (globalThis.__meshScoutP03ReviewAdapter) return;
  globalThis.__meshScoutP03ReviewAdapter = true;
  const MAX_BYTES = 128 * 1024 * 1024, CHUNK_BYTES = 256 * 1024;
  const MAX_CHUNKS = Math.ceil(MAX_BYTES / CHUNK_BYTES);
  const REVIEW_MS = 20 * 60 * 1000, STREAM_MS = 2 * 60 * 1000, STAGED_MS = 10 * 60 * 1000;
  const uuid = value => typeof value === 'string' && /^[a-f\d]{8}-[a-f\d]{4}-[a-f\d]{4}-[a-f\d]{4}-[a-f\d]{12}$/i.test(value);
  const codes = new Set(['REVIEW_CANCELLED','REVIEW_DOWNLOAD_ONLY','REVIEW_BUSY','REVIEW_NO_CONTEXT',
    'REVIEW_CAPTURE_FAILED','REVIEW_CAPTURE_TIMEOUT','REVIEW_SIZE_LIMIT','REVIEW_TRANSFER_FAILED',
    'REVIEW_TRANSFER_TIMEOUT','REVIEW_EXPIRED','REVIEW_INVALID_CHUNK','REVIEW_STAGE_REJECTED','REVIEW_DOCUMENT_LEFT']);
  // Metadata is a bounded hint, never an authority or an import instruction.
  function selectionHint(value) {
    try {
      if (!value || !Array.isArray(value.selected_indices) || !Array.isArray(value.selected_names) ||
          value.selected_indices.length !== value.selected_names.length || !value.selected_indices.length ||
          value.selected_indices.length > 10000 || value.selected_count !== value.selected_indices.length ||
          value.selected_indices.some(i=>!Number.isSafeInteger(i)||i<0) ||
          new Set(value.selected_indices).size !== value.selected_count ||
          value.selected_names.some(n=>typeof n!=='string'||n.length>160) ||
          !Number.isSafeInteger(value.triangles) || value.triangles<0 ||
          !Number.isSafeInteger(value.texture_count) || value.texture_count<0) return null;
      const clean = {selected_indices:[...value.selected_indices],selected_names:value.selected_names.map(n=>n.slice(0,80)),
        selected_count:value.selected_count,triangles:value.triangles,texture_count:value.texture_count};
      return JSON.stringify(clean).length <= 7000 ? clean : null;
    } catch {return null;}
  }
  let active = null;
  const wire = (name, rid) => window.dispatchEvent(new CustomEvent(name, {detail:{rid}}));
  const send = message => chrome.runtime.sendMessage(message);
  function cleanup(record, staged = false) {
    if (active !== record) return;
    if (!staged) active = null;
    record.staged = staged;
    clearTimeout(record.expiry);
    if (staged) record.expiry = setTimeout(()=>terminal(record,'REVIEW_EXPIRED'),STAGED_MS);
    clearTimeout(record.streamExpiry);
    window.removeEventListener('meshscout:review-data', record.onData);
    window.removeEventListener('meshscout:review-error', record.onError);
    if (!staged) window.removeEventListener('pagehide', record.onLeave);
    if (record.bound) wire('meshscout:ripper-review-cancel', record.rid);
  }
  function terminal(record, code) {
    if (active !== record) return;
    cleanup(record);
    code = codes.has(code) ? code : 'REVIEW_CAPTURE_FAILED';
    void send({type:'P03_REVIEW_EVENT',sessionId:record.sessionId,
      event:['REVIEW_CANCELLED','REVIEW_DOWNLOAD_ONLY','REVIEW_DOCUMENT_LEFT'].includes(code)?'cancel':'error',code}).catch(()=>{});
  }
  async function begin(message, respond) {
    if (active || !uuid(message.sessionId) || !uuid(message.wireRid)) {respond({ok:false,code:'REVIEW_BUSY'});return;}
    const record = {sessionId:message.sessionId,rid:message.wireRid,index:0,bytes:0,busy:false};
    active = record;
    record.expiry = setTimeout(()=>terminal(record,'REVIEW_EXPIRED'), REVIEW_MS);
    // The service worker binds the actual Chrome sender.documentId here, before exposing a wire ID.
    let bound;
    try {bound = await send({type:'P03_REVIEW_BIND',sessionId:record.sessionId});} catch {}
    if (active !== record) {respond({ok:false,code:'REVIEW_EXPIRED'});return;}
    if (!bound?.ok) {cleanup(record);respond({ok:false,code:'REVIEW_STAGE_REJECTED'});return;}
    record.bound = true;
    record.onData = async event => {
      if (active !== record || record.staged || event.detail?.rid !== record.rid) return;
      let data;
      try {const d=event.detail;data={index:d.index,data:d.data,last:d.last,selection:d.selection};}
      catch {terminal(record,'REVIEW_INVALID_CHUNK');return;}
      if (record.busy || data.index !== record.index || data.index >= MAX_CHUNKS ||
          (data.index === MAX_CHUNKS - 1 && !data.last) || typeof data.data !== 'string' || typeof data.last !== 'boolean' ||
          data.data.length > 4 * Math.ceil(CHUNK_BYTES/3) || !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(data.data)) {
        terminal(record,'REVIEW_INVALID_CHUNK'); return;
      }
      let count;
      try {count = atob(data.data).length;} catch {terminal(record,'REVIEW_INVALID_CHUNK');return;}
      if (!count || count > CHUNK_BYTES || record.bytes + count > MAX_BYTES || (record.index > 0 && data.selection !== undefined)) {
        terminal(record,'REVIEW_INVALID_CHUNK');return;
      }
      const selection = record.index === 0 ? selectionHint(data.selection) : undefined;
      if (record.index === 0 && !selection) {terminal(record,'REVIEW_INVALID_CHUNK');return;}
      record.busy = true;
      if (record.index === 0) record.streamExpiry = setTimeout(()=>terminal(record,'REVIEW_TRANSFER_TIMEOUT'),STREAM_MS);
      let result;
      try {result = await send({type:'P03_REVIEW_CHUNK',sessionId:record.sessionId,index:record.index,
        data:data.data,last:data.last,...(record.index===0?{selection}:{})});} catch {}
      if (active !== record) return;
      if (!result?.ok) {terminal(record,'REVIEW_STAGE_REJECTED');return;}
      record.index++; record.bytes += count; record.busy = false;
      if (data.last) cleanup(record,true);
      else wire('meshscout:review-read',record.rid);
    };
    record.onError = event => {
      if (active === record && event.detail?.rid === record.rid) terminal(record,event.detail.code);
    };
    record.onLeave = ()=>terminal(record,'REVIEW_DOCUMENT_LEFT');
    window.addEventListener('meshscout:review-data',record.onData);
    window.addEventListener('meshscout:review-error',record.onError);
    window.addEventListener('pagehide',record.onLeave);
    wire('meshscout:ripper-review',record.rid);
    respond({ok:true});
  }
  chrome.runtime.onMessage.addListener((message,sender,respond)=>{
    if (sender.id !== chrome.runtime.id) return false;
    if (message?.type === 'P03_REVIEW_PROBE') {
      respond(active?.bound && active.sessionId === message.sessionId ? {ok:true,sessionId:active.sessionId} : {ok:false});return false;
    }
    if (message?.type === 'P03_REVIEW_CAPTURE') {void begin(message,respond);return true;}
    if (message?.type === 'MESH_P03_REVIEW_CANCEL') {
      if (active?.sessionId === message.sessionId) cleanup(active);
      respond({ok:true});return false;
    }
    return false;
  });
})();

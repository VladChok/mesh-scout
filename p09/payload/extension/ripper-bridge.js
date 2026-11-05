/* Mesh Scout P07: isolated bridge for vendored WebGL Ripper v1.3.2 (MIT).
 * Only extension-originated messages can initiate capture/import. Page events are status/data only.
 * This file does not contain or expose the Blender pairing token. */
(() => {
  'use strict';
  const COMMAND = 'webglripper:page';
  const STATUS = 'webglripper:ext';
  const base = Object.freeze({
    __version: '1.3.2', show_preview: false, export_format: 'glb', glb_compact: false,
    export_camera: true, bake_poses: true, should_download_zip: false,
    do_model_view_matrix: true, center_model: false, compute_normals: true,
    unflip_textures: true, skip_duplicates: true, skip_overlays: true,
    weld_vertices: true, export_vertex_colors: true, default_texture_res: '4096x4096',
    is_debug_mode: false
  });
  const toPage = (type, settings = base, bridgeRid = null, reviewRid = null) => {
    document.dispatchEvent(new CustomEvent(COMMAND, {detail: JSON.stringify({
      type, settings: {...base, ...settings, export_format: 'glb', glb_compact: false},
      ...(bridgeRid ? {bridgeRid} : {}), ...(reviewRid ? {reviewRid} : {})
    })}));
  };
  const uuid = rid => typeof rid === 'string' && /^[a-f\d-]{36}$/i.test(rid);
  const request = (kind, rid) => {
    toPage(kind === 'pick' ? 'pick' : 'capture',
      {show_preview: !rid && kind !== 'pick', center_model: !rid},
      rid || null);
  };
  window.addEventListener('meshscout:ripper-direct', event => {
    const data = event.detail;
    if (!uuid(data?.rid)) return;
    request(data.pick ? 'pick' : 'capture', data.rid);
  });
  // Review wire IDs are correlation only. Session authority remains in the separate ISOLATED adapter/SW.
  window.addEventListener('meshscout:ripper-review', event => {
    if (!uuid(event.detail?.rid)) return;
    toPage('review', {show_preview:true, center_model:false, export_camera:false}, null, event.detail.rid);
  });
  window.addEventListener('meshscout:ripper-review-cancel', event => {
    if (uuid(event.detail?.rid)) toPage('review-cancel', base, null, event.detail.rid);
  });
  chrome.runtime.onMessage.addListener((message, sender, respond) => {
    if (sender.id !== chrome.runtime.id || message?.type !== 'MESH_RIPPER_TRIGGER') return false;
    if (!['preview','pick'].includes(message.action)) {respond({ok:false}); return false;}
    request(message.action === 'pick' ? 'pick' : 'capture', null);
    respond({ok:true});
    return false;
  });
  document.addEventListener(STATUS, event => {
    let data;
    try{data = typeof event.detail === 'string' ? JSON.parse(event.detail) : null;}catch{return;}
    if (!data || typeof data !== 'object') return;
    if (data.type === 'state' || data.type === 'contexts' || data.type === 'ready') {
      const metrics = data.result && typeof data.result === 'object' ? data.result : {};
      chrome.runtime.sendMessage({type:'RIPPER_STATUS',ripper:{
        status: data.type === 'contexts' ? 'ready' : String(data.state || 'ready').slice(0,30),
        text: String(data.text || '').slice(0,240),
        contexts: Math.max(0,Math.min(99,Number(data.count ?? data.contexts)||0)),
        meshes: Math.max(0,Math.min(100000,Number(metrics.meshes)||0)),
        textures: Math.max(0,Math.min(100000,Number(metrics.textures)||0)),
        failedTextures: Math.max(0,Math.min(100000,Number(metrics.failedTextures)||0))
      }}).catch(()=>{});
    }
  });
  toPage('hello');
})();

/* Mesh Scout detection module. No page scripts or side effects. */
(function (root) {
  'use strict';
  const MODEL = new Set([
    'glb', 'gltf', 'fbx', 'obj', 'stl', 'ply', 'usd', 'usdz', 'usdc',
    'dae', '3mf', '3ds', 'x3d', 'wrl', 'vrml', 'blend', 'abc',
    'step', 'stp', 'iges', 'igs', 'off', 'splat', 'spz', 'gcode',
    'babylon', 'xkt', 'sfb', 'mesh'
  ]);
  const SIDE = new Set(['bin', 'mtl', 'ktx2', 'basis', 'hdr', 'exr', 'drc', 'meshopt']);
  const TEX = new Set(['png', 'jpg', 'jpeg', 'webp', 'avif', 'tga', 'dds', 'ktx']);
  const MIME = new Map(Object.entries({
    'model/gltf-binary': 'glb', 'model/gltf+json': 'gltf',
    'model/obj': 'obj', 'model/stl': 'stl', 'model/vnd.usdz+zip': 'usdz',
    'model/vnd.collada+xml': 'dae', 'model/3mf': '3mf',
    'application/vnd.autodesk.fbx': 'fbx', 'application/sla': 'stl',
    'application/vnd.ms-pki.stl': 'stl', 'application/vnd.usd+zip': 'usdz',
    'application/vnd.usdz+zip': 'usdz', 'application/vnd.3mf': '3mf',
    'application/vnd.ms-3mfdocument': '3mf'
  }));
  const FILE_PARAM_NAMES = ['filename', 'file', 'name', 'asset', 'model', 'path', 'download'];
  const TEXTURE_PATH = /(?:\/|\b)(?:textures?|maps?|materials?)(?:\/|\b)|(?:albedo|diffuse|normal|roughness|metallic|bump|ao|opacity|basecolor)[_-]/i;
  const CANDIDATE_PATH = /(?:^|[/_\-.])(?:models?|meshes?|geometr(?:y|ies)|3d|assets?|objects?|scene|glb|gltf|lod[0-9]*|draco|vertex|buffers?|meshopt)(?:$|[/_\-.0-9])/i;

  function legalHttpUrl(input) {
    try {
      const u = new URL(input);
      return (u.protocol === 'https:' || u.protocol === 'http:') ? u : null;
    } catch (_) { return null; }
  }
  function decodeName(name) {
    try { return decodeURIComponent(name); } catch (_) { return name; }
  }
  function safeFilename(name) {
    const base = String(name || '').split(/[\\/]/).pop() || 'asset';
    let clean = base.replace(/[<>:"\\/|?*\x00-\x1F]/g, '_').trim().replace(/[. ]+$/, '').slice(0, 115);
    if (!clean || /^\.{1,2}$/.test(clean)) clean = 'asset';
    if (/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)/i.test(clean)) clean = `asset_${clean}`;
    return clean;
  }
  function fileExt(name) {
    const match = String(name).toLowerCase().match(/\.([a-z0-9]{2,9})$/);
    return match ? match[1] : '';
  }
  function recognized(ext) { return MODEL.has(ext) || SIDE.has(ext) || TEX.has(ext); }
  function urlName(url) {
    const u = legalHttpUrl(url);
    if (!u) return '';
    for (const key of FILE_PARAM_NAMES) {
      const value = u.searchParams.get(key);
      if (value) {
        const filename = decodeName(value.split(/[\\/]/).pop());
        if (recognized(fileExt(filename))) return filename;
      }
    }
    return decodeName(u.pathname.split('/').pop() || '');
  }
  function contentDispositionFilename(value) {
    if (!value) return '';
    const utf8 = value.match(/filename\*\s*=\s*(?:UTF-8'')?([^;]+)/i);
    if (utf8) return decodeName(utf8[1].trim().replace(/^"|"$/g, ''));
    const simple = value.match(/filename\s*=\s*(?:"([^"]+)"|([^;]+))/i);
    return simple ? (simple[1] || simple[2]).trim() : '';
  }
  function getHeader(headers, key) {
    if (!headers) return '';
    if (Array.isArray(headers)) {
      const obj = headers.find(h => h.name && h.name.toLowerCase() === key);
      return obj ? (obj.value || '') : '';
    }
    const foundKey = Object.keys(headers).find(k => k.toLowerCase() === key);
    return foundKey ? String(headers[foundKey]) : '';
  }
  function detect({ url, headers = {}, source = 'network' }) {
    const u = legalHttpUrl(url);
    if (!u) return null;
    const mime = getHeader(headers, 'content-type').split(';')[0].trim().toLowerCase();
    const disposition = contentDispositionFilename(getHeader(headers, 'content-disposition'));
    const named = disposition && recognized(fileExt(disposition)) ? disposition : '';
    const filenameCandidate = named || urlName(url) || 'asset';
    const ext = fileExt(filenameCandidate);
    const format = MIME.get(mime) || ext;
    let role = '';
    if (MODEL.has(format)) role = 'model';
    else if (SIDE.has(format)) role = 'resource';
    else if (TEX.has(format) && TEXTURE_PATH.test(u.pathname)) role = 'resource';
    if (!role) return null;
    const filename = safeFilename(filenameCandidate);
    const finalFilename = fileExt(filename) === format ? filename : `${filename.replace(/\.[a-z0-9]{2,9}$/i, '')}.${format}`;
    const rawSize = Number(getHeader(headers, 'content-length'));
    const size = Number.isSafeInteger(rawSize) && rawSize > 0 ? rawSize : null;
    return {
      url: u.href, filename: safeFilename(finalFilename), format: format.toUpperCase(),
      role, mime, bytes: size, source, discoveredAt: new Date().toISOString()
    };
  }
  function inspectRequest({ url, headers = {}, method = 'GET', statusCode = 0, type = '' }) {
    const u = legalHttpUrl(url);
    if (!u) return null;
    const asset = detect({ url, headers });
    const mime = getHeader(headers, 'content-type').split(';')[0].toLowerCase();
    const rawSize = Number(getHeader(headers, 'content-length'));
    const size = Number.isSafeInteger(rawSize) && rawSize > 0 ? rawSize : null;
    const hint = CANDIDATE_PATH.test(`${u.pathname}${u.searchParams.get('type') || ''}`);
    const binary = /(?:octet-stream|binary|x-protobuf|zip|gzip|application\/wasm)/i.test(mime);
    const candidate = Boolean(asset) || (hint && (binary || !mime || /json/i.test(mime))) ||
      (/(?:^|[&?])(?:format|type)=(?:gltf|glb|3d|mesh|model)/i.test(u.search));
    return {
      url: u.href, name: safeFilename(urlName(url) || 'request'),
      mime, bytes: size, method, status: statusCode, type: String(type).slice(0, 24),
      candidate, role: asset?.role || '', format: asset?.format || '',
      discoveredAt: new Date().toISOString()
    };
  }
  function sourceUrlWithoutTokens(url) {
    const u = legalHttpUrl(url);
    return u ? `${u.origin}${u.pathname}` : '';
  }
  const api = { detect, inspectRequest, safeFilename, legalHttpUrl, sourceUrlWithoutTokens, urlName, contentDispositionFilename };
  root.MeshDetect = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof globalThis !== 'undefined' ? globalThis : self);

/* 3D Extractor → Blender source-preserving asset transfer, v1.3.
 * No STL/3MF transformation is involved. Binary dependencies are preserved byte for byte.
 * Works from an MV3 extension worker. Also testable in Node.
 */
(function (scope) {
  'use strict';
  const encoder = new TextEncoder();
  const decoder = new TextDecoder();
  const ENDPOINT = 'http://127.0.0.1:17554/v1';
  const MAX_FILE = 192 * 1024 * 1024;
  const MAX_TOTAL = 384 * 1024 * 1024;
  const MAX_ASSETS = 80;
  const SUPPORTED_IMPORTS = new Set(['glb', 'gltf', 'obj', 'fbx', 'stl', 'ply', 'dae', 'usd', 'usdc', 'usdz']);
  function fail(message) { throw new Error(message); }

  function safeName(name, fallback='model') {
    return (String(name || fallback).normalize('NFKC').replace(/[\\/:*?"<>|\x00-\x1f]/g, '_')
      .replace(/[^\p{L}\p{N} ._()\-]/gu, '_').replace(/^\.+/, '')
      .slice(0, 100) || fallback);
  }
  function extFromUrl(url) {
    try { return (new URL(url).pathname.match(/\.([a-z\d]{2,6})$/i) || [])[1]?.toLowerCase() || ''; }
    catch (_) { return ''; }
  }
  function sniff(bytes, suggestion='') {
    if (bytes.length >= 4 && decoder.decode(bytes.subarray(0,4)) === 'glTF') return 'glb';
    if (decoder.decode(bytes.subarray(0, 19)) === 'Kaydara FBX Binary') return 'fbx';
    if (decoder.decode(bytes.subarray(0, 7)) === 'BLENDER') return 'blend';
    if (bytes.length >= 8 && bytes[0] === 0x50 && bytes[1] === 0x4b) return suggestion === 'usdz' ? 'usdz' : 'zip';
    if (bytes.length && [123, 32, 10, 13, 9].includes(bytes[0])) {
      try { const json = JSON.parse(decoder.decode(bytes)); if (json.asset && json.asset.version && (json.meshes || json.scenes)) return 'gltf'; }
      catch (_) { /* not JSON glTF */ }
    }
    return suggestion || 'bin';
  }
  function validateUrl(url, sourceOrigin=null) {
    let parsed;
    try { parsed = new URL(url); } catch { fail('Некорректный URL ресурса.'); }
    if (!['http:', 'https:'].includes(parsed.protocol)) fail('Поддерживаются только HTTP(S)-ресурсы, не blob:/data: URL.');
    if (parsed.username || parsed.password) fail('URL содержит учётные данные.');
    if (sourceOrigin && parsed.origin !== sourceOrigin) fail('Зависимость находится на другом домене: ' + parsed.hostname);
    return parsed;
  }
  async function fetchBytes(url, fetcher=fetch) {
    validateUrl(url);
    // Explicitly never transmit browser cookies or authorization headers.
    const response = await fetcher(url, {credentials:'omit', redirect:'follow', cache:'no-store'});
    if (!response.ok) fail('Не удалось получить ' + new URL(url).pathname.slice(-70) + ': HTTP ' + response.status);
    if (!response.url || !['http:', 'https:'].includes(new URL(response.url).protocol)) fail('Небезопасный редирект ресурса.');
    const length = Number(response.headers?.get?.('content-length') || 0);
    if (length > MAX_FILE) fail('Файл слишком большой (лимит 192 МБ).');
    if (!response.body || !response.body.getReader) {
      const bytes = new Uint8Array(await response.arrayBuffer());
      if (bytes.byteLength > MAX_FILE) fail('Файл превышает лимит 192 МБ.');
      return bytes;
    }
    const reader = response.body.getReader();
    const chunks = [];
    let total = 0;
    try {
      while (true) {
        const {done, value} = await reader.read();
        if (done) break;
        total += value.byteLength;
        if (total > MAX_FILE) { await reader.cancel(); fail('Файл превышает лимит 192 МБ.'); }
        chunks.push(value);
      }
    } finally { reader.releaseLock(); }
    const bytes = new Uint8Array(total);
    let offset = 0;
    for (const chunk of chunks) {bytes.set(chunk, offset); offset+=chunk.byteLength;}
    return bytes;
  }
  function byteLength(files) { return files.reduce((n,f)=>n + f.bytes.byteLength,0); }
  function assertLimits(files) {
    if (files.length > MAX_ASSETS) fail('Слишком много зависимостей (лимит 80).');
    if (byteLength(files) > MAX_TOTAL) fail('Сцена превышает лимит 384 МБ.');
  }
  function textureExtension(uri) {
    const ext = extFromUrl(uri);
    if (['jpg','jpeg','png','webp','ktx2','bmp','tif','tiff','gif'].includes(ext)) return ext;
    return 'png'; // if server used extensionless image URL; preserved bytes, not transcoded
  }
  async function packGltf(url, bytes, fetcher) {
    let json;
    try { json = JSON.parse(decoder.decode(bytes)); } catch { fail('Не удалось разобрать GLTF JSON.'); }
    if (!json.asset || !json.asset.version) fail('Неверный GLTF: отсутствует asset.version.');
    const root = validateUrl(url);
    const files = [];
    const cached = new Map();
    let next = 0;
    let altered = false;
    const warnings = [];
    const resolveDependency = async (uri, type) => {
      if (typeof uri !== 'string' || !uri || uri.startsWith('data:')) return uri;
      if (uri.startsWith('blob:')) fail('BLOB-зависимость недоступна из service worker.');
      const resolved = new URL(uri, url);
      validateUrl(resolved.href, root.origin);
      if (cached.has(resolved.href)) return cached.get(resolved.href);
      const ext = type === 'buffer' ? 'bin' : textureExtension(resolved.href);
      const localName = `assets/asset_${String(++next).padStart(3, '0')}.${ext}`;
      const fileBytes = await fetchBytes(resolved.href, fetcher);
      files.push({path:localName,bytes:fileBytes});
      cached.set(resolved.href,localName);
      assertLimits([{path:'model.gltf',bytes}, ...files]);
      return localName;
    };
    for (const buf of json.buffers || []) {
      if (buf.uri && !buf.uri.startsWith('data:')) { buf.uri = await resolveDependency(buf.uri, 'buffer'); altered = true; }
    }
    for (const image of json.images || []) {
      if (image.uri && !image.uri.startsWith('data:')) { image.uri = await resolveDependency(image.uri, 'image'); altered = true; }
    }
    const main = altered ? encoder.encode(JSON.stringify(json)) : bytes;
    const packaged = [{path:'model.gltf',bytes:main},...files];
    assertLimits(packaged);
    return {format:'gltf', mainPath:'model.gltf', files:packaged, warnings,
      reportedTextures:(json.images || []).length};
  }
  async function packObj(url, bytes, fetcher) {
    const root=validateUrl(url);
    const original=decoder.decode(bytes);
    const files=[]; const warnings=[];
    let next=0;
    const seen=new Map();
    const getDep=async (name,typ) => {
      const full=new URL(name,url).href;
      validateUrl(full,root.origin);
      if (seen.has(full)) return seen.get(full);
      const ext=typ==='mtl'?'mtl':textureExtension(full);
      const local=`assets/asset_${String(++next).padStart(3,'0')}.${ext}`;
      const b=await fetchBytes(full,fetcher);
      files.push({path:local,bytes:b}); seen.set(full,local);
      assertLimits([{path:'model.obj',bytes},...files]);
      return {local, bytes:b};
    };
    let textures=0;
    const lines=original.split(/(\r?\n)/);
    for (let i=0;i<lines.length;i+=2) {
      const m=lines[i].match(/^(\s*mtllib\s+)([^\r\n]+?)\s*$/i);
      if (!m) continue;
      if (/\s/.test(m[2].trim())) { warnings.push('OBJ: несколько MTL или пробелы в имени, пропущено.'); continue; }
      const dep=await getDep(m[2].trim(),'mtl');
      let mtl=decoder.decode(dep.bytes);
      const mtlLines=mtl.split(/(\r?\n)/);
      for (let j=0;j<mtlLines.length;j+=2) {
        const mm=mtlLines[j].match(/^(\s*(?:map_Kd|map_Ka|map_Ks|map_Ke|map_d|map_bump|bump|norm|disp)\s+)([^\r\n]+?)\s*$/i);
        if (!mm) continue;
        // MTL flags like -s/-o need a parser; do not invent incorrect texture bindings.
        if (mm[2].trim().startsWith('-')) { warnings.push('MTL: карта с опциями, проверь вручную: '+mm[2].slice(0,45));continue; }
        const texUrl=new URL(mm[2].trim(),new URL(m[2].trim(),url).href).href;
        validateUrl(texUrl,root.origin);
        const t=await getDep(texUrl,'image');
        mtlLines[j]=mm[1] + t.local.split('/').pop(); // MTL file sits in assets/
        textures++;
      }
      dep.bytes=encoder.encode(mtlLines.join(''));
      const matchFile=files.find(f=>f.path===dep.local);
      if (matchFile) matchFile.bytes=dep.bytes;
      lines[i]=m[1]+dep.local;
    }
    const main=encoder.encode(lines.join(''));
    const packaged=[{path:'model.obj',bytes:main},...files];
    assertLimits(packaged);
    return {format:'obj',mainPath:'model.obj',files:packaged,warnings,reportedTextures:textures};
  }
  async function collectModel(model, fetcher=fetch) {
    const url=model.url; validateUrl(url);
    const bytes=await fetchBytes(url,fetcher);
    const hinted=(model.format||extFromUrl(url)||'').toLowerCase();
    const detected=sniff(bytes,hinted);
    if (detected==='bin' || detected==='unknown') fail('Это сырой BIN-буфер без описания сетки. Найди родительский .gltf и отправь его.');
    if (detected==='blend') fail('Импорт .blend запрещён: файл проекта не является безопасным обменным форматом.');
    if (detected==='zip' || !SUPPORTED_IMPORTS.has(detected)) fail('Blender Bridge пока не импортирует формат '+detected+'.');
    if (detected==='gltf') return packGltf(url,bytes,fetcher);
    if (detected==='obj') return packObj(url,bytes,fetcher);
    const packaged={format:detected,mainPath:'model.'+detected,
      files:[{path:'model.'+detected,bytes}],warnings:[],reportedTextures:null};
    assertLimits(packaged.files);
    return packaged;
  }
  async function hashHex(bytes) {
    const digest=await crypto.subtle.digest('SHA-256',bytes);
    return Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('');
  }
  async function bridgeFetch(path,token,options={}, fetcher=fetch) {
    if (!token || token.length < 32) fail('Введи секретный ключ из Blender Bridge.');
    const headers={'X-Bridge-Token':token,...options.headers};
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),120000);
    let r;
    try {r=await fetcher(ENDPOINT+path,{...options,headers,signal:controller.signal,credentials:'omit',cache:'no-store'});}
    catch(e) {fail('Blender Bridge недоступен (127.0.0.1:17554): '+e.message);}
    finally {clearTimeout(timeout);}
    const text=await r.text();
    let data={}; try {data=JSON.parse(text);} catch {data={error:text.slice(0,100)};}
    if (!r.ok) fail(data.error||('Bridge HTTP '+r.status));
    return data;
  }
  async function transferToBlender(model, token, fetcher=fetch, report=()=>{}) {
    report('Поиск исходных файлов...');
    const pkg=await collectModel(model,fetcher);
    const origin=new URL(model.url).hostname;
    const desc=[];
    for (const file of pkg.files) desc.push({path:file.path,size:file.bytes.byteLength,sha256:await hashHex(file.bytes)});
    const id=crypto.randomUUID();
    const data={job_id:id,main_path:pkg.mainPath,format:pkg.format,source_host:origin,files:desc};
    report(`Найдено ${pkg.files.length} файл(ов). Передача без перекодирования...`);
    await bridgeFetch('/jobs',token,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)},fetcher);
    for(let i=0;i<pkg.files.length;i++) {
      await bridgeFetch('/jobs/'+id+'/files/'+i,token,
        {method:'PUT',headers:{'Content-Type':'application/octet-stream'},body:pkg.files[i].bytes},fetcher);
      report('Передано '+(i+1)+'/'+pkg.files.length+' файлов');
    }
    await bridgeFetch('/jobs/'+id+'/commit',token,{method:'POST'},fetcher);
    report('Blender импортирует сцену...');
    for(let i=0;i<50;i++) {
      await new Promise(resolve=>setTimeout(resolve,400));
      const state=await bridgeFetch('/jobs/'+id,token,{method:'GET'},fetcher);
      if(state.status==='imported') return {...state,format:pkg.format,textureSources:pkg.reportedTextures,warnings:[...pkg.warnings,...(state.warnings||[])]};
      if(state.status==='failed') fail(state.error||'Blender не смог импортировать файл.');
    }
    fail('Blender обрабатывает импорт дольше 20 секунд. Проверь вкладку Bridge.');
  }
  scope.ExtractorBridge={collectModel,packGltf,packObj,sniff,hashHex,bridgeFetch,transferToBlender,
    ENDPOINT,MAX_FILE,MAX_TOTAL};
})(typeof self!=='undefined'?self:globalThis);

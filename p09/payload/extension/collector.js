'use strict';
const $=id=>document.getElementById(id);
const params=new URLSearchParams(location.search);
const tabId=Number(params.get('tab'));
const index=Number(params.get('id'));
let target=null;
const log=(text)=>{$('log').textContent+=`\n${text}`;$('log').scrollTop=$('log').scrollHeight;};
const say=text=>{$('status').textContent=text;};
async function ask(type,extra={}){
  const result=await chrome.runtime.sendMessage({type,tabId,...extra});
  if(!result?.ok)throw Error(result?.error||'Нет ответа расширения.');
  return result.result;
}
function checkURL(url,base,allowExternal){
  const u=MeshDetect.legalHttpUrl(url);
  if(!u)throw Error('Небезопасный адрес зависимости: не http(s).');
  if(!allowExternal&&!MeshPackage.sameOrigin(url,base))throw Error('Домен зависимости не разрешён.');
  return u.href;
}
async function fetchBytes(url,base,allowExternal,cookies){
  const src=checkURL(url,base,allowExternal);
  const response=await fetch(src,{credentials:cookies?'include':'omit',redirect:'follow',cache:'default',referrerPolicy:'no-referrer'});
  if(!response.ok)throw Error(`HTTP ${response.status} для ${MeshPackage.bareUrl(src)}`);
  if(!MeshDetect.legalHttpUrl(response.url))throw Error('Неожиданный адрес ответа.');
  if(!allowExternal&&!MeshPackage.sameOrigin(response.url,base))throw Error('Редирект на другой домен заблокирован.');
  const contentSize=Number(response.headers.get('content-length')||0);
  if(contentSize>250*1024*1024)throw Error('Файл больше лимита 250 МБ.');
  const reader=response.body?.getReader();
  if(!reader){
    const data=new Uint8Array(await response.arrayBuffer());
    if(data.byteLength>250*1024*1024)throw Error('Файл слишком большой.');
    return data;
  }
  const pieces=[];let size=0;
  while(true){
    const {done,value}=await reader.read();
    if(done)break;
    size+=value.byteLength;
    if(size>250*1024*1024){await reader.cancel();throw Error('Превышено 250 МБ на файл.');}
    pieces.push(value);
  }
  const merged=new Uint8Array(size);let at=0;
  for(const piece of pieces){merged.set(piece,at);at+=piece.length;}
  return merged;
}
async function collect(){
  const {item,pageUrl}=target;
  const external=$('external').checked;
  const cookies=$('cookies').checked;
  $('start').disabled=true;$('fail').textContent='';$('log').textContent='';
  say('Собираем…');
  const entries=[];const failures=[];
  let count=0,total=0;
  const download=async (url,filename,base)=>{
    if(++count>150)throw Error('Достигнут лимит 150 файлов.');
    const bytes=await fetchBytes(url,base,external,cookies);
    total+=bytes.byteLength;
    if(total>250*1024*1024)throw Error('Суммарный размер больше 250 МБ.');
    entries.push({name:filename,bytes});
    log(`✓ ${filename} · ${(bytes.length/1024).toFixed(1)} KB`);
    return bytes;
  };
  const mainUrl=item.url;
  const mainName=MeshPackage.safeSlug(item.filename).replace(/\.[^.]+$/,'');
  try{
    const mainData=await fetchBytes(mainUrl,mainUrl,external,cookies);
    log(`✓ Загружена модель ${item.filename}`);
    let rootName=`${mainName}.${item.format.toLowerCase()}`;
    let mainResult=mainData;
    if(item.format==='GLTF'){
      rootName=`${mainName}.gltf`;
      const {bytes,deps}=MeshPackage.planGltf(mainData,mainUrl);
      mainResult=bytes;
      for(const dep of deps){
        try{await download(dep.url,dep.target,mainUrl);}
        catch(err){failures.push({file:MeshPackage.bareUrl(dep.url),reason:String(err.message||err)});
          log(`× Пропущено ${MeshPackage.bareUrl(dep.url)}: ${String(err.message||err)}`);}
      }
    }else if(item.format==='OBJ'){
      rootName=`${mainName}.obj`;
      const {bytes,deps}=MeshPackage.planObj(mainData,mainUrl);
      mainResult=bytes;
      for(const dep of deps){
        try{
          const mtlData=await fetchBytes(dep.url,mainUrl,external,cookies);
          const mtl=MeshPackage.planMtl(mtlData,dep.url);
          for(const texture of mtl.deps){
            try{await download(texture.url,texture.target,mainUrl);}
            catch(err){failures.push({file:MeshPackage.bareUrl(texture.url),reason:String(err.message||err)});
              log(`× Текстура пропущена: ${MeshPackage.bareUrl(texture.url)}`);}
          }
          entries.push({name:dep.target,bytes:mtl.bytes});
          total+=mtl.bytes.byteLength;
          count++;log(`✓ ${dep.target}`);
        }catch(err){failures.push({file:MeshPackage.bareUrl(dep.url),reason:String(err.message||err)});log(`× MTL: ${String(err.message||err)}`);}
      }
    }
    entries.unshift({name:rootName,bytes:mainResult});total+=mainResult.byteLength;
    if(entries.length>150||total>250*1024*1024)throw Error('Лимит пакета: 150 файлов / 250 МБ.');
    const manifest={
      generator:'Mesh Scout v0.2',builtAt:new Date().toISOString(),
      page:MeshPackage.bareUrl(pageUrl),source:MeshPackage.bareUrl(mainUrl),
      copyright:'Проверяйте права, автора и лицензию на исходном сайте.',
      partial:failures.length>0,failures,files:entries.map(e=>({name:e.name,bytes:e.bytes.length}))
    };
    entries.push({name:'mesh-scout-manifest.json',text:JSON.stringify(manifest,null,2)});
    const zip=MeshZip.makeZip(entries);
    const local=URL.createObjectURL(zip);
    const anchor=document.createElement('a');anchor.href=local;
    anchor.download=`mesh-scout-${mainName}.zip`;anchor.click();
    setTimeout(()=>URL.revokeObjectURL(local),30000);
    say(failures.length?`Готово с пропусками (${failures.length})`:'ZIP готов');
    log(`\nZIP: ${(zip.size/1024/1024).toFixed(2)} MB; файлов: ${entries.length}`);
    if(failures.length)$('fail').textContent=`Часть зависимостей отсутствует (${failures.length}). Смотри журнал и manifest.`;
  }catch(err){say('Ошибка');$('fail').textContent=String(err.message||err);log(`× ${err.message||err}`);}
  finally{$('start').disabled=false;}
}
async function init(){
  try{
    // HTML escapes all names via textContent, never renders remote content as HTML.
    if(!Number.isSafeInteger(tabId)||!Number.isSafeInteger(index)||tabId<0||index<0)throw Error('Неверный адрес пакета.');
    target=await ask('GET_PACKAGE_ITEM',{index});
    $('name').textContent=`${target.item.filename} (${target.item.format})`;
    $('source').textContent=MeshPackage.bareUrl(target.item.url);
    $('log').textContent='Готов. Нажми «Собрать ZIP». Файлы сохраняются только локально.';
    $('start').disabled=false;
  }catch(err){$('fail').textContent=String(err.message||err);$('log').textContent='Не удалось найти исходный файл.';}
}
$('start').addEventListener('click',collect);init();

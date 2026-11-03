/* Minimal ZIP writer: uncompressed entries, UTF-8 names, 32-bit ZIP (no dependency). */
(function(root){
'use strict';
const utf8=new TextEncoder();
const table=new Uint32Array(256);
for(let i=0;i<256;i++){
  let crc=i;
  for(let j=0;j<8;j++)crc=(crc&1)?(0xedb88320^(crc>>>1)):(crc>>>1);
  table[i]=crc>>>0;
}
function crc32(bytes){
  let crc=0xffffffff;
  for(const byte of bytes)crc=table[(crc^byte)&255]^(crc>>>8);
  return (crc^0xffffffff)>>>0;
}
function u16(view,offset,n){view.setUint16(offset,n,true);}
function u32(view,offset,n){view.setUint32(offset,n>>>0,true);}
function zipFilename(input){
  const bits=String(input||'asset').replace(/\\/g,'/').split('/');
  const safe=bits.filter(x=>x!=='' && x!=='.' && x!=='..').map(x=>x.replace(/[<>:"|?*\x00-\x1f]/g,'_').slice(0,110));
  if(!safe.length) throw Error('Недопустимое имя файла ZIP.');
  return safe.join('/').slice(0,240);
}
function makeZip(entries){
  if(!Array.isArray(entries)||entries.length>200)throw Error('В ZIP допускается до 200 файлов.');
  const parts=[];const index=[];
  let offset=0;
  const names=new Set();
  for(const entry of entries){
    const name=zipFilename(entry.name);
    if(names.has(name))throw Error(`Повтор имени в архиве: ${name}`);
    names.add(name);
    const nameBytes=utf8.encode(name);
    const body=entry.bytes instanceof Uint8Array ? entry.bytes : utf8.encode(String(entry.text||''));
    if(body.length>300*1024*1024 || offset+body.length>500*1024*1024)
      throw Error('Файл слишком большой для ZIP-пакета.');
    const local=new Uint8Array(30+nameBytes.length);
    const h=new DataView(local.buffer);
    u32(h,0,0x04034b50);u16(h,4,20);u16(h,6,0x0800);u16(h,8,0);
    u16(h,10,0);u16(h,12,0); // zero DOS datetime for reproducibility
    u32(h,14,crc32(body));u32(h,18,body.length);u32(h,22,body.length);
    u16(h,26,nameBytes.length);u16(h,28,0);
    local.set(nameBytes,30);
    parts.push(local,body);
    index.push({nameBytes,body,offset});
    offset+=local.length+body.length;
  }
  const centralStart=offset;
  for(const entry of index){
    const central=new Uint8Array(46+entry.nameBytes.length);
    const h=new DataView(central.buffer);
    u32(h,0,0x02014b50);u16(h,4,20);u16(h,6,20);u16(h,8,0x0800);
    u16(h,10,0);u16(h,12,0);u16(h,14,0);
    u32(h,16,crc32(entry.body));u32(h,20,entry.body.length);u32(h,24,entry.body.length);
    u16(h,28,entry.nameBytes.length);u16(h,30,0);u16(h,32,0);
    u16(h,34,0);u16(h,36,0);u32(h,38,0);u32(h,42,entry.offset);
    central.set(entry.nameBytes,46);
    parts.push(central);offset+=central.length;
  }
  const end=new Uint8Array(22);
  const h=new DataView(end.buffer);
  u32(h,0,0x06054b50);u16(h,4,0);u16(h,6,0);
  u16(h,8,index.length);u16(h,10,index.length);
  u32(h,12,offset-centralStart);u32(h,16,centralStart);u16(h,20,0);
  parts.push(end);
  return new Blob(parts,{type:'application/zip'});
}
const api={makeZip,crc32,zipFilename};
root.MeshZip=api;
if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof globalThis!=='undefined'?globalThis:self);

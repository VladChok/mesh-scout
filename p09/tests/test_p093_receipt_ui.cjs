'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

const source=fs.readFileSync(path.resolve(__dirname,'../payload/extension/direct-bridge.js'),'utf8');
const bridge=vm.runInNewContext(source+'\n;DirectBridge;', {}, {filename:'direct-bridge.js'});

test('old installed Maya: warning does not imply missing PNG',()=>{
  const text=bridge.formatReceipt({
    result:'PARTIAL',meshes:1,uv_layers:1,images:1,linked_images:1,
    missing_assets:1,warnings:['FBX intermediary: topology/shader fidelity not guaranteed']
  },'maya');
  assert.match(text,/FBX: частичная точность/);
  assert.match(text,/Привязано: 1/);
  assert.match(text,/Предупреждений: 1/);
  assert.doesNotMatch(text,/Отсутствует файлов:|Не удалось:/);
});

test('missing source files counted even with conversion warnings',()=>{
  const text=bridge.formatReceipt({
    result:'PARTIAL',meshes:1,uv_layers:1,images:2,linked_images:1,
    missing_assets:99,warnings:[
      'FBX intermediary: topology/shader fidelity not guaranteed',
      'Missing texture: roughness.png','NO_ORIGINAL_IMAGE_BYTES: Missing / baseColor',
      'NORMAL_MAP_RETAINED_NOT_CONNECTED',
      'Missing texture: roughness.png'
    ]
  },'maya');
  assert.match(text,/Отсутствует файлов: 2/);
  assert.match(text,/Предупреждений: 5/);
});

test('Blender receipt keeps authoritative backend missing_assets count',()=>{
  const text=bridge.formatReceipt({
    meshes:2,uv:2,images:5,linked_images:4,missing_assets:1,warnings:['Missing texture: metallic.png']
  },'blender');
  assert.match(text,/Мешей: 2/);
  assert.match(text,/Отсутствует файлов: 1/);
});

test('full import without missing/warnings avoids noise',()=>{
  const text=bridge.formatReceipt({
    status:'done',meshes:1,uv:1,images:1,linked_images:1,missing_assets:0,warnings:[]
  },'maya');
  assert.match(text,/^Импортировано ·/);
  assert.doesNotMatch(text,/PARTIAL|Отсутствует|Предупреждений/);
});

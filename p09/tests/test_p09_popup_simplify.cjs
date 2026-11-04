'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');

const root=path.resolve(__dirname,'../payload/extension');
const read=file=>fs.readFileSync(path.join(root,file),'utf8');
const html=read('popup.html');
const ui=read('popup.js');
const direct=read('direct-popup.js');
const main=html.split('<details class="advanced"')[0];
const technical=html.split('<details class="advanced"')[1]||'';

test('simple artist flow exposes only Find and Send as prominent actions',()=>{
  assert.equal((html.match(/class="main-button(?: soft)?"/g)||[]).length,2);
  assert.match(main,/id="start"/);
  assert.match(main,/id="direct-model"/);
  assert.match(main,/id="send-target"/);
  assert.match(main,/id="direct-send"/);
  assert.match(main,/id="clean-maya"/);
  assert.match(main,/id="clean-asset-name"/);
  assert.match(main,/id="direct-status"/);
  assert.doesNotMatch(main,/id="ripper-preview"|id="tab-requests"|id="pair-token"|id="scan"|id="export"/);
});

test('all technical functions are preserved behind nested details',()=>{
  for(const id of ['gpu-engine','gpu','ripper-preview','ripper-pick','scan','stop','clear',
    'tab-models','tab-resources','tab-requests','query','candidates',
    'items','download-all','export','pair-token','pair-save','allowed-origins',
    'direct-cancel','bridge-addon','bridge-guide']){
    assert.match(technical,new RegExp('id="'+id+'"'));
  }
  assert.ok((html.match(/<details\b/g)||[]).length>=5);
  assert.equal((html.match(/<details\b/g)||[]).length,(html.match(/<\/details>/g)||[]).length);
});

test('all literal UI handlers continue to find one unique DOM id',()=>{
  const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
  assert.equal(new Set(ids).size,ids.length,'duplicate DOM ID');
  const referenced=[...ui.matchAll(/\bel\('([^']+)'\)/g),...direct.matchAll(/\$\('([^']+)'\)/g)].map(m=>m[1]);
  for(const id of referenced){
    assert.ok(ids.includes(id),'missing DOM id '+id);
  }
  for(const tab of ['models','resources','requests'])assert.ok(ids.includes('tab-'+tab));
});

test('Clean option remains opt-in and is visible only for Maya target',()=>{
  assert.match(direct,/meshScoutCleanMaya/);
  assert.match(direct,/\$\('clean-options'\)\.hidden=target!=='maya'/);
  assert.doesNotMatch(html,/<input[^>]+id="clean-maya"[^>]+checked/);
  assert.match(html,/<option value="maya">Maya 2026<\/option>/);
  assert.match(html,/<option value="blender">Blender<\/option>/);
});

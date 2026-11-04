'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {cube,decode}=require('./p096_fixtures.js');
const basic=require('../payload/extension/gpu-glb.js');
test('Basic writer retains separate draw identities and UV/normal split indices',()=>{
 const result=basic.write([cube('Left'),cube('Right',[2,0,0])]);
 const doc=decode(result.arrayBuffer).doc;
 assert.equal(doc.meshes.length,2);assert.equal(doc.nodes.length,2);
 assert.equal(doc.accessors[doc.meshes[0].primitives[0].attributes.POSITION].count,24);
 assert.equal(result.stats.triangles,24);
});
test('Clean is explicit Maya-only metadata, with no default enable or vendor patch',()=>{
 const source=fs.readFileSync(require.resolve('../payload/extension/direct-bridge.js'),'utf8');
 assert.match(source,/target==='maya'&&\(options.cleanMaya\?\?saved.meshScoutCleanMaya\)===true/);
 assert.match(source,/clean_maya:true/);
 const html=fs.readFileSync(require.resolve('../payload/extension/popup.html'),'utf8');
 assert.match(html,/<input id="clean-maya" type="checkbox">/);
 assert.doesNotMatch(html,/<input id="clean-maya"[^>]*checked/);
});
test('Clean HOLD is visible and cannot be confused with clean success',()=>{
 const source=fs.readFileSync(require.resolve('../payload/extension/direct-bridge.js'),'utf8');
 const bridge=vm.runInNewContext(source+'\nDirectBridge;',{});
 const result=bridge.formatReceipt({result:'PARTIAL',clean_status:'HOLD',warnings:['MATERIAL_HOLD: MISSING_BASECOLOR']},'maya');
 assert.match(result,/Clean Maya Import \u043d\u0435 \u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d/);
});

'use strict';
// Reuses the accepted actual legacy-controller fixture and real HMAC/witness verification.
// In-memory store and machine.cohort service seam are explicit; no primary data or network.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),nc=require('node:crypto');
const original=path.resolve(__dirname,'../../p033-legacy-undefined/test_legacy_undefined.cjs');
let prefix=fs.readFileSync(original,'utf8').split("test('legacy fixture")[0];
const oldManifest=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../../p033-legacy-undefined/extension/recovery-machine-cohort.json')));
const pin='8f37a8ff6851a9491eedb8f495d22718bfaaa53ab7a75d004d5041e019ffb72f';
prefix=prefix.replace("const manifest={sha:'a'.repeat(64),receiverPins:{'mesh_scout_maya.py':'1'.repeat(64),'mesh_scout_receiver.py':'2'.repeat(64),'mesh_scout_recovery.py':'3'.repeat(64)}};",'let manifest='+JSON.stringify({sha:pin,receiverPins:oldManifest.receiverFiles})+';');
prefix=prefix.replace('cohort:async()=>manifest','cohort:async()=>{if(fault.cohort)throw Error("SYNTHETIC_CURRENT_COHORT_HOLD");return manifest;}');
prefix=prefix.replace('return {api,calls,fault,','return {switchCandidate(next){manifest=next;api=require('+JSON.stringify(path.join(__dirname,'review-retirement.js'))+').createP033ReviewRetirement({store,chrome,recovery,machine:{...verifier,cohort:async()=>{if(fault.cohort)throw Error("SYNTHETIC_CURRENT_COHORT_HOLD");return manifest;}},fetcher,clock:()=>time});this.api=api;},store,codec,rows,mac,KEY,setTime:v=>{time=v;},api,calls,fault,');
const m=new Module(original,module);m.filename=original;m.paths=Module._nodeModulePaths(path.dirname(original));m._compile(prefix+'\nmodule.exports={fixture,codec,rows,mac,KEY};',original);
const {fixture,codec,rows,mac}=m.exports;
const NEXT={sha:'b'.repeat(64),receiverPins:{...oldManifest.receiverFiles,'mesh_scout_receiver.py':'c'.repeat(64)}};
async function active(kind='undefined'){const f=await fixture(kind);assert.equal((await f.run()).ok,true);return f;}
const digest=v=>codec.hash(v),id='1b1555f2-95d5-4916-b56f-f2b1f83145bd',audit=id+'~retirement';
test('exact prior active legacy and full-bytes grants remain byte-preserving under new runtime',async()=>{
 for(const kind of ['undefined','bytes']){const f=await active(kind),before=await digest(f.state),n=f.calls.witnesses,w=f.calls.writes;f.switchCandidate(NEXT);const p=await f.api.inspect(f.state);assert.equal(p.active,true);assert.equal(p.hold,false);assert.ok(p.retained.has(id)&&p.retained.has(audit));assert.equal(await digest(f.state),before);assert.equal(f.calls.writes,w);assert.equal(f.calls.witnesses,n);assert.equal(f.grant().data.candidateSHA,pin);assert.equal((await f.run()).ok,false);assert.equal(f.calls.witnesses,n);}
});
test('historical active false hasWork still binds volatile status; true hasWork allows ordinary new row',async()=>{
 const f=await active();f.switchCandidate(NEXT);f.setStatus({directStatus:{code:'NEW_UNRELATED'}});assert.equal((await f.api.inspect(f.state)).hold,true);f.setStatus({});
 await f.store.atomic(a=>f.api.recordNewWork(a,'22222222-2222-4222-8222-222222222222'));assert.equal(f.grant().data.hasWork,true);assert.equal(f.grant().data.candidateSHA,pin);f.inject({id:'22222222-2222-4222-8222-222222222222',phase:'staged'});f.setStatus({directStatus:{code:'NORMAL_NEW_WORK'}});assert.equal((await f.api.inspect(f.state)).active,true);assert.equal(f.row().bytes,undefined);
});
test('current runtime cohort verification failure cannot fall back to old manifest',async()=>{const f=await active();f.switchCandidate(NEXT);f.fault.cohort=true;assert.equal((await f.api.inspect(f.state)).hold,true);});
test('nonactive, unknown generation and damaged grant signatures remain HOLD',async()=>{
 for(const change of [d=>d.state='pending',d=>d.state='requesting',d=>d.state='held_after_active_drift',d=>d.candidateSHA='d'.repeat(64)]){const f=await active();change(f.grant().data);f.resignGrant();f.switchCandidate(NEXT);assert.equal((await f.api.inspect(f.state)).hold,true);}
 const f=await active();f.grant().mac='0'.repeat(64);f.switchCandidate(NEXT);assert.equal((await f.api.inspect(f.state)).hold,true);
});
test('re-signed historical witness or receiver-pin mutation cannot escape original manifest binding',async()=>{
 for(const field of ['candidateSHA','receiverPins','rowSHA']){const f=await active(),d=f.grant().data;for(const phase of ['initial','final']){const c=d[phase+'Challenge'],w=d[phase+'Witness'];if(field==='receiverPins')c.receiverPins={...c.receiverPins,'mesh_scout_receiver.py':'e'.repeat(64)};else c[field]='e'.repeat(64);w.payload[field]=structuredClone(c[field]);w.mac=mac('mesh-scout-machine-idle/v1',w.payload);}f.resignGrant();f.switchCandidate(NEXT);assert.equal((await f.api.inspect(f.state)).hold,true);}
});
test('fresh retirement uses current manifest and never creates a historical grant',async()=>{const f=await fixture();f.switchCandidate(NEXT);assert.equal((await f.run()).ok,true);assert.equal(f.grant().data.candidateSHA,NEXT.sha);assert.deepEqual(f.grant().data.initialChallenge.receiverPins,NEXT.receiverPins);assert.equal(f.calls.witnesses,2);assert.equal((await f.api.inspect(f.state)).active,true);});
test('only history resolver/inspect binding changes, operative challenge/execute/guard/accounting remain exact',()=>{const before=fs.readFileSync(path.resolve(__dirname,'../../p033-legacy-undefined/extension/review-retirement.js'),'utf8'),after=fs.readFileSync(path.join(__dirname,'review-retirement.js'),'utf8');for(const [start,end]of [['  function challenge(','  // Pure authenticated projection:'],['  async function authority(','  // Owner-only observation.'],['  async function readStatus(',null]]){const slice=s=>s.slice(s.indexOf(start),end?s.indexOf(end):undefined);assert.equal(slice(after),slice(before));}assert.equal(nc.createHash('sha256').update(fs.readFileSync(path.resolve(__dirname,'../../p033-legacy-undefined/extension/recovery-machine-cohort.json'))).digest('hex'),pin);});

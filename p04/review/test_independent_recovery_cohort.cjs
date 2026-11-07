'use strict';
// Actual immutable verifier modules and real SHA/HMAC. No Chrome, IDB or HTTP.
const test=require('node:test'),assert=require('node:assert/strict');
const F=require('./recovery_history_fixture.js');

test('real thirteen-file cohort accepts exact bytes or rejects the reproduced old background mismatch',async()=>{
 const f=await F.fixture({repair:false}),bad=Object.entries(f.rt.data.extensionFiles).filter(([n,p])=>F.digest(f.rt.files.get(n))!==p).map(([n])=>n);
 // A repaired candidate must have no mismatch; test both old and fixed inputs.
 assert.ok(bad.length===0||JSON.stringify(bad)==='["background.js"]');
 if(bad.length)await assert.rejects(f.machine.cohort(),/MACHINE_COHORT_HOLD/);
 else assert.equal((await f.machine.cohort()).sha,F.digest(f.rt.original));
 assert.equal(f.calls.writes,0);assert.ok(f.calls.fetch.every(n=>!n.includes('http')));
});

test('current13 raw-byte cohort preserves signed330c machine and signed8f37 retirement without writes',async()=>{
 const f=await F.fixture(),before=await F.codec.hash(f.state),p=await f.core.classify(f.state);
 assert.equal(p.hold,false);assert.ok(p.retained.has(F.M)&&p.retained.has(F.R)&&p.retained.has(F.T)&&p.retained.has(F.TARGET));
 assert.equal((await f.machine.cohort()).sha,F.digest(f.rt.regenerated));
 assert.ok(f.calls.preparedVerification>0);assert.equal(f.calls.writes,0);assert.equal(await F.codec.hash(f.state),before);
});

test('signed legacy undefined retirement stays authenticated while missing bytes remain missing',async()=>{
 const f=await F.fixture({legacyUndefined:true}),before=await F.codec.hash(f.state),p=await f.core.classify(f.state);
 assert.equal(p.hold,false);assert.equal(F.rows(f.state).find(r=>r.id===F.T).bytes,undefined);
 assert.ok(Object.hasOwn(F.rows(f.state).find(r=>r.id===F.T),'bytes'));
 const grant=F.rows(f.state).find(r=>r.id===F.R);assert.equal(grant.data.payloadBytesVerified,false);
 assert.equal(grant.data.payloadRepresentation,'LEGACY_UNDEFINED');assert.equal(await F.codec.hash(f.state),before);assert.equal(f.calls.writes,0);
});

test('each of13 current runtime file substitutions fails the unchanged real cohort verifier',async()=>{
 const initial=await F.fixture();assert.equal(initial.rt.files.size,13);
 for(const name of initial.rt.files.keys()){
  const f=await F.fixture();f.rt.files.set(name,Buffer.concat([f.rt.files.get(name),Buffer.from('\n/* independent tamper */')]));
  await assert.rejects(f.machine.cohort(),/MACHINE_COHORT_HOLD/);assert.equal((await f.core.classify(f.state)).hold,true);assert.equal(f.calls.writes,0);
 }
});

test('unknown re-signed historical generations and stale signed challenge bindings remain held',async()=>{
 for(const target of ['machine','retirement'])for(const change of ['candidate','challenge','signature']){
  const f=await F.fixture();
  if(change==='signature')F.rows(f.state).find(r=>r.id===(target==='machine'?F.M:F.R)).mac='0'.repeat(64);
  else f[target==='machine'?'changeMachine':'changeRetirement'](d=>change==='candidate'?{...d,candidateSHA:'e'.repeat(64)}:{...d,initialChallenge:{...d.initialChallenge,nonce:'cccccccc-cccc-4ccc-8ccc-cccccccccccc'}});
  assert.equal((await f.core.classify(f.state)).hold,true,target+' '+change);assert.equal(f.calls.writes,0);
 }
});

test('historical pending/requesting/finalizing states cannot resume or pass the new-work gate',async()=>{
 for(const target of ['machine','retirement'])for(const state of ['pending','requesting','finalizing']){
  const f=await F.fixture({retired:target==='retirement'});f[target==='machine'?'changeMachine':'changeRetirement'](d=>({...d,state}));
  assert.equal((await f.core.classify(f.state)).hold,true);let entered=false;
  await assert.rejects(f.core.gate('review',()=>{entered=true;}),/REVIEW_RECOVERY_HOLD/);
  assert.equal(entered,false);assert.equal(f.calls.writes,0);
 }
});

test('retained original-row mutation and missing-payload misrepresentation cannot receive projection',async()=>{
 for(const variant of ['payload','undefined_claim']){
  const f=await F.fixture({legacyUndefined:variant==='undefined_claim'});
  if(variant==='payload')F.rows(f.state).find(r=>r.id===F.T).bytes[0]^=1;
  else f.changeRetirement(d=>({...d,payloadBytesVerified:true,payloadRepresentation:'VERIFIED_BYTES',ownerAcknowledgedMissingPayload:false}));
  assert.equal((await f.core.classify(f.state)).hold,true);assert.equal(f.calls.writes,0);
 }
});

test('cohort wrong inventory or failed-then-retry never skips the raw thirteen checks',async()=>{
 for(const variant of ['extra','missing']){
  const f=await F.fixture(),m=JSON.parse(f.rt.regenerated);
  if(variant==='extra')m.extensionFiles['foreign.js']='0'.repeat(64);else delete m.extensionFiles['direct-popup.js'];
  f.setRaw(JSON.stringify(m));await assert.rejects(f.machine.cohort(),/MACHINE_COHORT_HOLD/);
  f.setRaw(f.rt.regenerated);const count=f.calls.fetch.length;
  assert.equal((await f.machine.cohort()).sha,F.digest(f.rt.regenerated));assert.equal(f.calls.fetch.length-count,14);assert.equal(f.calls.writes,0);
 }
});

/* Tests execute only on an owned loopback origin and guarded fresh clone DB names. */
async function runArchiveTests(rawBackup,controllerSource){
 const codec=createP031StateCodec(),p=createP031ArchivePrototype(codec),tests=[];
 const sealed=await p.seal(rawBackup),original=codec.decode(sealed.dbGraph);
 const newName=()=> 'p031-archive-prototype-'+crypto.randomUUID();
 const hash=codec.hash;
 const assert=(condition,code)=>{if(!condition)throw Error('TEST_ASSERT_'+code);};
 const reject=async(fn,code)=>{let got;try{await fn();}catch(e){got=e.message;}assert(got===code,'expected_'+code+'_got_'+got);};
 const fresh=async seal=>{const name=newName(),seeded=await p.seed(name,seal);let status=seeded.status;const leaseId=crypto.randomUUID();return {name,seal,get status(){return status;},set status(value){status=value;},guards:{leaseId,statusReader:async()=>status,guard:async()=>({scope:'ISOLATED_CLONE',leaseId,observedAt:Date.now(),bridgeBusy:false,activeTransfers:0,inflightReceipts:0})}};};
 const mutate=async(name,fn)=>{assert(/^p031-archive-prototype-[a-f0-9-]{36}$/.test(name),'scope');const db=await new Promise((res,rej)=>{const r=indexedDB.open(name,1);r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);});try{await new Promise((res,rej)=>{const tx=db.transaction(['chunks','sessions'],'readwrite');fn(tx);tx.oncomplete=res;tx.onabort=tx.onerror=()=>rej(Error('TEST_MUTATION_FAILED'));});}finally{db.close();}};
 const archived=async fixture=>{const f=await fresh(fixture||sealed),a=await p.archive(f.name,f.seal,f.guards);assert(a.status==='COMMITTED_CLONE_ONLY'&&a.committed,'archive_committed');return {...f,guards:f.guards,get status(){return f.status;},set status(value){f.status=value;},receipt:a.result.receipt,pin:a.result.receiptPin};};
 // Actual sealed original is decoded, restored into schema1 clone, reopened, archived and reverse-CAS restored.
 const f=await archived();const after=await p.read(f.name),policy=await p.policy(after,f.receipt,f.pin);
 assert(policy.validArchive&&!policy.busy,'proposed_nonblocking');assert(policy.gcIds.length===0&&policy.retainedIds.length===2,'archive_and_audit_retained');
 const actualRow=after.stores.find(s=>s.name==='sessions').values.find(r=>r.id===p.TARGET.id);
 assert(actualRow.classification==='UNRESOLVED_HISTORICAL_IMPORT'&&actualRow.phase==='archived_unresolved','not_fake_terminal');
 assert(after.version===1&&after.stores.length===2,'same_schema_no_migration');
 for(const verb of ['confirm','chunk','cancel','replay','create'])assert(!await p.allowOldOperation(after,verb,p.TARGET.id),'old_'+verb+'_denied');
 const restore=await p.restore(f.name,sealed,f.receipt,f.pin,f.guards),restored=await p.read(f.name);
 assert(restore.result.originalPhase==='unconfirmed'&&restore.result.retryAllowed===false,'restore_unconfirmed');
 assert(await hash(restored.stores.find(s=>s.name==='chunks'))===await hash(original.stores.find(s=>s.name==='chunks')),'chunks_exact_restore');
 assert(await hash(restored.stores.find(s=>s.name==='sessions').values.find(r=>r.id===p.TARGET.id))===sealed.rowSHA,'original_row_exact_restore');
 assert(restored.stores.find(s=>s.name==='sessions').values.filter(r=>r.phase==='p031_archive_audit').length===2,'append_restore_witness');
 assert(await hash(restored)!==sealed.dbSHA,'audit_intentionally_changes_whole_db');
 assert((await p.policy(restored,f.receipt,f.pin)).busy,'restored_blocks');
 for(const verb of ['confirm','chunk','cancel','replay','create'])assert(!await p.allowOldOperation(restored,verb,p.TARGET.id),'restored_old_'+verb+'_denied');
 tests.push('actual-sealed-whole-state-archive-CAS-and-reverse-row-chunks-restore-with-audit');
 tests.push('permanent-old-session-operation-and-ID-reuse-denial');
 // Current accepted payload still rejects the experimental unknown class; proposed wiring is not installed.
 const createController=(0,eval)(controllerSource+'\n;createP03ReviewController');const controller=createController({store:{all:async()=>after.stores.find(s=>s.name==='sessions').values},chrome:{runtime:{id:'isolated'}},bridge:{busy:()=>false}});
 assert(await controller.busy(),'production_unknown_phase_stays_blocking');tests.push('accepted-production-controller-unknown-archive-remains-blocking');
 // Forward whole DB CAS fails without changing the mutated state, even if the protected row stayed identical.
 for(const variant of ['row','chunk','foreign']){
  const q=await fresh(sealed);await mutate(q.name,tx=>{if(variant==='row'){const get=tx.objectStore('sessions').get(p.TARGET.id);get.onsuccess=()=>tx.objectStore('sessions').put({...get.result,expires:1});}else if(variant==='chunk')tx.objectStore('chunks').add({sessionId:p.TARGET.id,index:7,bytes:new Uint8Array([7,8,9])});else tx.objectStore('sessions').add({id:'foreign-original-drift',phase:'done'});});
  const before=await hash(await p.read(q.name));await reject(()=>p.archive(q.name,sealed,q.guards),'WHOLE_STATE_CAS_HOLD');assert(await hash(await p.read(q.name))===before,'forward_no_mutation_'+variant);
 }tests.push('forward-row-chunk-foreign-drift-aborts-atomic-no-mutation');
 // Missing or forged independent receipts cannot grant nonblocking status.
 const r=await archived();assert((await p.policy(await p.read(r.name),r.receipt,'0'.repeat(64))).busy,'forged_pin_blocks');
 await reject(()=>p.restore(r.name,sealed,{...r.receipt,afterDBSHA:'0'.repeat(64)},r.pin,r.guards),'RESTORE_EVIDENCE_PIN_HOLD');
 await mutate(r.name,tx=>{const get=tx.objectStore('sessions').get(p.TARGET.id);get.onsuccess=()=>tx.objectStore('sessions').put({...get.result,unresolved:false});});
 assert((await p.policy(await p.read(r.name),r.receipt,r.pin)).busy,'mutated_tombstone_blocks');
 await reject(()=>p.restore(r.name,sealed,r.receipt,r.pin,r.guards),'REVERSE_WHOLE_STATE_CAS_HOLD');
 const missing=await archived();await mutate(missing.name,tx=>tx.objectStore('sessions').delete(missing.receipt.archiveWitnessId));
 assert((await p.policy(await p.read(missing.name),missing.receipt,missing.pin)).busy,'missing_witness_blocks');tests.push('forged-receipt-pin-tombstone-mutation-missing-witness-block');
 // New work is admitted only by this prototype policy, retaining archive and witness; reverse cannot erase it.
 const n=await archived();await reject(()=>p.simulateNewWork(n.name,n.receipt,n.pin,{id:p.TARGET.id,phase:'arming',attempts:[]},n.guards),'PERMANENT_OLD_ID_REUSE_HOLD');
 const freshId='new-review-'+crypto.randomUUID();await p.simulateNewWork(n.name,n.receipt,n.pin,{id:freshId,phase:'arming',attempts:[]},n.guards);
 assert(await p.allowOldOperation(await p.read(n.name),'confirm',freshId),'fresh_work_not_denied_by_archive_witness');
 const newState=await p.read(n.name),newSHA=await hash(newState);assert(newState.stores.find(s=>s.name==='sessions').values.some(r=>r.id===n.receipt.archiveWitnessId),'old_witness_retained');
 await reject(()=>p.restore(n.name,sealed,n.receipt,n.pin,n.guards),'REVERSE_WHOLE_STATE_CAS_HOLD');assert(await hash(await p.read(n.name))===newSHA,'new_work_preserved');tests.push('new-work-retains-forensic-records-reverse-CAS-refuses');
 for(const variant of ['foreign','chunk']){const q=await archived();await mutate(q.name,tx=>{if(variant==='foreign')tx.objectStore('sessions').add({id:'unknown-post-archive',phase:'alien'});else tx.objectStore('chunks').add({sessionId:p.TARGET.id,index:33,bytes:new Uint8Array([1])});});const before=await hash(await p.read(q.name));await reject(()=>p.restore(q.name,sealed,q.receipt,q.pin,q.guards),'REVERSE_WHOLE_STATE_CAS_HOLD');assert(await hash(await p.read(q.name))===before,'reverse_no_mutation_'+variant);}tests.push('reverse-foreign-chunk-drift-refuses-preserving-current-state');
 for(const variant of ['orphan-chunk','foreign-session']){
  const q=await archived();await mutate(q.name,tx=>{if(variant==='orphan-chunk')tx.objectStore('chunks').add({sessionId:'orphan-session',index:5,bytes:new Uint8Array([4,5,6])});else tx.objectStore('sessions').add({id:'foreign-admission-drift',phase:'done'});});
  const before=await hash(await p.read(q.name));await reject(()=>p.simulateNewWork(q.name,q.receipt,q.pin,{id:'new-work-must-not-enter',phase:'arming',attempts:[]},q.guards),'NEW_WORK_WHOLE_STATE_CAS_HOLD');
  assert(await hash(await p.read(q.name))===before,'admission_preserves_'+variant);
 }tests.push('new-work-whole-database-CAS-refuses-orphan-chunk-and-foreign-session');
 const statusDrift=await archived();statusDrift.status={directStatus:{text:'new-status'}};const stable=await hash(await p.read(statusDrift.name));await reject(()=>p.restore(statusDrift.name,sealed,statusDrift.receipt,statusDrift.pin,statusDrift.guards),'STATUS_PRECONDITION_HOLD');assert(await hash(await p.read(statusDrift.name))===stable,'status_drift_no_write');
 const mid=await fresh(sealed);let calls=0;const changed={directStatus:{text:'concurrent-status'}};const midGuards={...mid.guards,statusReader:async()=>++calls>=3?changed:mid.status};await reject(()=>p.archive(mid.name,sealed,midGuards),'STATUS_PRECOMMIT_HOLD');assert(await hash(await p.read(mid.name))===sealed.dbSHA,'precommit_status_drift_aborts');
 const post=await fresh(sealed);let postCalls=0;const postGuards={...post.guards,statusReader:async()=>++postCalls>=4?changed:post.status};const postResult=await p.archive(post.name,sealed,postGuards);assert(postResult.status==='HOLD_POSTCOMMIT_STATUS_DRIFT'&&postResult.committed,'postcommit_drift_reported_not_hidden');
 assert((await p.policy(await p.read(post.name),postResult.result.receipt,postResult.result.receiptPin)).busy,'postcommit_hold_cannot_unlock');
 await reject(()=>p.simulateNewWork(post.name,postResult.result.receipt,postResult.result.receiptPin,{id:'must-not-start',phase:'arming',attempts:[]},post.guards),'ARCHIVE_POLICY_HOLD');
 tests.push('status-before-and-precommit-drift-refuse-postcommit-drift-holds-without-auto-restore');
 const idle=await fresh(sealed);await reject(()=>p.archive(idle.name,sealed,{...idle.guards,guard:async()=>({scope:'ISOLATED_CLONE',leaseId:idle.guards.leaseId,observedAt:Date.now()-6000,bridgeBusy:false,activeTransfers:0,inflightReceipts:0})}),'FRESH_IDLE_BOUNDARY_HOLD');
 await reject(()=>p.read('mesh-scout-review-v1'),'ISOLATED_CLONE_SCOPE_REQUIRED');tests.push('stale-idle-and-primary-name-hard-fences');
 // Synthetic richer typed/binary fixture tests serializer and reopen integrity without inventing original GLB.
 const synthetic=structuredClone(original),sr=synthetic.stores.find(s=>s.name==='sessions').values[0];sr.diagnosticBinary={undefinedValue:undefined,nullValue:null,buffer:new Uint8Array([1,2,3,4]).buffer,view:new Uint16Array([257,1025]),float:[-0,NaN,Infinity]};
 const sc=synthetic.stores.find(s=>s.name==='chunks');sc.keys.push([p.TARGET.id,0]);sc.values.push({sessionId:p.TARGET.id,index:0,bytes:new Uint8Array([11,22,33,44])});
 const syntheticRaw=JSON.stringify({format:'meshscout-p03-idb-backup/v1',dbGraph:await codec.encode(synthetic),sessionGraph:sealed.statusGraph,dbSHA:await hash(synthetic),protectedRowSHA:await hash(sr),statusSHA:sealed.statusSHA});
 const ss=await p.seal(syntheticRaw,{synthetic:true}),b=await archived(ss);await p.restore(b.name,ss,b.receipt,b.pin,b.guards);const br=await p.read(b.name);
 assert(await hash(br.stores.find(s=>s.name==='chunks'))===await hash(synthetic.stores.find(s=>s.name==='chunks')),'binary_chunks_restored_exact');
 assert(await hash(br.stores.find(s=>s.name==='sessions').values.find(r=>r.id===p.TARGET.id))===ss.rowSHA,'binary_row_restored_exact');tests.push('synthetic-binary-buffer-view-undefined-null-reopen-restore-exact');
 return {status:'PASS',scope:'ISOLATED_TRUE_CHROME_IDB_PROTOTYPE_ONLY',tests,original_dbSHA:sealed.dbSHA,original_rowSHA:sealed.rowSHA,backup_bodySHA:sealed.bodySHA,original_store_counts:original.stores.map(s=>({name:s.name,count:s.values.length})),actual_source_payload_recovered:false,experimental_archive_nonblocking:true,accepted_payload_unknown_archive_blocking:true,restored_original_phase:'unconfirmed',whole_DB_restore_claim:false,audit_rows_after_restore:2,status_atomicity:'NO_CROSS_API_ATOMIC_CAS; QUIESCENT_LEASE_REQUIRED; POSTCOMMIT_DRIFT_HOLD',live_archive_authorized:false};
}

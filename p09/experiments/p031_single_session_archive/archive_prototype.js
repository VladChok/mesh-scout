/* EXPERIMENTAL ISOLATED CLONES ONLY. No production installation or live DB entry point. */
'use strict';
function createP031ArchivePrototype(codec){
 const TARGET=Object.freeze({id:'fc90f416-1e6f-4eb9-a528-48b7774ccc6f',payloadSHA:'c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911',rowSHA:'9554f71e5dc9af39acaceee14c83767ec78d159511b7c33561e7c03e98baf645',dbSHA:'bed0b826278f80fb9399000cc7538514461546eeb8eda8d1f27360485bcae9de',bodySHA:'4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b'});
 const NAMES=['chunks','sessions'],PHASE='archived_unresolved',CLASS='UNRESOLVED_HISTORICAL_IMPORT',AUDIT='p031_archive_audit';
 const fail=code=>{throw Error(code);};
 const digest=async text=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),b=>b.toString(16).padStart(2,'0')).join('');
 const clone=v=>structuredClone(v);
 const named=name=>{if(!/^p031-archive-prototype-[a-f0-9-]{36}$/.test(name))fail('ISOLATED_CLONE_SCOPE_REQUIRED');};
 function shape(db){if(db.version!==1||JSON.stringify(db.stores.map(s=>s.name))!==JSON.stringify(NAMES))fail('SCHEMA_HOLD');for(const s of db.stores){if(s.autoIncrement||s.indexes.length||JSON.stringify(s.keyPath)!==JSON.stringify(s.name==='sessions'?'id':['sessionId','index'])||s.keys.length!==s.values.length)fail('SCHEMA_HOLD');}}
 function target(db){const rows=db.stores.find(s=>s.name==='sessions').values;return rows.find(r=>r.id===TARGET.id);}
 async function seal(raw,{synthetic=false}={}){
  const bodySHA=await digest(raw);if(!synthetic&&bodySHA!==TARGET.bodySHA)fail('BACKUP_BODY_PIN_HOLD');
  const backup=JSON.parse(raw);if(backup.format!=='meshscout-p03-idb-backup/v1')fail('BACKUP_FORMAT_HOLD');
  const db=codec.decode(backup.dbGraph),status=codec.decode(backup.sessionGraph);shape(db);const row=target(db);
  if(db.stores.find(s=>s.name==='sessions').values.length!==1||row?.phase!=='unconfirmed'||row.sha256!==TARGET.payloadSHA||JSON.stringify(row.attempts)!=='["clean"]')fail('SOLE_TARGET_HOLD');
  const dbSHA=await codec.hash(db),rowSHA=await codec.hash(row),statusSHA=await codec.hash(status);
  if(dbSHA!==backup.dbSHA||rowSHA!==backup.protectedRowSHA||statusSHA!==backup.statusSHA)fail('BACKUP_INTERNAL_HASH_HOLD');
  if(!synthetic&&(dbSHA!==TARGET.dbSHA||rowSHA!==TARGET.rowSHA))fail('EXACT_TARGET_PIN_HOLD');
  return Object.freeze({raw,bodySHA,dbSHA,rowSHA,statusSHA,synthetic,dbGraph:backup.dbGraph,statusGraph:backup.sessionGraph});
 }
 function snapshot(tx,version){return new Promise((resolve,reject)=>{
  const stores=[];let outstanding=NAMES.length*2;
  const done=()=>{if(!--outstanding)resolve({version,stores});};
  for(const name of NAMES){const s=tx.objectStore(name),item={name,keyPath:s.keyPath,autoIncrement:s.autoIncrement,indexes:Array.from(s.indexNames).map(n=>{const i=s.index(n);return {name:n,keyPath:i.keyPath,unique:i.unique,multiEntry:i.multiEntry};}),keys:null,values:null};stores.push(item);
   const k=s.getAllKeys(),v=s.getAll();k.onsuccess=()=>{item.keys=k.result;done();};v.onsuccess=()=>{item.values=v.result;done();};k.onerror=v.onerror=()=>reject(Error('SNAPSHOT_HOLD'));
  }
 });}
 async function open(name){named(name);return new Promise((resolve,reject)=>{const r=indexedDB.open(name,1);r.onupgradeneeded=()=>{r.transaction.abort();reject(Error('EXISTING_CLONE_REQUIRED'));};r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(Error('CLONE_OPEN_HOLD'));});}
 async function read(name){const db=await open(name);try{return await new Promise((resolve,reject)=>{const tx=db.transaction(NAMES,'readonly');let data;snapshot(tx,db.version).then(v=>data=v).catch(reject);tx.oncomplete=()=>resolve(data);tx.onabort=tx.onerror=()=>reject(Error('READ_HOLD'));});}finally{db.close();}}
 async function seed(name,sealed){named(name);if((await indexedDB.databases()).some(x=>x.name===name))fail('FRESH_CLONE_REQUIRED');const data=codec.decode(sealed.dbGraph);shape(data);
  const db=await new Promise((resolve,reject)=>{const r=indexedDB.open(name,1);r.onupgradeneeded=()=>{for(const s of data.stores)r.result.createObjectStore(s.name,{keyPath:s.keyPath,autoIncrement:false});};r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(Error('SEED_HOLD'));});
  try{await new Promise((resolve,reject)=>{const tx=db.transaction(NAMES,'readwrite');for(const s of data.stores)for(const row of s.values)tx.objectStore(s.name).add(row);tx.oncomplete=resolve;tx.onabort=tx.onerror=()=>reject(Error('SEED_HOLD'));});}finally{db.close();}
  const reopened=await read(name);if(await codec.hash(reopened)!==sealed.dbSHA)fail('SEED_REOPEN_HASH_HOLD');return {dbSHA:sealed.dbSHA,status:codec.decode(sealed.statusGraph)};
 }
 async function boundary(guard,leaseId){const b=await guard();if(b?.scope!=='ISOLATED_CLONE'||b.leaseId!==leaseId||typeof leaseId!=='string'||leaseId.length<16||!Number.isSafeInteger(b.observedAt)||Math.abs(Date.now()-b.observedAt)>5000||b.bridgeBusy!==false||b.activeTransfers!==0||b.inflightReceipts!==0)fail('FRESH_IDLE_BOUNDARY_HOLD');}
 // Keep pending IDB requests while bounded hashing runs, retaining the same exclusive transaction.
 async function transaction(name,{statusReader,statusSHA,guard,leaseId},mutator){
  await boundary(guard,leaseId);if(await codec.hash(await statusReader())!==statusSHA)fail('STATUS_PRECONDITION_HOLD');
  const db=await open(name);let committed=false,result;
  try{
   result=await new Promise((resolve,reject)=>{
    const tx=db.transaction(NAMES,'readwrite');let running=true,problem,result;const work=[];
    const activeTask=fn=>new Promise((resolve,reject)=>work.push(()=>{try{resolve(fn());}catch(e){reject(e);}}));
    const timeout=setTimeout(()=>{problem=Error('BOUNDED_TRANSACTION_TIMEOUT');try{tx.abort();}catch{}},15000);
    const keepAlive=()=>{if(!running)return;try{const r=tx.objectStore('sessions').count();r.onsuccess=()=>{while(work.length)work.shift()();keepAlive();};r.onerror=()=>{};}catch{}};keepAlive();
    tx.oncomplete=()=>{clearTimeout(timeout);committed=true;resolve(result);};tx.onabort=tx.onerror=()=>{clearTimeout(timeout);running=false;reject(problem||Error('ATOMIC_ABORT_HOLD'));};
    void(async()=>{try{
     const before=await activeTask(()=>snapshot(tx,db.version));shape(before);
     if(await codec.hash(await statusReader())!==statusSHA)fail('STATUS_INSIDE_TRANSACTION_HOLD');await boundary(guard,leaseId);
     result=await mutator(tx,before,activeTask);
     if(await codec.hash(await statusReader())!==statusSHA)fail('STATUS_PRECOMMIT_HOLD');await boundary(guard,leaseId);
     running=false;
    }catch(e){problem=e;running=false;try{tx.abort();}catch{}}})();
   });
  }finally{db.close();}
  if(await codec.hash(await statusReader())!==statusSHA)return {status:'HOLD_POSTCOMMIT_STATUS_DRIFT',committed,result};
  try{await boundary(guard,leaseId);}catch{return {status:'HOLD_POSTCOMMIT_IDLE_DRIFT',committed,result};}
  return {status:'COMMITTED_CLONE_ONLY',committed,result};
 }
 function auditId(op,step){return TARGET.id+'~audit~'+op+'~'+step;}
 async function archive(name,sealed,guards){
  // Reauthenticate complete independently sealed original on every operation.
  const authentic=await seal(sealed.raw,{synthetic:sealed.synthetic});if(authentic.bodySHA!==sealed.bodySHA)fail('SEALED_BACKUP_CHANGED');
  const op=crypto.randomUUID();
  const tombstone={id:TARGET.id,phase:PHASE,classification:CLASS,archiveVersion:1,archiveOperationId:op,backupBodySHA:sealed.bodySHA,originalDbSHA:sealed.dbSHA,originalRowSHA:sealed.rowSHA,originalStatusSHA:sealed.statusSHA,payloadSHA:TARGET.payloadSHA,unresolved:true,permanentNoRetry:true};
  const witness={id:auditId(op,'archive'),phase:AUDIT,classification:CLASS,archiveOperationId:op,event:'ARCHIVE_UNRESOLVED',sessionId:TARGET.id,backupBodySHA:sealed.bodySHA,originalRowSHA:sealed.rowSHA};
  const outcome=await transaction(name,{...guards,statusSHA:sealed.statusSHA},async(tx,before,activeTask)=>{
   if(await codec.hash(before)!==sealed.dbSHA||await codec.hash(target(before))!==sealed.rowSHA)fail('WHOLE_STATE_CAS_HOLD');
   await activeTask(()=>{tx.objectStore('sessions').put(tombstone);tx.objectStore('sessions').add(witness);});
   const after=await activeTask(()=>snapshot(tx,1));const receipt={boundaryVerified:false,format:'p031-clone-archive-receipt/v1',sessionId:TARGET.id,operationId:op,backupBodySHA:sealed.bodySHA,beforeDBSHA:sealed.dbSHA,afterDBSHA:await codec.hash(after),originalRowSHA:sealed.rowSHA,statusSHA:sealed.statusSHA,tombstoneSHA:await codec.hash(tombstone),archiveWitnessId:witness.id,archiveWitnessSHA:await codec.hash(witness)};
   return {receipt,receiptPin:await codec.hash(receipt)};
  });
  if(outcome.status==='COMMITTED_CLONE_ONLY'){outcome.result.receipt.boundaryVerified=true;outcome.result.receiptPin=await codec.hash(outcome.result.receipt);}
  return outcome;
 }
 async function policy(db,receipt,pin){
  let valid=false;
  try{const rows=db.stores.find(s=>s.name==='sessions').values;const tomb=target(db),witness=rows.find(r=>r.id===receipt.archiveWitnessId);
   valid=receipt.boundaryVerified===true&&receipt.format==='p031-clone-archive-receipt/v1'&&receipt.sessionId===TARGET.id&&await codec.hash(receipt)===pin&&tomb?.phase===PHASE&&tomb.classification===CLASS&&tomb.archiveOperationId===receipt.operationId&&await codec.hash(tomb)===receipt.tombstoneSHA&&witness?.event==='ARCHIVE_UNRESOLVED'&&witness.sessionId===TARGET.id&&await codec.hash(witness)===receipt.archiveWitnessSHA;
  }catch{}
  const rows=db.stores.find(s=>s.name==='sessions').values,retained=rows.filter(r=>r.id===TARGET.id||r.phase===AUDIT||r.phase===PHASE).map(r=>r.id);
  const blocking=rows.some(r=>valid&&(r.id===TARGET.id||r.id===receipt.archiveWitnessId)?false:!['done','cancelled','expired'].includes(r.phase));
  return {validArchive:valid,busy:!valid||blocking,retainedIds:retained,gcIds:rows.filter(r=>!retained.includes(r.id)&&['done','cancelled','expired'].includes(r.phase)).map(r=>r.id)};
 }
 async function allowOldOperation(db,verb,id){if(id===TARGET.id)return false;return !db.stores.find(s=>s.name==='sessions').values.some(r=>r.sessionId===id&&r.phase===AUDIT&&['ARCHIVE_UNRESOLVED','RESTORE_UNCONFIRMED'].includes(r.event));}
 async function simulateNewWork(name,receipt,pin,row,guards){
  if(row.id===TARGET.id)fail('PERMANENT_OLD_ID_REUSE_HOLD');
  return transaction(name,{...guards,statusSHA:receipt.statusSHA},async(tx,before,activeTask)=>{
   if(await codec.hash(before)!==receipt.afterDBSHA)fail('NEW_WORK_WHOLE_STATE_CAS_HOLD');
   if(!(await policy(before,receipt,pin)).validArchive|| (await policy(before,receipt,pin)).busy)fail('ARCHIVE_POLICY_HOLD');
   if(row.phase!=='arming'||!Array.isArray(row.attempts)||row.attempts.length)fail('NEW_WORK_SHAPE_HOLD');
   const witness={id:auditId(receipt.operationId,'new-work-'+crypto.randomUUID()),phase:AUDIT,event:'NEW_WORK_SINCE_ARCHIVE',sessionId:row.id,archiveOperationId:receipt.operationId};await activeTask(()=>{tx.objectStore('sessions').add(row);tx.objectStore('sessions').add(witness);});
   return {afterDBSHA:await codec.hash(await activeTask(()=>snapshot(tx,1)))};
  });
 }
 async function restore(name,sealed,receipt,pin,guards){
  const authentic=await seal(sealed.raw,{synthetic:sealed.synthetic});if(authentic.bodySHA!==receipt.backupBodySHA||await codec.hash(receipt)!==pin)fail('RESTORE_EVIDENCE_PIN_HOLD');
  return transaction(name,{...guards,statusSHA:receipt.statusSHA},async(tx,before,activeTask)=>{
   if(await codec.hash(before)!==receipt.afterDBSHA||!(await policy(before,receipt,pin)).validArchive)fail('REVERSE_WHOLE_STATE_CAS_HOLD');
   const original=target(codec.decode(sealed.dbGraph));if(await codec.hash(original)!==receipt.originalRowSHA||original.phase!=='unconfirmed')fail('ORIGINAL_RESTORE_HOLD');
   const witness={id:auditId(receipt.operationId,'restore'),phase:AUDIT,classification:CLASS,archiveOperationId:receipt.operationId,event:'RESTORE_UNCONFIRMED',sessionId:TARGET.id,previousReceiptPin:pin,restoredRowSHA:sealed.rowSHA};await activeTask(()=>{tx.objectStore('sessions').put(original);tx.objectStore('sessions').add(witness);});
   const after=await activeTask(()=>snapshot(tx,1));if(await codec.hash(target(after))!==sealed.rowSHA)fail('RESTORED_ROW_HASH_HOLD');
   return {restoredRowSHA:sealed.rowSHA,afterDBSHA:await codec.hash(after),restoreWitnessSHA:await codec.hash(witness),originalPhase:'unconfirmed',retryAllowed:false};
  });
 }
 return {TARGET,seal,seed,read,archive,restore,policy,simulateNewWork,allowOldOperation,digest};
}
if(typeof module!=='undefined')module.exports={createP031ArchivePrototype};
else globalThis.createP031ArchivePrototype=createP031ArchivePrototype;


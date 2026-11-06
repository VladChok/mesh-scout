/* Extension-origin IndexedDB only: staged GLB never enters storage.session or MAIN. */
'use strict';
const P03ReviewStore = (() => {
  const DB='mesh-scout-review-v1'; let opening,recoveryPolicy;
  const historicalId='fc90f416-1e6f-4eb9-a528-48b7774ccc6f';
  const retirementId='1b1555f2-95d5-4916-b56f-f2b1f83145bd';
  function open(){return opening??=(new Promise((resolve,reject)=>{
    const r=indexedDB.open(DB,1);
    r.onupgradeneeded=()=>{r.result.createObjectStore('sessions',{keyPath:'id'});r.result.createObjectStore('chunks',{keyPath:['sessionId','index']});};
    r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(Error('REVIEW_STORAGE_HOLD'));
  }));}
  async function change(id,mutator){
    if(id===historicalId||id===retirementId||id===retirementId+'~retirement')throw Error('REVIEW_HISTORICAL_NO_RETRY');
    const db=await open();return new Promise((resolve,reject)=>{
      const tx=db.transaction(['sessions','chunks'],'readwrite'),s=tx.objectStore('sessions'),c=tx.objectStore('chunks');let result,problem;
      const r=s.get(id);r.onsuccess=()=>{try{result=mutator(r.result,s,c);}catch(e){problem=e;tx.abort();}};
      tx.oncomplete=()=>resolve(result);tx.onabort=tx.onerror=()=>reject(problem||Error('REVIEW_STORAGE_HOLD'));
    });
  }
  async function get(id){const db=await open();return new Promise((resolve,reject)=>{const r=db.transaction('sessions').objectStore('sessions').get(id);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(Error('REVIEW_STORAGE_HOLD'));});}
  async function all(){const db=await open();return new Promise((resolve,reject)=>{const r=db.transaction('sessions').objectStore('sessions').getAll();r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(Error('REVIEW_STORAGE_HOLD'));});}
  function clearChunks(c,id){c.delete(IDBKeyRange.bound([id,0],[id,Number.MAX_SAFE_INTEGER]));}
  async function create(row,now){
    if(row.id===historicalId||row.id===retirementId||row.id===retirementId+'~retirement')throw Error('REVIEW_HISTORICAL_NO_RETRY');
    if(recoveryPolicy)return atomic(async access=>{
      const verdict=await recoveryPolicy.classify(access.snapshot);if(verdict.hold)throw Error('REVIEW_RECOVERY_HOLD');
      const rows=access.snapshot.stores.find(s=>s.name==='sessions').values;
      for(const old of rows)if(!verdict.retained.has(old.id)&&(!['arming','capturing','transferring','assembling','staged','held','importing','cancelling','unconfirmed','done','cancelled','expired'].includes(old.phase)||['importing','cancelling','unconfirmed'].includes(old.phase)||old.expires>now&&!['done','cancelled','expired'].includes(old.phase)))throw Error('REVIEW_BUSY');
      await recoveryPolicy.recordNewWork(access,row.id);
      await access.write((sessions,chunks)=>{for(const old of rows)if(!verdict.retained.has(old.id)){sessions.delete(old.id);clearChunks(chunks,old.id);}sessions.add(row);});
    });
    const db=await open();return new Promise((resolve,reject)=>{
      const tx=db.transaction(['sessions','chunks'],'readwrite'),s=tx.objectStore('sessions'),c=tx.objectStore('chunks');let problem;
      s.getAll().onsuccess=e=>{try{
        for(const old of e.target.result){
          if(!['arming','capturing','transferring','assembling','staged','held','importing','cancelling','unconfirmed','done','cancelled','expired'].includes(old.phase)||['importing','cancelling','unconfirmed'].includes(old.phase)||old.expires>now&&!['done','cancelled','expired'].includes(old.phase))throw Error('REVIEW_BUSY');
          s.delete(old.id);clearChunks(c,old.id);
        }s.add(row);
      }catch(e){problem=e;tx.abort();}};
      tx.oncomplete=()=>resolve(row);tx.onabort=tx.onerror=()=>reject(problem||Error('REVIEW_STORAGE_HOLD'));
    });
  }
  async function parts(id){const db=await open();return new Promise((resolve,reject)=>{const r=db.transaction('chunks').objectStore('chunks').getAll(IDBKeyRange.bound([id,0],[id,Number.MAX_SAFE_INTEGER]));r.onsuccess=()=>resolve(r.result.map(x=>x.bytes));r.onerror=()=>reject(Error('REVIEW_STORAGE_HOLD'));});}
  function configureRecovery(policy){if(recoveryPolicy)throw Error('REVIEW_RECOVERY_CONFIG');recoveryPolicy=policy;}
  async function atomic(mutator){
    const db=await open();return new Promise((resolve,reject)=>{
      const tx=db.transaction(['chunks','sessions'],'readwrite'),queue=[];let keep=true,problem,result;
      const timer=setTimeout(()=>{problem=Error('REVIEW_RECOVERY_TRANSACTION_TIMEOUT');try{tx.abort();}catch{}},15000);
      const active=fn=>new Promise((res,rej)=>queue.push(()=>{try{res(fn());}catch(e){rej(e);}}));
      const pump=()=>{if(!keep)return;try{const r=tx.objectStore('sessions').count();r.onsuccess=()=>{while(queue.length)queue.shift()();pump();};}catch{}};pump();
      const snapshot=()=>new Promise((res,rej)=>{const stores=[];let left=4;for(const name of ['chunks','sessions']){const st=tx.objectStore(name),item={name,keyPath:st.keyPath,autoIncrement:st.autoIncrement,indexes:Array.from(st.indexNames).map(n=>{const i=st.index(n);return {name:n,keyPath:i.keyPath,unique:i.unique,multiEntry:i.multiEntry};}),keys:null,values:null};stores.push(item);const k=st.getAllKeys(),v=st.getAll();k.onsuccess=()=>{item.keys=k.result;if(!--left)res({version:db.version,stores});};v.onsuccess=()=>{item.values=v.result;if(!--left)res({version:db.version,stores});};k.onerror=v.onerror=()=>rej(Error('REVIEW_RECOVERY_STORAGE_HOLD'));}});
      tx.oncomplete=()=>{clearTimeout(timer);resolve(result);};tx.onabort=tx.onerror=()=>{keep=false;clearTimeout(timer);reject(problem||Error('REVIEW_RECOVERY_STORAGE_HOLD'));};
      void(async()=>{try{const state=await active(snapshot);result=await mutator({snapshot:state,write:fn=>active(()=>fn(tx.objectStore('sessions'),tx.objectStore('chunks'))),reread:()=>active(snapshot)});keep=false;}catch(e){problem=e;keep=false;try{tx.abort();}catch{}}})();
    });
  }
  async function snapshot(){return atomic(a=>a.snapshot);}
  return {get,all,create,change,parts,clearChunks,atomic,snapshot,configureRecovery};
})();

/* Extension-origin IndexedDB only: staged GLB never enters storage.session or MAIN. */
'use strict';
const P03ReviewStore = (() => {
  const DB='mesh-scout-review-v1'; let opening;
  function open(){return opening??=(new Promise((resolve,reject)=>{
    const r=indexedDB.open(DB,1);
    r.onupgradeneeded=()=>{r.result.createObjectStore('sessions',{keyPath:'id'});r.result.createObjectStore('chunks',{keyPath:['sessionId','index']});};
    r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(Error('REVIEW_STORAGE_HOLD'));
  }));}
  async function change(id,mutator){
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
  return {get,all,create,change,parts,clearChunks};
})();

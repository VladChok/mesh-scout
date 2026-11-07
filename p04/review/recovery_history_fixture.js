'use strict';
// Synthetic HMAC history only. The original prepared-backup verifier is an
// explicitly asserted seam: no private backup, owner DB, Chrome or HTTP access.
const fs=require('node:fs'),path=require('node:path'),nc=require('node:crypto'),assert=require('node:assert/strict');
Object.defineProperty(globalThis,'crypto',{value:nc.webcrypto,configurable:true});
const REPO=path.resolve(__dirname,'../..'),PKG=path.resolve(REPO,'../primary-ready-v4');
const EXPLICIT=!!process.env.P04_REVIEW_EXTENSION_ROOT||process.argv.includes('--installed');
const E=process.env.P04_REVIEW_EXTENSION_ROOT||(process.argv.includes('--installed')?JSON.parse(fs.readFileSync(path.join(PKG,'deployment.json'))).roots.extension:path.join(REPO,'p09/candidates/p033-image16/integration/extension'));
globalThis.createP031StateCodec=require(path.join(E,'recovery-codec.js')).createP031StateCodec;
const {createP031Recovery,p031RecoveryCanonical}=require(path.join(E,'recovery-core.js'));
globalThis.p031RecoveryCanonical=p031RecoveryCanonical;
const {createP032MachineRecovery}=require(path.join(E,'recovery-machine.js'));
const {createP033ReviewRetirement}=require(path.join(E,'review-retirement.js'));
const codec=createP031StateCodec(),canonical=p031RecoveryCanonical,digest=b=>nc.createHash('sha256').update(b).digest('hex');
const KEY='independent-p04-synthetic-key-000000000000000000000',ID='a'.repeat(32),NOW=1794000000000;
const TARGET='fc90f416-1e6f-4eb9-a528-48b7774ccc6f',PRE=TARGET+'~recovery~',M=PRE+'machine',C=PRE+'control',EV=PRE+'evidence',A=PRE+'archive';
const T='1b1555f2-95d5-4916-b56f-f2b1f83145bd',J='f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235',R=T+'~retirement';
const UUID='12345678-1234-4234-8234-123456789abc',NEXT='87654321-1234-4234-9234-123456789abc';
const rows=s=>s.stores.find(v=>v.name==='sessions').values;
function snapshot(values){values=[...values].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);return {version:1,stores:[{name:'chunks',keyPath:['sessionId','index'],autoIncrement:false,indexes:[],keys:[],values:[]},{name:'sessions',keyPath:'id',autoIncrement:false,indexes:[],keys:values.map(v=>v.id),values}]};}
const mac=(domain,v,key=KEY)=>nc.createHmac('sha256',key).update(domain+'\n'+canonical(v)).digest('hex');
function sign(id,kind,data,phase='recovery_meta',domain='mesh-scout-recovery-record/v1'){const body={id,kind,data,phase};return {...body,mac:mac(domain,body)};}
function replace(s,row){const v=rows(s).map(x=>x.id===row.id?row:x);s.stores=snapshot(v).stores;}
function historical(file,name){const text=fs.readFileSync(path.join(E,file),'utf8');const raw=JSON.parse(text.match(new RegExp('const '+name+'Text=("(?:\\\\.|[^"\\\\])*");'))[1]);return {sha:digest(raw),receiverPins:JSON.parse(raw).receiverFiles};}
function witness(c){const payload={...c,format:'mesh-scout-machine-idle/v1',observedAt:c.created+(c.phase==='initial'?1:2),pid:42,processCreated:'134067744000000000',listenerOwnerPid:42,port:17556,origin:'chrome-extension://'+ID,instance:UUID,generation:1,activityEpoch:0,uploads:0,queue:0,ready:0,activeJobs:0,busy:false,pending:false,timer:true,threadAlive:true};return {payload,mac:mac('mesh-scout-machine-idle/v1',payload)};}
function runtime(){
 const original=fs.readFileSync(path.join(E,'recovery-machine-cohort.json'),'utf8'),data=JSON.parse(original),files=new Map(Object.keys(data.extensionFiles).map(n=>[n,fs.readFileSync(path.join(E,n))]));
 if(!EXPLICIT){
  // Reproduce the original overlay defect without an owner installation or
  // private stage. Both accepted IMAGE16 source and P04 insertion are pinned.
  assert.equal(digest(original),'6da74d7940d496b82ed70494c120c435332a75a223f339323978778a83510d3c');
  let bg=files.get('background.js').toString('utf8');assert.equal(digest(bg),data.extensionFiles['background.js']);
  const anchor='  if (sender.id!==chrome.runtime.id) return false;';assert.equal(bg.split(anchor).length,2);
  bg=bg.replace(anchor,anchor+"\n  if(String(message?.type).startsWith('P04_FORGE_')){void P04Forge.handle(message,sender).then(sendResponse);return true;}")+"\nimportScripts('forge-controller.js','forge-background.js');\n";
  assert.equal(digest(bg),'7d51c474e41620d2c1c57f64003bab516fa2b95fe76759bca9541ded212703e3');files.set('background.js',Buffer.from(bg));
 }
 const fixed={...data,extensionFiles:Object.fromEntries([...files].map(([n,b])=>[n,digest(b)]))};return {original,data,files,regenerated:JSON.stringify(fixed,null,2)+'\n'};
}
async function fixture({repair=true,retired=true,legacyUndefined=false}={}){
 const rt=runtime(),calls={writes:0,http:0,fetch:[],preparedVerification:0};let raw=repair?rt.regenerated:rt.original,status={};
 const h=historical('recovery-machine.js','historicalActive'),rh=historical('review-retirement.js','historicalRetirement');
 assert.equal(h.sha,'330c0d9968f0bd24f6522d65f14f064598c3c9a1736b4a2c64c6bfd3386090ad');assert.equal(rh.sha,'8f37a8ff6851a9491eedb8f495d22718bfaaa53ab7a75d004d5041e019ffb72f');
 const original={id:TARGET,phase:'unconfirmed',sha256:'4'.repeat(64),attempts:['clean']};
 const P={id:TARGET,payload:original.sha256,row:await codec.hash(original),db:await codec.hash(snapshot([original])),backup:digest('INDEPENDENT_SYNTHETIC_BACKUP'),cohort:'5'.repeat(64)};
 const statusSHA=await codec.hash(status),control=sign(C,'control',{state:'prepared',operation:UUID,currentStatusSHA:statusSHA,hasWork:false,backupSHA:P.backup}),evidence=sign(EV,'evidence',{raw:'synthetic prepared proof; not owner data'});
 const prepared=snapshot([original,control,evidence]),preparedSHA=await codec.hash(prepared);
 const d={state:'active',attemptId:NEXT,operation:UUID,sessionId:TARGET,payloadSHA:P.payload,backupSHA:P.backup,candidateSHA:h.sha,created:NOW-1000,preparedDBSHA:preparedSHA,preparedGraph:await codec.encode(prepared),originalControlSHA:await codec.hash(control),currentStatusSHA:statusSHA,statusOwnProperty:false,ownerQuiescenceAcknowledged:true,hasWork:true,workIds:[T],workEpoch:1,completedAt:NOW-997};
 const mc=phase=>({format:'mesh-scout-machine-idle-challenge/v1',requestId:phase==='initial'?UUID:NEXT,nonce:phase==='initial'?NEXT:UUID,attemptId:d.attemptId,operation:d.operation,phase,sessionId:TARGET,payloadSHA:P.payload,rowSHA:P.row,dbSHA:P.db,backupSHA:P.backup,preparedDBSHA:d.preparedDBSHA,originalControlSHA:d.originalControlSHA,candidateSHA:h.sha,currentStatusSHA:statusSHA,statusOwnProperty:false,receiverPins:h.receiverPins,created:d.created,expires:d.created+15000});
 d.initialChallenge=mc('initial');d.finalChallenge=mc('final');d.initialWitness=witness(d.initialChallenge);d.finalWitness=witness(d.finalChallenge);
 const tomb=sign(TARGET,'tombstone',{operation:UUID,reason:'UNRESOLVED_HISTORICAL_IMPORT',rowSHA:P.row,payloadSHA:P.payload,backupSHA:P.backup,permanentNoRetry:true},'archived_unresolved');
 const archive=sign(A,'archive',{operation:UUID,tombSHA:await codec.hash(tomb),originalControlSHA:d.originalControlSHA,attemptId:d.attemptId});
 d.forensicSHA=await codec.hash(snapshot([control,evidence,tomb,archive]));const machineRow=sign(M,'machine_attempt',d);
 const bytes=Uint8Array.from([3,1,4,1,5]),target={id:T,phase:'unconfirmed',receiverJobId:J,attempts:['clean'],expires:Number.MAX_SAFE_INTEGER,bytes:legacyUndefined?undefined:bytes,sha256:digest(bytes),size:bytes.length,code:'REVIEW_IMPORT_UNCONFIRMED'};
 const before=snapshot([control,evidence,tomb,archive,machineRow,target]);
 const rd={state:'active',target:T,jobId:J,reason:'OWNER_CLOSED_UNCONFIRMED',permanentNoRetry:true,ownerConfirmed:true,ownerQuiescenceAcknowledged:true,hasWork:false,attemptId:UUID,operation:NEXT,created:NOW-1000,candidateSHA:rh.sha,rowSHA:await codec.hash(target),payloadSHA:target.sha256,beforeDBSHA:await codec.hash(before),machineSHA:await codec.hash(machineRow),statusSHA,statusOwn:false,payloadRepresentation:legacyUndefined?'LEGACY_UNDEFINED':'VERIFIED_BYTES',payloadHashSource:legacyUndefined?'DECLARED_ROW_METADATA':'RECOMPUTED_FROM_RETAINED_BYTES',payloadBytesVerified:!legacyUndefined,ownerAcknowledgedMissingPayload:legacyUndefined,completedAt:NOW-997};
 const rc=phase=>({format:'mesh-scout-review-retirement-idle-challenge/v1',requestId:phase==='initial'?UUID:NEXT,nonce:phase==='initial'?NEXT:UUID,attemptId:rd.attemptId,operation:rd.operation,phase,sessionId:T,jobId:J,payloadSHA:rd.payloadSHA,rowSHA:rd.rowSHA,dbSHA:rd.beforeDBSHA,backupSHA:rd.rowSHA,preparedDBSHA:rd.beforeDBSHA,originalControlSHA:rd.machineSHA,candidateSHA:rh.sha,currentStatusSHA:statusSHA,statusOwnProperty:false,receiverPins:rh.receiverPins,created:rd.created,expires:rd.created+15000});
 rd.initialChallenge=rc('initial');rd.finalChallenge=rc('final');rd.initialWitness=witness(rd.initialChallenge);rd.finalWitness=witness(rd.finalChallenge);
 const state=snapshot([...rows(before),...(retired?[sign(R,'review_retirement',rd,'recovery_meta','mesh-scout-review-retirement/v1')]:[])]);
 const store={configureRecovery(){},snapshot:async()=>structuredClone(state),get:async id=>rows(state).find(v=>v.id===id),atomic:async()=>{calls.writes++;throw Error('NO_WRITES_PERMITTED');}};
 const chrome={runtime:{id:ID,getURL:n=>'chrome-extension://'+ID+'/'+n,getContexts:async()=>[]},storage:{local:{get:async()=>({bridgeToken:KEY})},session:{get:async()=>structuredClone(status)}}};
 const fetcher=async url=>{assert.ok(url.startsWith('chrome-extension://'+ID+'/'),'NO_NETWORK_PERMITTED');calls.fetch.push(url.split('/').at(-1));const n=url.split('/').at(-1);return new Response(n==='recovery-machine-cohort.json'?raw:rt.files.get(n),{status:n==='recovery-machine-cohort.json'||rt.files.has(n)?200:404});};
 const core=createP031Recovery({store,chrome,bridge:{busy:()=>false},fetcher,clock:()=>NOW});
 const diagnostics={pins:P,verify:async(s,k,h)=>{calls.preparedVerification++;assert.equal(k,KEY);assert.equal(h,statusSHA);assert.equal(await codec.hash(s),preparedSHA);return {state:'prepared',integrity:'VERIFIED',hasNewWork:false};}};
 const machine=createP032MachineRecovery({store,diagnostics,recovery:core,chrome,fetcher,clock:()=>NOW});core.attachMachine(machine);
 const retirement=createP033ReviewRetirement({store,chrome,recovery:core,machine,fetcher,clock:()=>NOW});core.attachRetirement(retirement);
 return {rt,calls,state,core,machine,retirement,P,d,rd,changeMachine:fn=>replace(state,sign(M,'machine_attempt',fn(structuredClone(rows(state).find(v=>v.id===M).data)))),changeRetirement:fn=>replace(state,sign(R,'review_retirement',fn(structuredClone(rows(state).find(v=>v.id===R).data)),'recovery_meta','mesh-scout-review-retirement/v1')),setRaw:v=>{raw=v;},setStatus:v=>{status=v;}};
}
module.exports={fixture,runtime,rows,codec,digest,sign,replace,KEY,M,R,T,TARGET,E};

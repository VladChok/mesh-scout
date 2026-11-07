'use strict';
// Synthetic in-memory protocol fixtures only. No browser, private backup or HTTP.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
globalThis.createP031StateCodec=require('../../compat/deps/recovery-codec.js').createP031StateCodec;
globalThis.p031RecoveryCanonical=require('../../compat/deps/recovery-core.js').p031RecoveryCanonical;
const {createP032MachineRecovery}=require('../../compat/recovery-machine.js');
const {createP03ReviewController}=require('../../compat/deps/review-controller.js');
const codec=createP031StateCodec(),canonical=p031RecoveryCanonical;
const ID='phnlbpccdjaoiekeaideeabkmfjpmlmi',KEY='qa-generation-only-key-000000000000000000000000000',NOW=1794000000000;
const TARGET='fc90f416-1e6f-4eb9-a528-48b7774ccc6f',PREFIX=TARGET+'~recovery~',M=PREFIX+'machine',C=PREFIX+'control',E=PREFIX+'evidence',A=PREFIX+'archive';
const UUID='12345678-1234-4234-8234-123456789abc',NEXT='87654321-1234-4234-8234-123456789abc';
const OLD='330c0d9968f0bd24f6522d65f14f064598c3c9a1736b4a2c64c6bfd3386090ad';
const HISTORICAL_RAW=fs.readFileSync(path.join(__dirname,'../../compat/historical-cohort.fixture.json'),'utf8'),HISTORICAL=JSON.parse(HISTORICAL_RAW);
const REQUIRED=['background.js','recovery-core.js','recovery-codec.js','recovery-diagnostics.js','recovery-machine.js','recovery-ui.js','recovery.html','review-store.js','review-controller.js','review-retirement.js','direct-bridge.js','review-ui.js','direct-popup.js'];
const digest=value=>crypto.createHash('sha256').update(value).digest('hex');
const mac=(domain,value)=>crypto.createHmac('sha256',KEY).update(domain+'\n'+canonical(value)).digest('hex');
function signed(id,kind,data,phase='recovery_meta'){const body={id,phase,kind,data};return {...body,mac:mac('mesh-scout-recovery-record/v1',body)};}
function resign(record){const {mac:ignored,...body}=record;return {...body,mac:mac('mesh-scout-recovery-record/v1',body)};}
function snapshot(values){values=[...values].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);return {version:1,stores:[{name:'chunks',keyPath:['sessionId','index'],autoIncrement:false,indexes:[],keys:[],values:[]},{name:'sessions',keyPath:'id',autoIncrement:false,indexes:[],keys:values.map(v=>v.id),values}]};}
const rows=s=>s.stores[1].values;
function witness(challenge){const payload={...challenge,format:'mesh-scout-machine-idle/v1',observedAt:challenge.created+(challenge.phase==='initial'?1:2),pid:42,processCreated:'134067744000000000',listenerOwnerPid:42,port:17556,origin:'chrome-extension://'+ID,instance:UUID,generation:1,activityEpoch:0,uploads:0,queue:0,ready:0,activeJobs:0,busy:false,pending:false,timer:true,threadAlive:true};return {payload,mac:mac('mesh-scout-machine-idle/v1',payload)};}
async function fixture({sameGeneration=false,normalRow=false,pinsOverride}={}){
 const calls={writes:0,fetch:[],preparedVerification:0};
 const runtime=new Map(REQUIRED.map(n=>[n,Buffer.from('isolated runtime file '+n)]));
 runtime.set('recovery-machine.js',fs.readFileSync(path.join(__dirname,'../../compat/recovery-machine.js')));
 const manifest={format:'mesh-scout-machine-recovery-cohort/v1',extensionFiles:Object.fromEntries([...runtime].map(([n,b])=>[n,digest(b)])),receiverFiles:{'mesh_scout_maya.py':'1'.repeat(64),'mesh_scout_receiver.py':'2'.repeat(64),'mesh_scout_recovery.py':'3'.repeat(64)}};
 let manifestRaw=JSON.stringify(manifest),status={};
 const original={id:TARGET,phase:'unconfirmed',sha256:'4'.repeat(64),attempts:['clean']};
 const P={id:TARGET,payload:original.sha256,row:await codec.hash(original),db:await codec.hash(snapshot([original])),backup:digest('SYNTHETIC_BACKUP_NOT_OWNER_DATA'),cohort:'5'.repeat(64),...pinsOverride};
 const statusSHA=await codec.hash(status);
 const control=signed(C,'control',{state:'prepared',operation:UUID,currentStatusSHA:statusSHA,hasWork:false,backupSHA:P.backup});
 const evidence=signed(E,'evidence',{raw:'synthetic prepared graph; not a private original backup'});
 const prepared=snapshot([original,control,evidence]),preparedDBSHA=await codec.hash(prepared);
 const selected=sameGeneration?{sha:digest(manifestRaw),receiverPins:manifest.receiverFiles}:{sha:OLD,receiverPins:HISTORICAL.receiverFiles};
 const d={state:'active',attemptId:NEXT,operation:UUID,sessionId:P.id,payloadSHA:P.payload,backupSHA:P.backup,candidateSHA:selected.sha,created:NOW-1000,preparedDBSHA,preparedGraph:await codec.encode(prepared),originalControlSHA:await codec.hash(control),currentStatusSHA:statusSHA,statusOwnProperty:false,ownerQuiescenceAcknowledged:true,hasWork:normalRow,workIds:normalRow?[UUID]:[],workEpoch:normalRow?1:0,completedAt:NOW-997};
 function challenge(phase){return {format:'mesh-scout-machine-idle-challenge/v1',requestId:phase==='initial'?UUID:NEXT,nonce:phase==='initial'?NEXT:UUID,attemptId:d.attemptId,operation:d.operation,phase,sessionId:P.id,payloadSHA:P.payload,rowSHA:P.row,dbSHA:P.db,backupSHA:P.backup,preparedDBSHA:d.preparedDBSHA,originalControlSHA:d.originalControlSHA,candidateSHA:selected.sha,currentStatusSHA:d.currentStatusSHA,statusOwnProperty:d.statusOwnProperty,receiverPins:selected.receiverPins,created:d.created,expires:d.created+15000};}
 d.initialChallenge=challenge('initial');d.finalChallenge=challenge('final');d.initialWitness=witness(d.initialChallenge);d.finalWitness=witness(d.finalChallenge);
 const tomb=signed(TARGET,'tombstone',{operation:d.operation,reason:'UNRESOLVED_HISTORICAL_IMPORT',rowSHA:P.row,payloadSHA:P.payload,backupSHA:P.backup,permanentNoRetry:true},'archived_unresolved');
 const archive=signed(A,'archive',{operation:d.operation,reason:'UNRESOLVED_HISTORICAL_IMPORT',tombSHA:await codec.hash(tomb),beforeDBSHA:P.db,originalControlSHA:d.originalControlSHA,attemptId:d.attemptId,ownerQuiescenceAcknowledged:true,idleAttestationSHA:await codec.hash(d.initialWitness)});
 const preserved=[control,evidence,tomb,archive];d.forensicSHA=await codec.hash(snapshot(preserved));
 const normal={id:UUID,phase:'unconfirmed',attempts:['clean'],expires:Number.MAX_SAFE_INTEGER,code:'REVIEW_IMPORT_UNCONFIRMED'};
 const state=snapshot([...preserved,signed(M,'machine_attempt',d),...(normalRow?[normal]:[])]);
 const store={atomic:async()=>{calls.writes++;throw Error('NO_WRITES_PERMITTED');},all:async()=>rows(state),snapshot:async()=>state};
 const chrome={runtime:{id:ID,getURL:n=>'chrome-extension://'+ID+'/'+n},storage:{local:{get:async()=>({bridgeToken:KEY})},session:{get:async()=>status}}};
 // Explicit seam: the unchanged production prepared verifier is separately accepted.
 // This narrow suite checks that classify still invokes it with the original graph/key/status.
 const diagnostics={pins:P,verify:async(s,k,h)=>{calls.preparedVerification++;assert.equal(k,KEY);assert.equal(h,statusSHA);assert.equal(await codec.hash(s),preparedDBSHA);return {state:'prepared',integrity:'VERIFIED',hasNewWork:false};}};
 const fetcher=async url=>{calls.fetch.push(url);assert.ok(url.startsWith('chrome-extension://'+ID+'/'),'no witness/network request');const name=url.split('/').at(-1);if(name==='recovery-machine-cohort.json')return new Response(manifestRaw);return runtime.has(name)?new Response(runtime.get(name)):new Response('',{status:404});};
 const m=createP032MachineRecovery({store,chrome,diagnostics,recovery:{},fetcher,clock:()=>NOW});
 const getM=()=>rows(state).find(v=>v.id===M);
 function changeM(change){const old=getM(),updated=change(structuredClone(old));state.stores[1].values=rows(state).map(v=>v.id===M?resign(updated):v);}
 return {m,state,prepared,d,P,store,chrome,calls,runtime,manifest,getM,changeM,setStatus:v=>{status=v;},setManifest:v=>{manifestRaw=JSON.stringify(v);}};
}


module.exports={fixture,codec,snapshot,rows,signed,witness,KEY,NOW,ID,TARGET,M,C,E,A,UUID,NEXT};

/* Owner-confirmed closure of one pinned unconfirmed Review. Never resend or erase it. */
'use strict';
function createP033ReviewRetirement({store,chrome,recovery,machine,fetcher=(...args)=>fetch(...args),clock=()=>Date.now()}){
  const TARGET='1b1555f2-95d5-4916-b56f-f2b1f83145bd',JOB='f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235';
  const AUDIT=TARGET+'~retirement',codec=createP031StateCodec(),canonical=p031RecoveryCanonical;
  const hex=b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,'0')).join('');
  const fail=c=>{throw Error(c);},rows=s=>s.stores.find(v=>v.name==='sessions').values;
  const hashBytes=async b=>hex(await crypto.subtle.digest('SHA-256',b));
  let running=false,rememberedDrift;
  // Completed retirement history keeps its original authenticated cohort; no migration or pending resumption.
  const historicalRetirementSHA="8f37a8ff6851a9491eedb8f495d22718bfaaa53ab7a75d004d5041e019ffb72f";
  const historicalRetirementText="{\n  \"format\": \"mesh-scout-machine-recovery-cohort/v1\",\n  \"extensionFiles\": {\n    \"background.js\": \"d4b159871a80dd51ed1414b6ffbb15512dfb297c3276b90443cb4651a74e08b0\",\n    \"recovery-core.js\": \"4b391c0bd6a8d2225f7450b06bf81f8ffd31a7c06fa78bd7b71ef683005952cd\",\n    \"recovery-codec.js\": \"f01cd797b604e5af9a461c40d7e361523660599e4346fba32e2ed49c7fb1f61f\",\n    \"recovery-diagnostics.js\": \"e78213be4ec2de62bfe4cee86b575e943a4b9b18c3a8b6678045fb4b76e7328a\",\n    \"recovery-machine.js\": \"987c8c8a9000a5ca60630c2d08b67eee79a15367781927457543a9dfce87ba7a\",\n    \"recovery-ui.js\": \"2871dfaca798e552575c64ab0411922b4b5bd2d0bf06069a786ec5b700f7a366\",\n    \"recovery.html\": \"21a168ee05a510fb29eb09b26dd7953cdb77978ee494eac3af7618fb4bba7d99\",\n    \"review-store.js\": \"b10750a7e4c9e77518099f3c4a29d4c43856bd0b987c98fef9914209f5575a05\",\n    \"review-controller.js\": \"1bca17c3d443d5b49440eff98fe25f7e796b28e37b973d953e09cc4b445a30ea\",\n    \"review-retirement.js\": \"d7b5aabc467281dd3e624d59b621b13bee66e819ee2fa4f7bf4721ce0c4776e1\",\n    \"direct-bridge.js\": \"86885bade25479f7c35b46bb1ab375d53fa03954825cd2e4529757689e4eecc2\",\n    \"review-ui.js\": \"56aec8985ef5e3ed8065195e2d36a065362cfd9196cb0e97e6b1adc962881508\",\n    \"direct-popup.js\": \"ce042c6e27f78fee6eeba2cbd361feb87b068c054c91a531024ae8d79d01dbbe\"\n  },\n  \"receiverFiles\": {\n    \"mesh_scout_maya.py\": \"300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c\",\n    \"mesh_scout_receiver.py\": \"fa16f50998ffbef6545ecb405ab6b6f059ef8c2d15abbb72ffe9e1d35ce05b48\",\n    \"mesh_scout_recovery.py\": \"87cf9c42722afa9ce2cf9a5123172adcb2b0cd9c1848cffa0925036beca4fbb1\"\n  }\n}\n";
  const previousInstalledSHA='e641e15fa186e65830aff9798e8432820e71c528806d469a85e2692c7f1e0367',previousInstalledText="{\n  \"format\": \"mesh-scout-machine-recovery-cohort/v1\",\n  \"extensionFiles\": {\n    \"background.js\": \"9593e88fa4496cf7d0cea5f3963073c7f2fe9dd28d061a6193d68461472f2984\",\n    \"recovery-core.js\": \"4b391c0bd6a8d2225f7450b06bf81f8ffd31a7c06fa78bd7b71ef683005952cd\",\n    \"recovery-codec.js\": \"f01cd797b604e5af9a461c40d7e361523660599e4346fba32e2ed49c7fb1f61f\",\n    \"recovery-diagnostics.js\": \"e78213be4ec2de62bfe4cee86b575e943a4b9b18c3a8b6678045fb4b76e7328a\",\n    \"recovery-machine.js\": \"987c8c8a9000a5ca60630c2d08b67eee79a15367781927457543a9dfce87ba7a\",\n    \"recovery-ui.js\": \"2871dfaca798e552575c64ab0411922b4b5bd2d0bf06069a786ec5b700f7a366\",\n    \"recovery.html\": \"21a168ee05a510fb29eb09b26dd7953cdb77978ee494eac3af7618fb4bba7d99\",\n    \"review-store.js\": \"b10750a7e4c9e77518099f3c4a29d4c43856bd0b987c98fef9914209f5575a05\",\n    \"review-controller.js\": \"1bca17c3d443d5b49440eff98fe25f7e796b28e37b973d953e09cc4b445a30ea\",\n    \"review-retirement.js\": \"9d6855a07b1ff2c2eb3e228b26fb2126797059ce76e322a6c6dd8f8937bf90b3\",\n    \"direct-bridge.js\": \"86885bade25479f7c35b46bb1ab375d53fa03954825cd2e4529757689e4eecc2\",\n    \"review-ui.js\": \"08861578f6156272c832058effec398f5c38b8912f3a801ad9da9054235535ba\",\n    \"direct-popup.js\": \"594b5f9368f5633bfca0f2c2c7b0237156198d937ba0b9c1c5f577789127b603\"\n  },\n  \"receiverFiles\": {\n    \"mesh_scout_maya.py\": \"300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c\",\n    \"mesh_scout_receiver.py\": \"752711f551834e106ddab23574ff31643f82dd5d44f30cffc6f7f754294e32b7\",\n    \"mesh_scout_recovery.py\": \"87cf9c42722afa9ce2cf9a5123172adcb2b0cd9c1848cffa0925036beca4fbb1\"\n  }\n}\n";
  async function retainedManifest(data,current){
    if(data?.state==='active'&&data.candidateSHA===previousInstalledSHA&&await hashBytes(new TextEncoder().encode(previousInstalledText))===previousInstalledSHA)return {sha:previousInstalledSHA,receiverPins:JSON.parse(previousInstalledText).receiverFiles};
    if(data?.candidateSHA===current.sha)return current;
    if(data?.state!=='active'||data.candidateSHA!==historicalRetirementSHA||await hashBytes(new TextEncoder().encode(historicalRetirementText))!==historicalRetirementSHA)fail('RETIREMENT_HISTORICAL_GENERATION_HOLD');
    return {sha:historicalRetirementSHA,receiverPins:JSON.parse(historicalRetirementText).receiverFiles};
  }
  async function token(){const v=(await chrome.storage.local.get('bridgeToken')).bridgeToken;if(typeof v!=='string'||!/^[A-Za-z0-9_-]{32,128}$/.test(v))fail('RETIREMENT_PAIRING_HOLD');return v;}
  async function mac(value,key){const k=await crypto.subtle.importKey('raw',new TextEncoder().encode(key),{name:'HMAC',hash:'SHA-256'},false,['sign']);return hex(await crypto.subtle.sign('HMAC',k,new TextEncoder().encode('mesh-scout-review-retirement/v1\n'+canonical(value))));}
  async function sign(data,key){const r={id:AUDIT,phase:'recovery_meta',kind:'review_retirement',data};return {...r,mac:await mac(r,key)};}
  async function valid(r,key){if(r?.id!==AUDIT||r.phase!=='recovery_meta'||r.kind!=='review_retirement'||typeof r.mac!=='string')return false;const {mac:signature,...body}=r;return signature===await mac(body,key);}
  function project(snapshot,ids){return {...snapshot,stores:snapshot.stores.map(s=>({...s,keys:s.keys.filter((_,i)=>!ids.has(s.name==='sessions'?s.values[i].id:s.values[i].sessionId)),values:s.values.filter(v=>!ids.has(s.name==='sessions'?v.id:v.sessionId))}))};}
  function legacyUndefinedShape(row){return Object.hasOwn(row,'bytes')&&row.bytes===undefined&&row.code==='REVIEW_IMPORT_UNCONFIRMED'&&row.expires===Number.MAX_SAFE_INTEGER&&Number.isSafeInteger(row.size)&&row.size>0&&row.size<=32*1024*1024;}
  function payloadBinding(d,i){return ['payloadRepresentation','payloadHashSource','payloadBytesVerified','ownerAcknowledgedMissingPayload'].every(n=>Object.hasOwn(d,n))&&d.payloadRepresentation===i.payloadRepresentation&&d.payloadHashSource===i.payloadHashSource&&d.payloadBytesVerified===i.payloadBytesVerified&&d.ownerAcknowledgedMissingPayload===(i.payloadRepresentation==='LEGACY_UNDEFINED');}
  function consentMatches(m,i){if(!Object.hasOwn(m,'expectedPayloadRepresentation')&&!Object.hasOwn(m,'acknowledgeMissingPayload'))return i.payloadRepresentation==='VERIFIED_BYTES';return m.expectedPayloadRepresentation===i.payloadRepresentation&&m.acknowledgeMissingPayload===(i.payloadRepresentation==='LEGACY_UNDEFINED');}
  async function rowIdentity(snapshot){
    const row=rows(snapshot).find(r=>r.id===TARGET),chunks=snapshot.stores.find(s=>s.name==='chunks').values;
    if(!row||row.phase!=='unconfirmed'||row.receiverJobId!==JOB||!Array.isArray(row.attempts)||row.attempts.length!==1||row.attempts[0]!=='clean'||!/^[a-f0-9]{64}$/.test(row.sha256||'')||chunks.some(c=>c.sessionId===TARGET))fail('RETIREMENT_TARGET_HOLD');
    let representation;
    if(Object.hasOwn(row,'bytes')&&row.bytes===undefined){
      if(!legacyUndefinedShape(row))fail('RETIREMENT_LEGACY_METADATA_HOLD');
      representation={payloadRepresentation:'LEGACY_UNDEFINED',payloadHashSource:'DECLARED_ROW_METADATA',payloadBytesVerified:false};
    }else{
      if(!(row.bytes instanceof Uint8Array)||!row.bytes.length||row.bytes.length>32*1024*1024)fail('RETIREMENT_TARGET_HOLD');
      if(await hashBytes(row.bytes)!==row.sha256)fail('RETIREMENT_PAYLOAD_HOLD');
      representation={payloadRepresentation:'VERIFIED_BYTES',payloadHashSource:'RECOMPUTED_FROM_RETAINED_BYTES',payloadBytesVerified:true};
    }
    return {row,rowSHA:await codec.hash(row),payloadSHA:row.sha256,...representation};
  }
  async function envelope(){const v=await chrome.storage.session.get('directStatus');return {sha:await codec.hash(v),own:Object.hasOwn(v,'directStatus')};}
  function challenge(d,phase,manifest,ids={requestId:crypto.randomUUID(),nonce:crypto.randomUUID()}){return {format:'mesh-scout-review-retirement-idle-challenge/v1',...ids,attemptId:d.attemptId,operation:d.operation,phase,sessionId:TARGET,jobId:JOB,payloadSHA:d.payloadSHA,rowSHA:d.rowSHA,dbSHA:d.beforeDBSHA,backupSHA:d.rowSHA,preparedDBSHA:d.beforeDBSHA,originalControlSHA:d.machineSHA,candidateSHA:manifest.sha,currentStatusSHA:d.statusSHA,statusOwnProperty:d.statusOwn,receiverPins:manifest.receiverPins,created:d.created,expires:d.created+15000};}
  function challengeMatches(c,d,phase,manifest){
    const expected=challenge(d,phase,manifest,{requestId:c?.requestId,nonce:c?.nonce}),keys=Object.keys(expected).sort();
    if(!c||JSON.stringify(Object.keys(c).sort())!==JSON.stringify(keys)||!['requestId','nonce'].every(n=>/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(c[n]||'')))fail('RETIREMENT_CHALLENGE_HOLD');
    for(const n of keys)if(canonical(c[n])!==canonical(expected[n]))fail('RETIREMENT_CHALLENGE_HOLD');
  }
  // Pure authenticated projection: the exact remaining row stays, including typed undefined. No payload is reconstructed.
  async function inspect(snapshot){
    const grant=rows(snapshot).find(r=>r.id===AUDIT);
    if(!grant)return {hold:false,snapshot,retained:new Set(),active:false};
    try{
      const key=await token(),d=grant.data,identity=await rowIdentity(snapshot),currentManifest=await machine.cohort(),manifest=await retainedManifest(d,currentManifest);
      if(!await valid(grant,key)||!d||d.target!==TARGET||d.jobId!==JOB||d.reason!=='OWNER_CLOSED_UNCONFIRMED'||d.ownerConfirmed!==true||d.ownerQuiescenceAcknowledged!==true||d.permanentNoRetry!==true||d.candidateSHA!==manifest.sha||d.rowSHA!==identity.rowSHA||d.payloadSHA!==identity.payloadSHA||!payloadBinding(d,identity)||typeof d.statusOwn!=='boolean'||!Number.isSafeInteger(d.created)||d.created<0||!['beforeDBSHA','machineSHA','statusSHA'].every(n=>/^[a-f0-9]{64}$/.test(d[n]||''))||!['attemptId','operation'].every(n=>/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(d[n]||'')))throw 0;
      if(d.state!=='active')return {hold:true,snapshot,retained:new Set(),active:false};
      if(typeof d.hasWork!=='boolean')throw 0;
      if(!Number.isSafeInteger(d.completedAt)||d.completedAt<d.created||d.completedAt>d.created+15000||d.initialChallenge?.requestId===d.finalChallenge?.requestId||d.initialChallenge?.nonce===d.finalChallenge?.nonce)throw 0;
      challengeMatches(d.initialChallenge,d,'initial',manifest);challengeMatches(d.finalChallenge,d,'final',manifest);
      await machine.verifyWitness(d.initialWitness,d.initialChallenge,key,false);await machine.verifyWitness(d.finalWitness,d.finalChallenge,key,false);
      machine.sameReceiver(d.initialWitness.payload,d.finalWitness.payload);
      if(d.finalWitness.payload.observedAt<d.initialWitness.payload.observedAt||d.completedAt<d.finalWitness.payload.observedAt)throw 0;
      if(!d.hasWork){const live=await envelope();if(live.sha!==d.statusSHA||live.own!==d.statusOwn)return {hold:true,snapshot,retained:new Set(),active:false,observedRetirementDrift:{grantSHA:await codec.hash(grant),statusSHA:live.sha,statusOwn:live.own,observedAt:clock()}};}
      const retained=new Set([TARGET,AUDIT]);return {hold:false,snapshot:project(snapshot,retained),retained,active:true,grant};
    }catch{return {hold:true,snapshot,retained:new Set(),active:false};}
  }
  async function authority(m,s){await recovery.ownerAuthority(m,s);if(m.type!=='P033_REVIEW_RETIRE_ONCE'||m.gesture!==true||m.confirmed!==true||m.quiescenceAcknowledged!==true)fail('RETIREMENT_OWNER_HOLD');if(Object.hasOwn(m,'expectedPayloadRepresentation')||Object.hasOwn(m,'acknowledgeMissingPayload'))if(!Object.hasOwn(m,'expectedPayloadRepresentation')||!Object.hasOwn(m,'acknowledgeMissingPayload')||!['VERIFIED_BYTES','LEGACY_UNDEFINED'].includes(m.expectedPayloadRepresentation)||m.acknowledgeMissingPayload!==(m.expectedPayloadRepresentation==='LEGACY_UNDEFINED'))fail('RETIREMENT_OWNER_HOLD');}
  async function guard(d,key,m,s){await authority(m,s);if(!consentMatches(m,d)||d.ownerAcknowledgedMissingPayload!==(m.acknowledgeMissingPayload===true))fail('RETIREMENT_PAYLOAD_CONSENT_HOLD');if(await token()!==key)fail('RETIREMENT_PAIRING_HOLD');const e=await envelope();if(e.sha!==d.statusSHA||e.own!==d.statusOwn)fail('RETIREMENT_STATUS_DRIFT_HOLD');recovery.assertIdle();}
  async function witness(c,key){let r;try{r=await fetcher('http://127.0.0.1:17556/v1/recovery/idle-witness',{method:'POST',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:JSON.stringify(c),cache:'no-store',signal:AbortSignal.timeout(4000)});}catch{fail('RETIREMENT_RECEIVER_HOLD');}if(!r.ok)fail('RETIREMENT_RECEIVER_HOLD');const v=JSON.parse(await machine.boundedBody(r));await machine.verifyWitness(v,c,key);return v;}
  async function execute(m,s){
    await authority(m,s);const key=await token(),manifest=await machine.cohort(),e=await envelope();recovery.assertIdle();
    let claimed;
    await store.atomic(async a=>{
      const snap=a.snapshot;if(rows(snap).some(r=>r.id===AUDIT))fail('RETIREMENT_SINGLE_USE_HOLD');
      const policy=await recovery.classify(snap);if(policy.hold||policy.control?.data.state!=='active'||rows(snap).some(r=>!policy.retained.has(r.id)&&r.id!==TARGET)||snap.stores.find(s=>s.name==='chunks').values.length)fail('RETIREMENT_STATE_HOLD');
      const i=await rowIdentity(snap);if(!consentMatches(m,i))fail('RETIREMENT_PAYLOAD_CONSENT_HOLD');
      const d={state:'requesting',target:TARGET,jobId:JOB,reason:'OWNER_CLOSED_UNCONFIRMED',permanentNoRetry:true,ownerConfirmed:true,ownerQuiescenceAcknowledged:true,hasWork:false,attemptId:crypto.randomUUID(),operation:crypto.randomUUID(),created:clock(),candidateSHA:manifest.sha,rowSHA:i.rowSHA,payloadSHA:i.payloadSHA,payloadRepresentation:i.payloadRepresentation,payloadHashSource:i.payloadHashSource,payloadBytesVerified:i.payloadBytesVerified,ownerAcknowledgedMissingPayload:m.acknowledgeMissingPayload===true,beforeDBSHA:await codec.hash(snap),machineSHA:await codec.hash(policy.control),statusSHA:e.sha,statusOwn:e.own};
      d.initialChallenge=challenge(d,'initial',manifest);d.finalChallenge=challenge(d,'final',manifest);claimed=await sign(d,key);
      await guard(d,key,m,s);await a.write(st=>st.add(claimed));
    });
    const d=claimed.data,first=await witness(d.initialChallenge,key);await guard(d,key,m,s);let pending;
    await store.atomic(async a=>{
      if(await codec.hash(rows(a.snapshot).find(r=>r.id===AUDIT))!==await codec.hash(claimed)||await codec.hash(project(a.snapshot,new Set([AUDIT])))!==d.beforeDBSHA)fail('RETIREMENT_CAS_HOLD');
      if(!payloadBinding(d,await rowIdentity(a.snapshot)))fail('RETIREMENT_PAYLOAD_BINDING_HOLD');await machine.verifyWitness(first,d.initialChallenge,key);await guard(d,key,m,s);
      pending=await sign({...d,state:'pending',initialWitness:first},key);await a.write(st=>st.put(pending));
    });
    const last=await witness(d.finalChallenge,key);machine.sameReceiver(first.payload,last.payload);await guard(d,key,m,s);
    await store.atomic(async a=>{
      if(await codec.hash(rows(a.snapshot).find(r=>r.id===AUDIT))!==await codec.hash(pending)||await codec.hash(project(a.snapshot,new Set([AUDIT])))!==d.beforeDBSHA)fail('RETIREMENT_CAS_HOLD');
      if(!payloadBinding(d,await rowIdentity(a.snapshot)))fail('RETIREMENT_PAYLOAD_BINDING_HOLD');await machine.verifyWitness(first,d.initialChallenge,key);await machine.verifyWitness(last,d.finalChallenge,key);await guard(d,key,m,s);
      const active=await sign({...pending.data,state:'active',finalWitness:last,completedAt:clock()},key);
      const prospective={...a.snapshot,stores:a.snapshot.stores.map(st=>st.name==='sessions'?{...st,values:st.values.map(r=>r.id===AUDIT?active:r)}:st)};
      if((await recovery.classify(prospective)).hold)fail('RETIREMENT_POSTCHECK_HOLD');
      await guard(d,key,m,s);await machine.verifyWitness(first,d.initialChallenge,key);await machine.verifyWitness(last,d.finalChallenge,key);
      await a.write(st=>st.put(active));
    });
    return {state:'active',target:TARGET,reason:'OWNER_CLOSED_UNCONFIRMED',originalPreserved:true,payloadRepresentation:d.payloadRepresentation,payloadBytesVerified:d.payloadBytesVerified,noRetry:true,newSends:0};
  }
  // Owner-only observation. Closed reason codes disclose no row, key or raw exception.
  function targetStatusReason(snapshot){
    const row=rows(snapshot).find(r=>r.id===TARGET);
    if(!row||row.phase!=='unconfirmed'||row.receiverJobId!==JOB||!Array.isArray(row.attempts)||row.attempts.length!==1||row.attempts[0]!=='clean'||!/^[a-f0-9]{64}$/.test(row.sha256||''))return 'TARGET_METADATA_UNCONFIRMED';
    if(!Object.hasOwn(row,'bytes'))return 'TARGET_PAYLOAD_ABSENT';
    if(row.bytes===undefined)return legacyUndefinedShape(row)?null:'TARGET_LEGACY_METADATA_UNCONFIRMED';
    if(!(row.bytes instanceof Uint8Array))return 'TARGET_PAYLOAD_TYPE';
    if(!row.bytes.length)return 'TARGET_PAYLOAD_EMPTY';
    if(row.bytes.length>32*1024*1024)return 'TARGET_PAYLOAD_LIMIT';
    return null;
  }
  async function readStatus(m,s){
    const reply=(state,stage,reason,ok=true)=>({capability:'P033_RETIRE_STATUS_READONLY',version:1,ok,result:{state,stage,reason}});
    let stage='OWNER';
    try{
      await recovery.ownerAuthority(m,s);
      stage='REQUEST';if(m.type!=='P033_REVIEW_RETIRE_STATUS')return reply('hold',stage,'REQUEST_UNSUPPORTED',false);
      stage='STORAGE';const snapshot=await store.snapshot(),grant=rows(snapshot).find(r=>r.id===AUDIT);
      stage='COHORT';await machine.cohort();
      stage='POLICY';const policy=await recovery.classify(snapshot);
      if(grant){stage='GRANT';const p=await inspect(snapshot);return p.active&&!p.hold&&!policy.hold?reply('active','COMPLETE',p.grant.data.payloadRepresentation==='LEGACY_UNDEFINED'?'COMPLETED_LEGACY_UNDEFINED':'COMPLETED'):reply('hold',stage,'EXISTING_GRANT_HELD');}
      if(policy.hold)return reply('not_applicable',stage,'SIGNED_HISTORY_UNCONFIRMED');
      if(policy.control?.data.state!=='active')return reply('not_applicable',stage,'HISTORY_NOT_ACTIVE');
      if(!rows(snapshot).some(r=>r.id===TARGET))return reply('not_applicable',stage,'TARGET_MISSING');
      if(rows(snapshot).some(r=>!policy.retained.has(r.id)&&r.id!==TARGET))return reply('not_applicable',stage,'FOREIGN_ROWS');
      if(snapshot.stores.find(s=>s.name==='chunks').values.length)return reply('not_applicable',stage,'CHUNKS_PRESENT');
      stage='TARGET';const reason=targetStatusReason(snapshot);if(reason)return reply('hold',stage,reason);
      const identity=await rowIdentity(snapshot);
      stage='LOCAL_IDLE';recovery.assertIdle();return reply('ready','READY',identity.payloadRepresentation==='LEGACY_UNDEFINED'?'READY_LEGACY_UNDEFINED':'READY');
    }catch(error){
      const reasons={OWNER:'OWNER_CONTEXT_UNCONFIRMED',REQUEST:'REQUEST_UNSUPPORTED',STORAGE:'STORAGE_UNCONFIRMED',COHORT:'COHORT_UNCONFIRMED',POLICY:'POLICY_UNCONFIRMED',GRANT:'EXISTING_GRANT_HELD',TARGET:error?.message==='RETIREMENT_PAYLOAD_HOLD'?'TARGET_PAYLOAD_SHA':'TARGET_VALIDATION_UNCONFIRMED',LOCAL_IDLE:error?.message==='RECOVERY_LOCAL_BUSY_HOLD'?'LOCAL_BUSY':'LOCAL_IDLE_UNCONFIRMED'};
      return reply('hold',stage,reasons[stage]||'POLICY_UNCONFIRMED',false);
    }
  }
  async function handle(m,s){if(running)return {ok:false,error:'RETIREMENT_SINGLE_USE_HOLD'};running=true;try{return {ok:true,result:await recovery.exclusive(()=>execute(m,s))};}catch(e){return {ok:false,error:/^RETIREMENT_[A-Z_]+_HOLD$/.test(e.message)?e.message:'RETIREMENT_UNCONFIRMED_HOLD',noRetry:true};}finally{running=false;}}
  async function notice(snapshot){const p=await inspect(snapshot);if(!p.active||p.hold)return {retirementNoticeAllowed:false};const e=await envelope();return {retirementNoticeAllowed:e.sha===p.grant.data.statusSHA&&e.own===p.grant.data.statusOwn,retiredReviewId:TARGET};}
  function rememberDrift(value){if(!rememberedDrift)rememberedDrift=value;}
  async function latchObservedDrift(observation){const key=await token();await store.atomic(async a=>{const r=rows(a.snapshot).find(v=>v.id===AUDIT);if(!r||!await valid(r,key)||r.data.state!=='active'||r.data.hasWork||await codec.hash(r)!==observation.grantSHA)fail('RETIREMENT_DRIFT_CAS_HOLD');const next=await sign({...r.data,state:'held_after_active_drift',observedDrift:observation},key);await a.write(s=>s.put(next));});}
  async function flushObservedDrift(){if(!rememberedDrift)return;const current=rememberedDrift;await latchObservedDrift(current);if(rememberedDrift===current)rememberedDrift=undefined;}
  async function recordNewWork(access){const p=await inspect(access.snapshot);if(p.observedRetirementDrift)rememberDrift(p.observedRetirementDrift);if(p.hold)fail('RETIREMENT_NEW_WORK_HOLD');if(!p.active||p.grant.data.hasWork)return;const next=await sign({...p.grant.data,hasWork:true},await token());await access.write(s=>s.put(next));}
  return {inspect,handle,readStatus,notice,recordNewWork,rememberDrift,latchObservedDrift,flushObservedDrift,target:TARGET,auditId:AUDIT,inFlight:()=>running,permanent:id=>id===TARGET||id===AUDIT};
}
if(typeof module!=='undefined')module.exports={createP033ReviewRetirement};

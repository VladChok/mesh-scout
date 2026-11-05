"""Exact private backup -> production candidate in isolated HEADLESS Chrome only.
Receiver health and signed idle are explicit TEST STUBS; no Maya or primary endpoints.
"""
import argparse,base64,hashlib,hmac,json,os,shutil,subprocess,time,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright
P=argparse.ArgumentParser();P.add_argument('--repo',type=Path,required=True);P.add_argument('--backup',type=Path,required=True);P.add_argument('--private-runtime',type=Path,required=True);P.add_argument('--out',type=Path,required=True);P.add_argument('--chrome',required=True);P.add_argument('--git-head');A=P.parse_args()
TOKEN='qa-only-recovery-key-000000000000000000000000000000'
raw=A.backup.read_bytes();assert len(raw)==3339 and hashlib.sha256(raw).hexdigest()=='4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b'
A.out.mkdir(parents=True,exist_ok=False);private=A.private_runtime/('r-'+uuid.uuid4().hex[:6]);private.mkdir();ext=private/'extension'
if A.git_head:
 files=subprocess.check_output(['git','-C',str(A.repo),'ls-tree','-r','--name-only',A.git_head,'--','p09/payload/extension'],text=True).splitlines()
 for rel in files:
  name=Path(rel).relative_to('p09/payload/extension');target=ext/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(subprocess.check_output(['git','-C',str(A.repo),'show',A.git_head+':'+rel]))
else:shutil.copytree(A.repo/'p09/payload/extension',ext)
source_hashes={p.relative_to(ext).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in ext.rglob('*') if p.is_file()}

manifest=json.loads((ext/'manifest.json').read_text('utf8'));manifest['permissions'].remove('nativeMessaging');manifest['host_permissions']=[];(ext/'manifest.json').write_text(json.dumps(manifest),encoding='utf8')
guard_env={**os.environ,'P031_QA_PRIVATE_PARENT':str(A.private_runtime)}
acl_check=r'''$a=Get-Acl -LiteralPath $env:P031_QA_PRIVATE_PARENT;$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;$ids=@($a.Access|ForEach-Object{$_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value});if(-not $a.AreAccessRulesProtected -or $ids.Count -ne 2 -or $sid -notin $ids -or 'S-1-5-18' -notin $ids -or @($a.Access|Where-Object{$_.AccessControlType -ne 'Allow'}).Count){throw 'PRIVATE_RUNTIME_ACL_HOLD'};'OWNER_SYSTEM_ONLY' '''
assert subprocess.check_output([shutil.which('pwsh') or 'powershell','-NoProfile','-Command',acl_check],env=guard_env,text=True).strip()=='OWNER_SYSTEM_ONLY'
profile=private/'profile';report={'scope':'PRODUCTION_CANDIDATE_HEADLESS_ISOLATED_IDB_ONLY','receiver_idle_proof':'SIGNED_TEST_STUB_NOT_ACTUAL_MAYA','tests':[],'primary_changes':False,'private_runtime_owner_system_acl_verified':True,'source_files_sha256':source_hashes,'source_git_head':A.git_head,'qa_modified_files':{'manifest.json':hashlib.sha256((ext/'manifest.json').read_bytes()).hexdigest()}}
with sync_playwright() as pw:
 def launch():
  ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=A.chrome,headless=True,ignore_default_args=['--disable-extensions'],accept_downloads=True,args=['--enable-unsafe-extension-debugging','--disable-sync','--no-first-run','--disable-background-networking'])
  ident=ctx.browser.new_browser_cdp_session().send('Extensions.loadUnpacked',{'path':str(ext)})['id'];assert ident=='phnlbpccdjaoiekeaideeabkmfjpmlmi'
  sw=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
  sw.evaluate('''()=>{globalThis.__qaHealth=0;globalThis.__qaBootstrap=0;const real=globalThis.fetch.bind(globalThis);globalThis.fetch=async(input,opts)=>{const u=String(input);if(u.startsWith(chrome.runtime.getURL('')))return real(input,opts);if(u==='http://127.0.0.1:17556/v1/health'){__qaHealth++;if(opts?.method!=='POST'||!opts?.headers?.Authorization?.startsWith('Bearer ')||opts?.cache!=='no-store')throw Error('QA_HEALTH_AUTH_REQUIRED');if(globalThis.__qaInterruptPostHealth&&__qaHealth>=2)return new Promise(()=>{});return new Response(JSON.stringify({running:true,protocol:'mesh-scout/v1',features:['review_provenance_v1']}),{status:200});}throw Error('QA_NO_EXTERNAL_IO');};chrome.runtime.sendNativeMessage=async()=>{__qaBootstrap++;throw Error('QA_NO_NATIVE')};}''')
  return ctx,ident,sw
 ctx,ident,sw=launch()
 def db():return sw.evaluate('P03ReviewStore.snapshot()')
 def digest():return sw.evaluate('async()=>createP031StateCodec().hash(await P03ReviewStore.snapshot())')
 def row():return sw.evaluate("P03ReviewStore.get('fc90f416-1e6f-4eb9-a528-48b7774ccc6f')")
 def seed():
  sw.evaluate('''async payload=>{const codec=createP031StateCodec(),b=JSON.parse(payload),s=codec.decode(b.dbGraph);await P03ReviewStore.atomic(async a=>{if(a.snapshot.stores.some(x=>x.values.length))throw Error('QA_FRESH_ONLY');await a.write((sessions,chunks)=>{for(const st of s.stores)for(const r of st.values)(st.name==='sessions'?sessions:chunks).add(r);});});await chrome.storage.local.set({bridgeToken:TOKEN_PLACEHOLDER});await chrome.storage.session.set(codec.decode(b.sessionGraph));}'''.replace('TOKEN_PLACEHOLDER',json.dumps(TOKEN)),raw.decode())
 def owner_page():
  page=ctx.new_page();page.goto(f'chrome-extension://{ident}/recovery.html');page.locator('#backup').set_input_files(str(A.backup));return page
 def wait(test,page,secs=12):
  end=time.monotonic()+secs
  while time.monotonic()<end:
   if test():return
   page.wait_for_timeout(50)
  raise AssertionError('BOUNDED_QA_WAIT_FAILED')
 def prepare(page,restore=False):
  page.locator('#prepare-restore' if restore else '#prepare').click();wait(lambda:not page.locator('#challenge').is_disabled(),page)
  with page.expect_download() as d:page.locator('#challenge').click()
  dest=private/('challenge-'+uuid.uuid4().hex+'.json');d.value.save_as(dest);return json.loads(dest.read_text('utf8'))
 def attest(challenge,changes=None):
  p={k:challenge[k] for k in ('nonce','operation','mode','candidateSHA','probeSHA','sessionId','payloadSHA','rowSHA','dbSHA','statusSHA','currentStatusSHA','backupSHA')};p.update(format='mesh-scout-recovery-idle/v1',observedAt=int(time.time()*1000)-1,pid=1234,processCreated='134067744000000000',listenerOwnerPid=1234,port=17556,origin='chrome-extension://'+ident,uploads=0,queue=0,ready=0,activeJobs=0,busy=False,pending=False,timer=True,threadAlive=True)
  p.update(changes or {});mac=hmac.new(TOKEN.encode(),('mesh-scout-recovery-idle/v1\n'+json.dumps(p,sort_keys=True,separators=(',',':'),ensure_ascii=False)).encode(),hashlib.sha256).hexdigest();f=private/('attest-'+uuid.uuid4().hex+'.json');f.write_text(json.dumps({'payload':p,'mac':mac}),encoding='utf8');return f
 def apply(page,c,changes=None):
  page.locator('#attestation').set_input_files(str(attest(c,changes)));page.locator('#phrase').fill(('RESTORE ' if c['mode']=='restore' else 'ARCHIVE ')+c['sessionId']+' '+c['payloadSHA']);page.locator('#quiescence').check();page.locator('#apply').click();wait(lambda:'committed' in page.locator('#result').inner_text() or 'HOLD' in page.locator('#result').inner_text() or '"state": "active"' in page.locator('#result').inner_text() or '"state": "restored"' in page.locator('#result').inner_text(),page);return page.locator('#result').inner_text()
 try:
  seed();page=owner_page();challenge=prepare(page);assert (awaitable:=sw.evaluate('P031Recovery.maintenance()')) is True
  assert sw.evaluate('P03Review.busy()') is True;assert row()['phase']=='unconfirmed'
  # Real browser closes and reopens this SAME private profile. No automatic activation occurs.
  ctx.close();ctx,ident,sw=launch();page=owner_page();assert sw.evaluate('P031Recovery.maintenance()') is True;assert row()['phase']=='unconfirmed';report['tests'].append('real-headless-browser-process-restart-retains-prepared-blocking-intent')
  page.locator('#phrase').fill('ABORT PREPARED fc90f416-1e6f-4eb9-a528-48b7774ccc6f');page.locator('#abort').click();wait(lambda:'aborted' in page.locator('#result').inner_text(),page)
  assert sw.evaluate('P031Recovery.maintenance()') is False and sw.evaluate('P03Review.busy()') is True;report['tests'].append('fresh-owner-abort-prepared-after-restart-releases-only-maintenance')
  challenge=prepare(page);text=apply(page,challenge);assert 'active' in text,text
  assert row()['phase']=='archived_unresolved';assert sw.evaluate('P03Review.busy()') is False;assert sw.evaluate('P031Recovery.publicStatus()')['historicalArchived'] is True
  assert sw.evaluate('async()=>createP031StateCodec().hash(await chrome.storage.session.get("directStatus"))')==challenge['currentStatusSHA']
  page.screenshot(path=str(A.out/'trusted-archive-source-rehearsal.png'));report['tests'].append('trusted-gesture-exact-backup-signed-stub-idle-CAS-active-status-unchanged')
  # Real restart of an authenticated completed archive preserves it; no recovery action runs automatically.
  ctx.close();ctx,ident,sw=launch();page=owner_page();assert row()['phase']=='archived_unresolved' and sw.evaluate('P03Review.busy()') is False
  report['tests'].append('real-browser-restart-keeps-authenticated-archive-not-fake-terminal')
  # Restore PREPARED owner context is replaced only through another explicit gesture after restart.
  challenge=prepare(page,True);ctx.close();ctx,ident,sw=launch();page=owner_page();assert sw.evaluate('P031Recovery.maintenance()') is True
  challenge=prepare(page,True);sw.evaluate('globalThis.__qaInterruptPostHealth=true')
  page.locator('#attestation').set_input_files(str(attest(challenge)));page.locator('#phrase').fill('RESTORE '+challenge['sessionId']+' '+challenge['payloadSHA']);page.locator('#quiescence').check();page.locator('#apply').click()
  wait(lambda:sw.evaluate("P03ReviewStore.get('fc90f416-1e6f-4eb9-a528-48b7774ccc6f~recovery~control').then(r=>r.data.state)")=='restore_pending',page)
  ctx.close();ctx,ident,sw=launch();page=owner_page();assert sw.evaluate('P031Recovery.maintenance()') is True and row()['phase']=='unconfirmed'
  challenge=prepare(page,True);text=apply(page,challenge);assert 'restored' in text,text
  report['tests'].append('real-browser-restart-prepared-restore-and-postcommit-pending-require-fresh-owner-finalization')
  assert sw.evaluate('async()=>createP031StateCodec().hash(await P03ReviewStore.get("fc90f416-1e6f-4eb9-a528-48b7774ccc6f"))')=='9554f71e5dc9af39acaceee14c83767ec78d159511b7c33561e7c03e98baf645'
  assert sw.evaluate('P031Recovery.maintenance()') is False and sw.evaluate('P03Review.busy()') is True
  assert sw.evaluate("async()=>{try{await P03ReviewStore.create({id:'fc90f416-1e6f-4eb9-a528-48b7774ccc6f'},0);return false}catch(e){return e.message==='REVIEW_HISTORICAL_NO_RETRY'}}")
  report['tests'].append('reverse-restores-exact-unconfirmed-row-keeps-audit-never-old-ID-retry')
  def fresh_case():
   global ctx,ident,sw,profile
   ctx.close();profile=private/('p-'+uuid.uuid4().hex[:6]);ctx,ident,sw=launch();seed();return owner_page()
  def archive_case():
   q=fresh_case();c=prepare(q);assert 'active' in apply(q,c);return q
  def mutate(code):sw.evaluate('async()=>P03ReviewStore.atomic(async a=>{'+code+'})')
  def state_hash():return digest()
  # Owner context/backup rejections do not write IDB or touch the simulated endpoint.
  page=fresh_case();initial=state_hash();other=ctx.new_page();other.goto(f'chrome-extension://{ident}/review.html?session=fc90f416-1e6f-4eb9-a528-48b7774ccc6f')
  answer=other.evaluate('async()=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,mode:"archive",backupRaw:"bad"})');assert answer['error']=='RECOVERY_OPERATOR_HOLD'
  answer=page.evaluate('async()=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:1,gesture:true,mode:"archive",backupRaw:"bad"})');assert answer['error']=='RECOVERY_OPERATOR_HOLD'
  answer=page.evaluate('async()=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,mode:"archive",backupRaw:"bad"})');assert answer['error']=='RECOVERY_BACKUP_PIN_HOLD'
  assert state_hash()==initial and sw.evaluate('__qaHealth')==0;report['tests'].append('wrong-origin-document-and-backup-rejected-no-mutation-or-I/O')
  # Known busy/unknown persisted capture states must not pass the idle boundary.
  for state in ['preview','alien']:
   sw.evaluate('s=>stateCache.set(4321,normalizeState({enabled:true,ripper:{status:s},gpu:{status:"idle"}},4321))',state)
   answer=page.evaluate('async raw=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,mode:"archive",backupRaw:raw})',raw.decode());assert answer['error']=='RECOVERY_LOCAL_BUSY_HOLD';assert state_hash()==initial
  sw.evaluate('stateCache.delete(4321)');report['tests'].append('active-and-unknown-capture-states-fail-closed')
  for change in [{'observedAt':int(time.time()*1000)-20000},{'nonce':'foreign-nonce'},{'dbSHA':'0'*64},{'currentStatusSHA':'0'*64},{'activeJobs':1},{'unexpected':True}]:
   page=fresh_case();c=prepare(page);before=state_hash();text=apply(page,c,change);assert 'RECOVERY_IDLE_ATTESTATION_HOLD' in text,text;assert state_hash()==before
  report['tests'].append('stale-nonce-DB-status-active-job-extra-field-attestation-rejected')
  for kind in ['foreign','orphan']:
   page=fresh_case();c=prepare(page)
   mutate('await a.write((s,c)=>'+('s.add({id:"foreign-work",phase:"unconfirmed"})' if kind=='foreign' else 'c.add({sessionId:"orphan",index:0,bytes:new Uint8Array([1])})')+');')
   before=state_hash();text=apply(page,c);assert 'RECOVERY_WHOLE_STATE_HOLD' in text,text;assert state_hash()==before
  report['tests'].append('foreign-row-and-orphan-chunk-before-archive-CAS-preserved-and-refused')
  page=fresh_case();c=prepare(page);sw.evaluate('chrome.storage.session.set({directStatus:{text:"new-independent-state"}})');before=state_hash();text=apply(page,c);assert 'RECOVERY_STATUS_HOLD' in text;text_status=sw.evaluate('chrome.storage.session.get("directStatus")');assert text_status['directStatus']['text']=='new-independent-state' and state_hash()==before
  report['tests'].append('current-status-drift-held-without-clear-or-rehydration')
  page=fresh_case();c=prepare(page);tab=page.evaluate('async()=>(await chrome.tabs.getCurrent()).id');before=state_hash()
  for command in ['CAPTURE_GPU','RIPPER_TRIGGER','DIRECT_SEND','DIRECT_RIPPER_PICK','BRIDGE_AUTO_SETUP']:
   result=page.evaluate('m=>chrome.runtime.sendMessage(m)',{'type':command,'tabId':tab,'action':'preview'});assert result.get('ok') is False and 'RECOVERY' in result.get('error',''),result
  assert state_hash()==before and sw.evaluate('__qaHealth')==0 and sw.evaluate('__qaBootstrap')==0;report['tests'].append('maintenance-fences-real-Basic-Ripper-native-and-bootstrap-commands')
  page=archive_case();mutate('const r=a.snapshot.stores.find(x=>x.name==="sessions").values.find(r=>r.id.endsWith("~archive"));await a.write(s=>s.put({...r,mac:"0".repeat(64)}));');assert sw.evaluate('P03Review.busy()') is True
  before=state_hash();result=page.evaluate('async()=>chrome.runtime.sendMessage({type:"DIRECT_SEND",tabId:(await chrome.tabs.getCurrent()).id})');assert result['ok'] is False and state_hash()==before;report['tests'].append('forged-archive-witness-never-exempts-HOLD-or-new-send')
  # Concurrent distinct work admissions: at most one survives while active; no old ID can reappear.
  page=archive_case();concurrent=sw.evaluate('''async()=>{const ids=[crypto.randomUUID(),crypto.randomUUID()];const r=await Promise.allSettled(ids.map(id=>P03ReviewStore.create({id,wireRid:crypto.randomUUID(),tabId:1,phase:'arming',created:Date.now(),expires:Date.now()+100000,attempts:[]},Date.now())));return r.map(x=>x.status)}''');assert concurrent.count('fulfilled')==1
  result=page.evaluate('async raw=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,mode:"restore",backupRaw:raw})',raw.decode());assert result['error']=='RECOVERY_NEW_WORK_HOLD';report['tests'].append('concurrent-new-reviews-serialize-and-restore-refuses-new-work')
  page=archive_case()
  stress=sw.evaluate('''async()=>{for(let i=0;i<132;i++){const id=crypto.randomUUID();await P03ReviewStore.create({id,wireRid:crypto.randomUUID(),tabId:1,phase:'arming',created:Date.now(),expires:Date.now()+100000,attempts:[]},Date.now());await P03ReviewStore.change(id,(r,s)=>s.put({...r,phase:'done'}));}const state=await P03ReviewStore.snapshot(),control=state.stores.find(x=>x.name==='sessions').values.find(r=>r.id.endsWith('~control'));return {ids:control.data.workIds.length,epoch:control.data.workEpoch,hasWork:control.data.hasWork,forensic:state.stores.find(x=>x.name==='sessions').values.filter(r=>r.id==='fc90f416-1e6f-4eb9-a528-48b7774ccc6f'||r.id.includes('~recovery~')).length}}''');assert stress['ids']<=1 and stress['epoch']>=132 and stress['hasWork'] and stress['forensic']>=4
  result=page.evaluate('async raw=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,mode:"restore",backupRaw:raw})',raw.decode());assert result['error']=='RECOVERY_NEW_WORK_HOLD';assert sw.evaluate('P031Recovery.publicStatus()')['historicalStatusUnchanged'] is False
  report['tests'].append('132-normal-create-terminal-GC-cycles-keep-forensics-no-lifetime-cap-reverse-refused')
  page=fresh_case();sw.evaluate('chrome.storage.session.set({directStatus:{text:"unrelated-preexisting-error",error:true,code:"SOURCE_DATA_INVALID"}})');c=prepare(page);assert 'active' in apply(page,c);flags=sw.evaluate('P031Recovery.publicStatus()');assert flags['historicalArchived'] is True and flags['historicalNoticeAllowed'] is False;assert sw.evaluate('chrome.storage.session.get("directStatus")')['directStatus']['text']=='unrelated-preexisting-error'
  page=fresh_case();sw.evaluate('chrome.storage.session.remove("directStatus")');c=prepare(page);assert 'active' in apply(page,c);flags=sw.evaluate('P031Recovery.publicStatus()');assert flags['historicalNoticeAllowed'] is True and flags['historicalStatusUnchanged'] is False;assert not sw.evaluate('chrome.storage.session.get("directStatus")')
  report['tests'].append('historical-notice-only-for-original-status-or-bound-own-property-absence-not-unrelated-error')
  page=fresh_case();source=ctx.new_page();source.goto(f'chrome-extension://{ident}/review.html?session=fc90f416-1e6f-4eb9-a528-48b7774ccc6f');source_id=source.evaluate('async()=>(await chrome.tabs.getCurrent()).id')
  sw.evaluate('''id=>{stateCache.set(id,normalizeState({enabled:true,engine:'ripper',ripper:{status:'ready'},gpu:{status:'idle'}},id));const real=chrome.tabs.sendMessage.bind(chrome.tabs);chrome.tabs.sendMessage=async(tab,m,...tail)=>m.type==='MESH_RIPPER_TRIGGER'?{ok:true}:real(tab,m,...tail);}''',source_id)
  result=page.evaluate('m=>chrome.runtime.sendMessage(m)',{'type':'RIPPER_TRIGGER','tabId':source_id,'action':'preview'});assert result['ok'] is True
  result=page.evaluate('async raw=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,mode:"archive",backupRaw:raw})',raw.decode());assert result['error']=='RECOVERY_LOCAL_BUSY_HOLD'
  sw.evaluate('id=>{const s=stateCache.get(id);s.ripper={status:"done"}}',source_id)
  page.evaluate('m=>chrome.runtime.sendMessage(m)',{'type':'CLEAR','tabId':source_id})
  result=page.evaluate('async raw=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,mode:"archive",backupRaw:raw})',raw.decode());assert result['error']=='RECOVERY_LOCAL_BUSY_HOLD'
  page.evaluate('m=>chrome.runtime.sendMessage(m)',{'type':'STOP_CAPTURE','tabId':source_id});wait(lambda:sw.evaluate('id=>stateCache.get(id)?.recoveryCapturePending===false',source_id),page)
  c=prepare(page);assert c['mode']=='archive';report['tests'].append('SW-owned-arm-latch-precedes-status-and-CLEAR-cannot-release-only-trusted-stop-navigation')
  page=fresh_case()
  for i in range(16):
   c=prepare(page);page.locator('#phrase').fill('ABORT PREPARED '+c['sessionId']);page.locator('#abort').click();wait(lambda:'aborted' in page.locator('#result').inner_text(),page)
  before=state_hash();page.locator('#prepare').click();wait(lambda:'RECOVERY_ABORT_LIMIT_HOLD' in page.locator('#result').inner_text(),page);assert state_hash()==before and sw.evaluate('P031Recovery.maintenance()') is False
  report['tests'].append('abort-bound-refuses-new-intent-before-write-leaving-Download-usable')
  page=archive_case();tab=page.evaluate('async()=>(await chrome.tabs.getCurrent()).id');page.evaluate('m=>chrome.runtime.sendMessage(m)',{'type':'DIRECT_SEND','tabId':tab,'url':'https://invalid-no-model.invalid/model.glb'})
  result=page.evaluate('async raw=>chrome.runtime.sendMessage({type:"P031_RECOVERY_PREPARE",ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,mode:"restore",backupRaw:raw})',raw.decode());assert result['error']=='RECOVERY_NEW_WORK_HOLD';assert sw.evaluate('__qaHealth')==2
  report['tests'].append('P02-attempt-durable-marker-before-potential-I/O-prevents-restore-even-on-validation-failure')
  report.update(status='PASS',browser=ctx.browser.version,headless=True,real_Maya_probe_executed=False,last_profile_stub_health_requests=sw.evaluate('__qaHealth'),native_bootstrap_calls=sw.evaluate('__qaBootstrap'),final_dbSHA=digest())
 finally:ctx.close()
(A.out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8');print(json.dumps({'status':report['status'],'tests':len(report['tests']),'scope':report['scope']}))



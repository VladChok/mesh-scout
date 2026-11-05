"""Bounded real HEADLESS Chrome/WebGL legacy Preview->Download with a protected Review.
Only disposable profiles and owned loopback fixtures. No DCC/native messaging.
"""
from pathlib import Path
import argparse,hashlib,hmac,importlib.util,json,subprocess,threading,time
from playwright.sync_api import sync_playwright

def module(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

READ_DB="""async()=>{const db=await new Promise((a,b)=>{const r=indexedDB.open('mesh-scout-review-v1',1);r.onsuccess=()=>a(r.result);r.onerror=()=>b(Error('OPEN'));r.onupgradeneeded=()=>{r.result.createObjectStore('sessions',{keyPath:'id'});r.result.createObjectStore('chunks',{keyPath:['sessionId','index']});};});try{return await new Promise((resolve,reject)=>{const tx=db.transaction(['chunks','sessions'],'readonly'),stores=[];let n=4;for(const name of ['chunks','sessions']){const s=tx.objectStore(name),v={name,keyPath:s.keyPath,autoIncrement:s.autoIncrement,indexes:Array.from(s.indexNames).map(n=>{const i=s.index(n);return {name:n,keyPath:i.keyPath,unique:i.unique,multiEntry:i.multiEntry}}),keys:null,values:null};stores.push(v);const k=s.getAllKeys(),r=s.getAll();k.onsuccess=()=>{v.keys=k.result;--n};r.onsuccess=()=>{v.values=r.result;--n};}tx.oncomplete=()=>n?reject(Error('SNAPSHOT')):resolve({version:db.version,stores});tx.onerror=tx.onabort=()=>reject(Error('TX'));});}finally{db.close()}}"""
FENCE="""const dlQA={messages:[],fetches:[],health:0,allowHealth:false};
const dlAdd=chrome.runtime.onMessage.addListener.bind(chrome.runtime.onMessage);
chrome.runtime.onMessage.addListener=f=>dlAdd((m,s,r)=>{dlQA.messages.push(String(m?.type));return f(m,s,r)});
const dlFetch=globalThis.fetch.bind(globalThis);
globalThis.fetch=(input,options)=>{const u=String(input);if(u.startsWith(chrome.runtime.getURL('')))return dlFetch(input,options);if(dlQA.allowHealth&&u==='http://127.0.0.1:17556/v1/health'){dlQA.health++;return Promise.resolve(new Response(JSON.stringify({running:true,protocol:'mesh-scout/v1'}),{status:200}));}dlQA.fetches.push('BLOCKED_NETWORK_ATTEMPT');throw Error('NO_DCC_OR_NETWORK_ALLOWED')};
"""
MONITOR="""const oldAttach=Element.prototype.attachShadow;Element.prototype.attachShadow=function(o){const r=oldAttach.call(this,o);if(o.mode==='closed')window.__dlRoot=r;return r;};"""

def main(a):
 a.out=a.out.resolve();a.repo=a.repo.resolve();a.backup=a.backup.resolve()
 repo=a.repo;oracle=module('dl_oracle',repo/'p09/tests/p02_ripper_capture_qa.py');server=module('dl_owned',repo/'demo/p02-owned-server.py');acl=module('dl_acl',repo/'p09/tests/p01_windows_acl.py')
 raw=a.backup.read_bytes();assert hashlib.sha256(raw).hexdigest()=='4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b'
 backup=json.loads(raw);a.out.mkdir(parents=True,exist_ok=False);owner=acl.snapshot(a.out)['owner'];acl.restrict_private_directory(a.out,owner)
 ext=a.out/'extension';ext.mkdir();source={}
 names=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','--name-only',a.ref,'--','p09/payload/extension'],text=True).splitlines()
 for full in names:
  rel=full.split('p09/payload/extension/',1)[1];data=subprocess.check_output(['git','-C',str(repo),'show',a.ref+':'+full]);dest=ext/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data);source[rel]=hashlib.sha256(data).hexdigest()
 if a.overlay_popup:
  for name in ['popup.html','popup.js','direct-popup.js']:
   data=(repo/'p09/payload/extension'/name).read_bytes();(ext/name).write_bytes(data);source[name]=hashlib.sha256(data).hexdigest()
 m=json.loads((ext/'manifest.json').read_text('utf8'));m['permissions'].remove('nativeMessaging');m['host_permissions']=['http://127.0.0.1/*'];(ext/'manifest.json').write_text(json.dumps(m),encoding='utf8')
 # Recovery pins background.js itself: do not alter its file bytes for QA.
 # Install a passive observer and explicit fetch fence in this disposable worker.
 source_changes={'manifest.json':hashlib.sha256((ext/'manifest.json').read_bytes()).hexdigest()}
 codec=(repo/'p09/experiments/p031_single_session_archive/state_codec.js').read_text('utf8')
 with server.server() as http:
  threading.Thread(target=http.serve_forever,daemon=True).start();origin=f'http://127.0.0.1:{http.server_port}'
  with sync_playwright() as pw:
   ctx=pw.chromium.launch_persistent_context(str(a.out/'profile'),executable_path=str(a.chrome),headless=True,ignore_default_args=['--disable-extensions'],accept_downloads=True,viewport={'width':1000,'height':900},args=['--enable-unsafe-extension-debugging','--disable-background-networking','--disable-sync','--no-first-run','--disable-background-timer-throttling','--disable-backgrounding-occluded-windows'])
   try:
    ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith((origin+'/','chrome-extension://','blob:','data:')) else r.abort())
    ident=ctx.browser.new_browser_cdp_session().send('Extensions.loadUnpacked',{'path':str(ext)})['id'];sw=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
    assert sw.evaluate("typeof chrome.runtime.sendNativeMessage==='undefined'")
    observer=FENCE.replace('const dlQA=', 'globalThis.dlQA=').replace("const dlAdd=chrome.runtime.onMessage.addListener.bind(chrome.runtime.onMessage);\nchrome.runtime.onMessage.addListener=f=>dlAdd((m,s,r)=>{dlQA.messages.push(String(m?.type));return f(m,s,r)});", "chrome.runtime.onMessage.addListener(m=>{dlQA.messages.push(String(m?.type));return false;});")
    sw.evaluate(observer+';void 0;')
    if not sw.evaluate("typeof createP031StateCodec==='function'"):sw.evaluate(codec+';void 0;')
    sw.evaluate('globalThis.dlCodec=createP031StateCodec();globalThis.dlRead='+READ_DB+';void 0;')
    sw.evaluate("""async b=>{const snap=dlCodec.decode(b.dbGraph);await dlRead();const db=await new Promise((a,z)=>{const r=indexedDB.open('mesh-scout-review-v1',1);r.onsuccess=()=>a(r.result);r.onerror=z});try{await new Promise((a,z)=>{const tx=db.transaction(['sessions','chunks'],'readwrite');for(const s of snap.stores)for(const row of s.values)tx.objectStore(s.name).add(row);tx.oncomplete=a;tx.onerror=tx.onabort=z});}finally{db.close()}await chrome.storage.session.set(dlCodec.decode(b.sessionGraph));await chrome.storage.local.set({meshScoutDccTarget:'maya'});} """,backup)
    assert sw.evaluate('async()=>dlCodec.hash(await dlRead())')==backup['dbSHA']
    if a.gate_b_staging:sw.evaluate('chrome.storage.local.set({bridgeToken:"qa-only-recovery-key-000000000000000000000000000000"})')
    site=ctx.new_page();site.add_init_script(MONITOR);site.goto(origin+'/cube.html');tab=sw.evaluate('async u=>(await chrome.tabs.query({})).find(t=>t.url===u).id',site.url)
    popup=ctx.new_page();popup.goto(f'chrome-extension://{ident}/popup.html?tab={tab}')
    with site.expect_navigation(wait_until='domcontentloaded'):popup.locator('#start').click()
    oracle.wait_for(lambda:site.evaluate('window.ownedDraw?.().parts[0].draws>=3'),site)
    popup.reload();popup.locator('#direct-send').wait_for(state='visible');oracle.wait_for(lambda:popup.locator('#direct-send').inner_text()=='3D Preview → Maya',popup)
    popup.locator('#direct-send').click();oracle.wait_for(lambda:'HOLD' in popup.locator('#direct-status').inner_text(),popup)
    assert sw.evaluate('async()=>dlCodec.hash(await dlRead())')==backup['dbSHA']
    hold=popup.locator('#direct-status').inner_text();assert 'fc90f416' in hold
    popup.screenshot(path=str(a.out/'maya-HOLD.png'),full_page=True)
    if a.gate_b_staging:
     # Production operator UI/IDB/HMAC paths, but explicitly simulated health/idle.
     # Never contact a real Receiver or execute the probe inside Maya.
     sw.evaluate('dlQA.allowHealth=true')
     operator=ctx.new_page();operator.goto(f'chrome-extension://{ident}/recovery.html');operator.locator('#backup').set_input_files(str(a.backup));operator.locator('#prepare').click()
     oracle.wait_for(lambda:not operator.locator('#challenge').is_disabled(),operator)
     with operator.expect_download() as event:operator.locator('#challenge').click()
     event.value.save_as(a.out/'challenge.private.json');challenge=json.loads((a.out/'challenge.private.json').read_text('utf8'))
     payload={k:challenge[k] for k in ('nonce','operation','mode','candidateSHA','probeSHA','sessionId','payloadSHA','rowSHA','dbSHA','statusSHA','currentStatusSHA','backupSHA')}
     payload.update(format='mesh-scout-recovery-idle/v1',observedAt=int(time.time()*1000),pid=1234,processCreated='134067744000000000',listenerOwnerPid=1234,port=17556,origin='chrome-extension://'+ident,uploads=0,queue=0,ready=0,activeJobs=0,busy=False,pending=False,timer=True,threadAlive=True)
     signature=hmac.new(b'qa-only-recovery-key-000000000000000000000000000000',('mesh-scout-recovery-idle/v1\n'+json.dumps(payload,sort_keys=True,separators=(',',':'))).encode(),hashlib.sha256).hexdigest()
     (a.out/'attestation-STUB.private.json').write_text(json.dumps({'payload':payload,'mac':signature}),encoding='utf8')
     operator.locator('#attestation').set_input_files(str(a.out/'attestation-STUB.private.json'));operator.locator('#phrase').fill('ARCHIVE '+challenge['sessionId']+' '+challenge['payloadSHA']);operator.locator('#quiescence').check();operator.locator('#apply').click()
     oracle.wait_for(lambda:'"state": "active"' in operator.locator('#result').inner_text(),operator)
     popup.reload();oracle.wait_for(lambda:'заархивирована' in popup.locator('#direct-status').inner_text(),popup)
     popup.screenshot(path=str(a.out/'new-preview-available-after-source-archive.png'),full_page=True)
     popup.locator('#direct-send').click();oracle.wait_for(lambda:site.evaluate('!!window.__dlRoot?.querySelector("button[data-action=maya]")'),site)
     point=site.evaluate("""()=>{const b=__dlRoot.querySelector('button[data-action=maya]');const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}}""");site.mouse.click(**point)
     def staged():return sw.evaluate("async()=>{const rows=await P03ReviewStore.all();return rows.find(r=>r.phase==='staged'&&r.id!=='fc90f416-1e6f-4eb9-a528-48b7774ccc6f')?.id}")
     new_id=oracle.wait_for(staged,site)
     captured=bytes(sw.evaluate('async id=>Array.from((await P03ReviewStore.get(id)).bytes)',new_id));(a.out/'new-selected-cube.glb').write_bytes(captured)
     facts=oracle.check_capture(a.out,'new-staged-cube',captured,site,site.evaluate('ownedDraw()'),True)
     review=next(p for p in ctx.pages if p.url.endswith('review.html?session='+new_id));review.locator('#review-clean').wait_for(state='visible');oracle.wait_for(lambda:review.locator('#review-clean').is_enabled(),review)
     assert review.locator('#review-raw').is_disabled();assert review.locator('#review-raw-ack').count()==1
     review.screenshot(path=str(a.out/'new-staged-Clean-Raw-no-Send.png'),full_page=True)
     outcome=sw.evaluate('()=>({messages:dlQA.messages,health:dlQA.health,blocked:dlQA.fetches,busy:DirectBridge.busy()})')
     assert outcome['health']==2 and outcome['blocked']==[] and not outcome['busy']
     assert outcome['messages'].count('P03_REVIEW_START')==2 and 'P03_REVIEW_CONFIRM' not in outcome['messages']
     assert not any(t in outcome['messages'] for t in ['DIRECT_SEND','DIRECT_RIPPER_PICK'])
     report={'status':'PASS','scope':'FULL_PRODUCTION_SOURCE_OPERATOR_ARCHIVE_TO_REAL_GPU_NEW_REVIEW_STAGED_NO_DCC','receiver_idle_and_health':'EXPLICIT_SIGNED_STUB_NO_ACTUAL_MAYA','chrome':ctx.browser.version,'GPU':site.evaluate('ownedDraw().renderer'),'headless':True,'source_ref':a.ref,'source_sha256':source,'QA_modified_only':source_changes,'nativeMessaging_permission':False,'primary_profile_used':False,'old_id_retry':False,'new_distinct_session_staged':True,'Clean_enabled_Raw_ack_required':True,'DCC_upload_requests':0,'simulated_health_requests':2,'new_GLBSHA256':hashlib.sha256(captured).hexdigest(),'geometry_UV_normal_PNG_checks':facts,'actual_Maya_import':'NOT_RUN'}
     (a.out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'status':'PASS','scope':report['scope'],'new_GLBSHA256':report['new_GLBSHA256']}),flush=True);http.shutdown();return
    if a.lane=='legacy':
     popup.locator('#send-target').select_option('blender');popup.locator('#advanced-settings > summary').click();popup.locator('.tool-group > summary').first.click();popup.locator('#ripper-preview').click()
    else:
     assert popup.locator('#send-target').input_value()=='maya';assert popup.locator('#download-preview').is_enabled();popup.locator('#download-preview').click();assert 'HOLD' in popup.locator('#direct-status').inner_text();popup.screenshot(path=str(a.out/'dual-status.png'),full_page=True)
    oracle.wait_for(lambda:site.evaluate('!!window.__dlRoot?.querySelector("button[data-action=download]")'),site)
    assert site.evaluate('window.__dlRoot.querySelector("button[data-action=maya]")===null')
    site.screenshot(path=str(a.out/'legacy-download-only-viewer.png'))
    point=site.evaluate("""()=>{const b=__dlRoot.querySelector('button[data-action=download]');const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}}""")
    baseline=site.evaluate('ownedDraw()')
    # Legacy preview intentionally grounds the selected export (center_model=true).
    # Derive the expected translation from the authored source, never from output.
    positions=[p['attributes']['position'] for p in baseline['parts']]
    shift=[-(min(v[i::3])+max(v[i::3]))/2 for i in [0,2] for v in positions]
    base=min(min(v[1::3]) for v in positions)
    for part in baseline['parts']:
     v=part['attributes']['position']
     for n in range(0,len(v),3):v[n]+=shift[0];v[n+1]-=base;v[n+2]+=shift[1]
    with site.expect_download() as event:site.mouse.click(**point)
    download=event.value;download.save_as(a.out/'owned-cube.glb');glb=(a.out/'owned-cube.glb').read_bytes();facts=oracle.check_capture(a.out,'downloaded-cube',glb,site,baseline,True)
    after=sw.evaluate('async()=>({dbSHA:await dlCodec.hash(await dlRead()),statusSHA:await dlCodec.hash(await chrome.storage.session.get("directStatus")),busy:DirectBridge.busy(),messages:dlQA.messages,fetches:dlQA.fetches})')
    assert after['dbSHA']==backup['dbSHA'] and after['statusSHA']==backup['statusSHA'] and not after['busy'] and after['fetches']==[]
    assert not any(t in after['messages'] for t in ['DIRECT_SEND','DIRECT_RIPPER_PICK','DIRECT_CHUNK','P03_REVIEW_CHUNK','P03_REVIEW_CONFIRM','P03_REVIEW_BIND'])
    assert after['messages'].count('P03_REVIEW_START')==1 # only the deliberately rejected Maya action
    report={'status':'PASS','scope':'REAL_HEADLESS_CHROME_WEBGL_OWNED_FIXTURE_DOWNLOAD_NO_DCC','lane':a.lane,'chrome':ctx.browser.version,'headless':True,'GPU':baseline['renderer'],'source_ref':a.ref,'popup_overlay':a.overlay_popup,'source_sha256':source,'QA_modified_only':source_changes,'nativeMessaging_permission':False,'primary_profile_used':False,'protected_dbSHA_before_after':after['dbSHA'],'directStatusSHA_before_after':after['statusSHA'],'new_review_rows':0,'DCC_upload_requests':0,'blocked_fetch_attempts':0,'Maya_viewer_button_present':False,'actual_download_count':1,'download_sha256':hashlib.sha256(glb).hexdigest(),'geometry_UV_normal_PNG_checks':facts,'Maya_lane':'HOLD_PROTECTED_UNKNOWN','download_lane':'AVAILABLE_SOURCE_QA'}
    (a.out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'status':'PASS','lane':a.lane,'download_sha256':report['download_sha256'],'GPU':report['GPU']}),flush=True)
   finally:ctx.close()
  http.shutdown()

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--ref',required=True);p.add_argument('--backup',type=Path,required=True);p.add_argument('--chrome',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--lane',choices=['legacy','independent'],required=True);p.add_argument('--overlay-popup',action='store_true');p.add_argument('--gate-b-staging',action='store_true');main(p.parse_args())

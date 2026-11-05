"""P03 full source extension integration in disposable headed Chrome.
Production background/IDB/trusted review page. Default HTTP sink simulates typed receipts;
--endpoint may target ONLY a separately provisioned ephemeral QA receiver, never primary ports.
"""
import argparse, base64, hashlib, importlib.util, json, secrets, shutil, threading, time, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('viewerqa',HERE/'p03_viewer_chrome_qa.py');qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
class Sink(BaseHTTPRequestHandler):
 def do_POST(self):
  raw=self.rfile.read(int(self.headers.get('Content-Length',0)));route=self.path;state=self.server.qa
  state['events'].append({'method':'POST','route':route,'bytes':len(raw)})
  result={'ok':True}
  if route=='/v1/health':result={'ok':True,'features':['review_provenance_v1','maya_raw_preserve_v1']}
  elif route.startswith('/v1/uploads/'):
   ident=route.rsplit('/',1)[1];state['jobs'][ident]={'metadata':json.loads(raw),'bytes':bytearray()}
  elif route.startswith('/v1/commit/'):
   job=state['jobs'][route.rsplit('/',1)[1]];digest=hashlib.sha256(job['bytes']).hexdigest();assert digest==json.loads(raw)['sha256'];job['sha256']=digest
  elif route.startswith('/v1/jobs/'):
   ident=route.rsplit('/',1)[1];job=state['jobs'][ident]
   if job['metadata'].get('maya_mode')=='raw_preserve':result={'status':'done','job_id':ident,'maya_mode':'raw_preserve','raw_status':'RAW_IMPORTED_WITH_WARNINGS','raw_delivered':True,'rollback':{'status':'NOT_REQUIRED'},'payload_sha256':job['sha256'],'review_provenance':job['metadata'].get('review_provenance'),'warnings':['SIMULATED_ARTIFACT_SINK_NO_MAYA']}
   else:result={'status':'error','job_id':ident,'clean_maya':True,'clean_status':'CLEAN_HOLD','clean_reason':'topology_ambiguous','clean_delivered':False,'rollback':{'status':'PASS'},'payload_sha256':job['sha256'],'review_provenance':job['metadata'].get('review_provenance'),'warnings':['SIMULATED_ARTIFACT_SINK_NO_MAYA']}
  else:raise AssertionError(route)
  data=json.dumps(result).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def do_PUT(self):
  raw=self.rfile.read(int(self.headers.get('Content-Length',0)));job=self.server.qa['jobs'][self.path.rsplit('/',1)[1]]
  assert int(self.headers['X-Offset'])==len(job['bytes']);job['bytes'].extend(raw)
  self.server.qa['events'].append({'method':'PUT','route':self.path,'bytes':len(raw)})
  data=b'{"ok":true}';self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def log_message(self,*args):pass

def git_byte_cohort(source, report, copied):
 rows=[]
 for name, source_sha in report['source_files_sha256'].items():
  blob=subprocess.check_output(['git','-C',str(source),'show',report['source_head']+':p09/payload/extension/'+name])
  payload=(copied/name).read_bytes();g=hashlib.sha256(blob).hexdigest();q=hashlib.sha256(payload).hexdigest();modified=name in report['qa_changes']
  rows.append({'file':name,'git_blob_sha256':g,'source_input_sha256':source_sha,'source_working_sha256':report.get('source_working_sha256',{}).get(name,source_sha),'qa_copy_sha256':q,
   'declared_QA_modified':modified,'copy_matches_recorded_input':q==(report['qa_changes'].get(name) if modified else source_sha),
   'copy_equals_git_bytes':q==g,'unmodified_equals_git_after_LF_normalization':None if modified else payload.replace(b'\r\n',b'\n')==blob.replace(b'\r\n',b'\n')})
 return {'source_head':report['source_head'],'files':rows,'all_copy_inputs_match':all(r['copy_matches_recorded_input'] for r in rows),
  'unmodified_git_LF_equivalence':all(r['unmodified_equals_git_after_LF_normalization'] for r in rows if not r['declared_QA_modified']),
  'raw_git_byte_matches':sum(r['copy_equals_git_bytes'] for r in rows),'file_count':len(rows),'declared_QA_modifications':list(report['qa_changes'])}

def complex_fixture_server():
 class Handler(qa.server.Handler):
  def do_GET(self):
   if self.path!='/complex.html':return super().do_GET()
   text=(qa.server.DEMO/'p02-owned-scene.html').read_text('utf8')
   text=text.replace("scenario==='two-parts'","['two-parts','complex'].includes(scenario)").replace("scenario === 'two-parts'","['two-parts','complex'].includes(scenario)")
   needle='    const attributes = [];'
   assert text.count(needle)==1
   expansion="""    // QA-only: 2 draws x 572 cubes x 12 triangles = 13,728 triangles.
    // Each draw has 286 coincident independent cube pairs; Clean must HOLD.
    if(scenario==='complex'){
      const p=position.slice(),n=normal.slice(),u=uv.slice(),ix=indices.slice();
      position.length=normal.length=uv.length=indices.length=0;
      for(let copy=0;copy<572;copy++){
        const cell=Math.floor(copy/2),dx=(cell%26)*.06+part*1.8,dz=Math.floor(cell/26)*.06;
        for(let i=0;i<p.length;i+=3)position.push((p[i]-part*3)*.02+dx,p[i+1]*.02,p[i+2]*.02+dz);
        // Distinct source UVs prevent the existing Advanced exact-attribute weld from collapsing coincident shells.
        normal.push(...n);uv.push(...u.map(v=>v+(copy%2)*.001));indices.push(...ix.map(i=>i+copy*24));
      }
    }
"""
   data=text.replace(needle,expansion+needle).encode('utf8')
   self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
 return ThreadingHTTPServer(('127.0.0.1',0),Handler)

def main(args):
 assert not (args.acceptance_edges and args.endpoint), 'Acceptance edges use simulated endpoint only'
 out=args.out;out.mkdir(parents=True,exist_ok=False);scratch=out/'private-disposable';scratch.mkdir()
 report={'scope':'full production source SW/IDB/trusted UI; real GPU; HTTP receipts SIMULATED unless endpoint flag','cases':{},'source_files_sha256':{},'qa_changes':{}}
 with (complex_fixture_server() if args.complex_ambiguity else qa.server.server()) as site_server, ThreadingHTTPServer(('127.0.0.1',0),Sink) as sink:
  sink.qa={'events':[],'jobs':{}};origin=f'http://127.0.0.1:{site_server.server_port}';endpoint=args.endpoint or f'http://127.0.0.1:{sink.server_port}/v1'
  from urllib.parse import urlparse
  target=urlparse(endpoint);assert target.hostname=='127.0.0.1' and target.port not in (17553,17556) and target.path=='/v1'
  report['receipt_scope']='EXTERNAL_EPHEMERAL_QA_RECEIVER' if args.endpoint else 'SIMULATED_HTTP_ARTIFACT_SINK_NO_DCC'
  report['preconfirmation_http_monitor']='NOT_OBSERVED_EXTERNALLY; measured in separate simulated endpoint run' if args.endpoint else 'SIMULATED_ENDPOINT_REQUEST_COUNTER'
  for http in (site_server,sink):threading.Thread(target=http.serve_forever,daemon=True).start()
  source=args.source/'p09/payload/extension';ext=scratch/'extension';shutil.copytree(source,ext)
  report['source_head']=subprocess.check_output(['git','-C',str(args.source),'rev-parse','HEAD'],text=True).strip()
  report['source_working_sha256']={}
  # Use the actual committed blob bytes, independent of a Windows checkout's CRLF filters.
  for file in source.rglob('*'):
   if file.is_file():
    rel=file.relative_to(source).as_posix();report['source_working_sha256'][rel]=qa.sha(file)
    blob=subprocess.check_output(['git','-C',str(args.source),'show',report['source_head']+':p09/payload/extension/'+rel])
    (ext/rel).write_bytes(blob);report['source_files_sha256'][rel]=hashlib.sha256(blob).hexdigest()
  report['source_copy_mode']='COMMITTED_GIT_BLOB_BYTES'

  manifest=json.loads((ext/'manifest.json').read_text('utf8'));manifest['permissions'].remove('nativeMessaging');manifest['host_permissions']=['http://127.0.0.1/*'];(ext/'manifest.json').write_text(json.dumps(manifest),encoding='utf8')
  bridge=ext/'direct-bridge.js';text=bridge.read_text('utf8');assert text.count('http://127.0.0.1:17556/v1')==1
  text=text.replace('http://127.0.0.1:17556/v1',endpoint).replace('http://127.0.0.1:17553/v1',endpoint);bridge.write_text(text,encoding='utf8')
  bg=ext/'background.js';text=bg.read_text('utf8');needle='createP03ReviewController({store:P03ReviewStore,chrome,bridge:DirectBridge})';assert needle in text
  text=text.replace(needle,'createP03ReviewController({store:P03ReviewStore,chrome,bridge:DirectBridge,now:()=>Date.now()+Number(globalThis.__p03QaClockOffset||0)})')
  fence='''\nconst qaFetch=globalThis.fetch.bind(globalThis);globalThis.fetch=(input,options)=>{const u=new URL(input);if(u.origin!==QA_SINK_ORIGIN&&u.origin!==QA_SITE_ORIGIN)throw Error('QA_NETWORK_FENCE');return qaFetch(input,options);};\n'''
  bg.write_text('const QA_SINK_ORIGIN='+json.dumps(endpoint.rsplit('/v1',1)[0])+',QA_SITE_ORIGIN='+json.dumps(origin)+';\n'+fence+text,encoding='utf8')
  for file in ext.rglob('*'):
   if file.is_file() and qa.sha(file)!=report['source_files_sha256'].get(file.relative_to(ext).as_posix()):report['qa_changes'][file.relative_to(ext).as_posix()]=qa.sha(file)
  assert set(report['qa_changes'])=={'manifest.json','direct-bridge.js','background.js'}
  report['instrumentation']=['manifest removes nativeMessaging and permits loopback only','DirectBridge endpoints replaced by single ephemeral QA URL','SW fetch fenced to owned fixture/sink origins','SW controller test-only logical clock offset; no source TTL shortened','test-only closed shadow reference for real mouse targeting']
  with sync_playwright() as pw:
   ctx=pw.chromium.launch_persistent_context(str(scratch/'profile'),executable_path=args.chrome,headless=False,ignore_default_args=['--disable-extensions'],accept_downloads=True,viewport={'width':1280,'height':850},args=['--enable-unsafe-extension-debugging','--disable-background-networking','--disable-sync','--no-first-run','--disable-background-timer-throttling','--disable-backgrounding-occluded-windows'])
   try:
    ident=ctx.browser.new_browser_cdp_session().send('Extensions.loadUnpacked',{'path':str(ext)})['id']
    def worker():
     for w in reversed(ctx.service_workers):
      if w.url!=f'chrome-extension://{ident}/background.js':continue
      try:w.evaluate('1');return w
      except Exception:continue
     raise AssertionError('No live QA service worker')
    sw=worker() if ctx.service_workers else ctx.wait_for_event('serviceworker');assert sw.evaluate("typeof chrome.runtime.sendNativeMessage==='undefined'")
    token=json.loads(args.control.read_text('utf8'))['token'] if args.control else secrets.token_urlsafe(32)
    sw.evaluate('t=>chrome.storage.local.set({bridgeToken:t})',token);report['chrome_version']=ctx.browser.version
    site=ctx.new_page();site.add_init_script(qa.MONITOR);site.goto(origin+('/complex.html' if args.complex_ambiguity else '/two-parts.html'));tab=sw.evaluate('async u=>(await chrome.tabs.query({})).find(t=>t.url===u).id',site.url)
    popup=ctx.new_page();popup.goto(f'chrome-extension://{ident}/popup.html?tab={tab}')
    with site.expect_navigation(wait_until='load'):popup.locator('#start').click()
    site.wait_for_function('window.ownedDraw?.().parts[0].draws>=3')
    qa.oracle.wait_for(lambda:popup.locator('#capture-status').inner_text()=='ON',popup)
    download=[];site.on('download',lambda d:download.append(d))
    def msg(page,type,**extra):return page.evaluate('m=>chrome.runtime.sendMessage(m)',{'type':type,**extra})
    def row(sid):return popup.evaluate('id=>new Promise((resolve,reject)=>{const o=indexedDB.open("mesh-scout-review-v1",1);o.onsuccess=()=>{const r=o.result.transaction("sessions").objectStore("sessions").get(id);r.onsuccess=()=>{resolve(r.result);o.result.close()};r.onerror=reject};o.onerror=reject})',sid)
    def button(text):
     p=site.evaluate("t=>{const b=[...__p03Root.querySelectorAll('button')].find(b=>b.textContent===t);const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}}",text);site.mouse.click(**p)
    def start():
     site.bring_to_front();qa.oracle.wait_for(lambda:not popup.locator('#direct-send').is_disabled(),popup)
     if args.advanced_entry:
      popup.locator('#advanced-settings').evaluate('(e)=>{e.open=true;e.querySelector("details").open=true}')
      popup.locator('#ripper-preview').click()
     else:popup.locator('#direct-send').click()
     site.bring_to_front()
     qa.oracle.wait_for(lambda:site.evaluate('!!window.__p03Root?.querySelector("button[data-action=maya]")?.isConnected'),site)
     rows=popup.evaluate('()=>new Promise((resolve,reject)=>{const o=indexedDB.open("mesh-scout-review-v1",1);o.onsuccess=()=>{const r=o.result.transaction("sessions").objectStore("sessions").getAll();r.onsuccess=()=>{resolve(r.result);o.result.close()};r.onerror=reject};o.onerror=reject})');current=next(r for r in rows if r['phase']=='capturing');sid=current['id']
     qa.oracle.wait_for(lambda:any(p.url.endswith('session='+sid) for p in ctx.pages),site)
     review=next(p for p in ctx.pages if p.url.endswith('session='+sid))
     assert site.evaluate('!!__p03Root.querySelector("button[data-action=download]") && !!__p03Root.querySelector("button[data-action=maya]")')
     if args.advanced_entry and not (out/'advanced-unified-viewer.png').exists():
      site.screenshot(path=str(out/'advanced-unified-viewer.png'));popup.screenshot(path=str(out/'advanced-popup-entry.png'))
     return sid,review
    keyboard_proofs=[]
    def stage():
     sid,review=start();button('All' if args.complex_ambiguity else 'None');point=site.evaluate('()=>{const b=__p03Root.querySelectorAll(".item")[1];const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}}');
     if not args.complex_ambiguity:site.mouse.click(**point)
     previous_downloads=len(download)
     if args.acceptance_edges:
      focus=site.evaluate('()=>{const b=__p03Root.querySelector("button[data-action=maya]");b.focus();return __p03Root.activeElement?.dataset.action}')
      assert focus=='maya'
      if not keyboard_proofs:site.screenshot(path=str(out/'preview-keyboard-Maya-focus.png'))
      site.keyboard.press('Enter')
     else:button('Отправить выбранное в Maya')
     qa.oracle.wait_for(lambda:row(sid)['phase']=='staged',review)
     qa.oracle.wait_for(lambda:not review.locator('#review-clean').is_disabled(),review)
     staged_row=row(sid);assert len(download)==previous_downloads
     if args.acceptance_edges:
      assert staged_row['selection']['selected_indices']==[1] and staged_row['next']>=1 and staged_row['size']>20
      keyboard_proofs.append({'focus':'maya','activation':'real keyboard Enter','phase':staged_row['phase'],'sha256':staged_row['sha256'],'selected_indices':staged_row['selection']['selected_indices'],'staged_chunks':staged_row['next'],'downloads_delta':0})
     return sid,review
    if not args.endpoint:
     popup.locator('#advanced-settings').evaluate('(e)=>{e.open=true;e.querySelector("details").open=true}')
     popup.locator('#send-target').select_option('blender')
     qa.oracle.wait_for(lambda:popup.locator('#ripper-preview').inner_text()=='Предпросмотр GLB',popup)
     popup.locator('#ripper-preview').click();site.bring_to_front()
     qa.oracle.wait_for(lambda:site.evaluate('!!window.__p03Root?.querySelector("button[data-action=download]")?.isConnected'),site)
     assert not site.evaluate('!!__p03Root.querySelector("button[data-action=maya]")')
     pt=site.evaluate('()=>{const r=__p03Root.querySelector("button[data-action=download]").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}}');site.mouse.click(**pt)
     qa.oracle.wait_for(lambda:len(download)==1,site);download[0].save_as(out/'standalone-preview-download.glb')
     report['cases']['non-Maya-legacy-Preview-Download']={'status':'PASS','Maya_button':False,'downloads':1,'sha256':qa.sha(out/'standalone-preview-download.glb'),'new_jobs':0}
     # Track the separate Send phase from here; the deliberate Download is reported above.
     report['deliberate_standalone_downloads']=1;download=[]
     popup.locator('#send-target').select_option('maya')
     qa.oracle.wait_for(lambda:popup.locator('#ripper-preview').inner_text()=='3D Preview → Maya',popup)
    before=len(sink.qa['events']);sid,review=start();assert len(sink.qa['events'])==before
    popup.locator('#direct-send').click()
    popup.locator('#advanced-settings').evaluate('(e)=>{e.open=true;e.querySelector("details").open=true}')
    popup.locator('#ripper-preview').click()
    busy=msg(popup,'P03_REVIEW_START',tabId=tab);assert busy['error']=='REVIEW_BUSY' and busy['review']['id']==sid
    assert len(site.evaluate('p03Wire.filter(e=>e.name==="meshscout:ripper-review")'))==1
    assert msg(popup,'P03_REVIEW_RESUME',sessionId=sid)['ok'];assert row(sid)['next']==0
    report['cases']['capturing-busy-resume']={'status':'PASS','same_session':sid,'new_capture':False,'new_jobs':0}

    worker().evaluate('globalThis.__p03QaClockOffset=121000');button('Отправить выбранное в Maya');qa.oracle.wait_for(lambda:row(sid)['phase']=='staged',review)
    logical=row(sid);assert logical['transferStarted']-logical['created']>=121000
    report['cases']['long-review-logical-clock']={'status':'PASS','elapsed_logical_ms':logical['transferStarted']-logical['created'],'no_DCC_before_confirm':None if args.endpoint else len(sink.qa['events'])==before}
    msg(review,'P03_REVIEW_CANCEL',sessionId=sid);worker().evaluate('globalThis.__p03QaClockOffset=0');review.close()
    sid,review=stage();staged=row(sid);assert staged['selection']['selected_indices']==([0,1] if args.complex_ambiguity else [1]);assert not sink.qa['jobs'];assert not download
    review.screenshot(path=str(out/'trusted-staged.png'))
    busy=msg(popup,'P03_REVIEW_START',tabId=tab);assert busy['error']=='REVIEW_BUSY' and busy['review']['phase']=='staged'
    resumed=msg(popup,'P03_REVIEW_RESUME',sessionId=sid);assert resumed['ok'] and row(sid)['sha256']==staged['sha256'] and row(sid)['attempts']==[]
    qa.oracle.wait_for(lambda:not popup.locator('#review-resume').is_hidden(),popup);popup.screenshot(path=str(out/'popup-return-preview.png'))
    popup.locator('#review-resume').click();assert row(sid)['sha256']==staged['sha256']
    report['cases']['staged-busy-resume']={'status':'PASS','same_session':sid,'sha256':staged['sha256'],'new_jobs':0,'no_bytes_cleared':True}
    report['cases']['trusted-stage']={'status':'PASS','sha256':staged['sha256'],'selection':staged['selection'],'document_bound':bool(staged['documentId']),'bytes':staged['size'],'no_health_or_upload':None if args.endpoint else not sink.qa['events'],'downloads':0}
    assert msg(popup,'P03_REVIEW_CONFIRM',sessionId=sid,sha256=staged['sha256'],mode='clean')['error']=='REVIEW_UNTRUSTED'
    assert msg(review,'P03_REVIEW_CONFIRM',sessionId=sid,sha256='0'*64,mode='clean')['error']=='REVIEW_REPLAY_HOLD'
    assert msg(review,'P03_REVIEW_CONFIRM',sessionId=sid,sha256=staged['sha256'],mode='raw_preserve',rawAcknowledged=False)['error']=='REVIEW_MODE_HOLD'
    report['cases']['wrong-context-sha-raw-ack']={'status':'PASS','jobs':None if args.endpoint else 0}
    # Genuine SW stop, followed by ordinary trusted UI polling waking a fresh SW. IDB must survive.
    cdp=ctx.new_cdp_session(site);versions=[];cdp.on('ServiceWorker.workerVersionUpdated',lambda event:versions.extend(event['versions']));cdp.send('ServiceWorker.enable');review.wait_for_timeout(100)
    version=next(v for v in reversed(versions) if v.get('scriptURL')==sw.url and v.get('runningStatus')=='running')
    cdp.send('ServiceWorker.stopWorker',{'versionId':version['versionId']});review.wait_for_timeout(1200)
    restored=msg(review,'P03_REVIEW_GET',sessionId=sid);assert restored['result']['sha256']==staged['sha256'];assert restored['result']['phase']=='staged'
    report['cases']['real-SW-stop-IDB-recovery']={'status':'PASS','sha256':staged['sha256'],'phase':'staged','recapture':False}
    if args.raw_only:review.locator('#review-raw-ack').check();review.locator('#review-raw').click()
    else:review.locator('#review-clean').click()
    qa.oracle.wait_for(lambda:row(sid)['phase'] in ['held','done','unconfirmed'],review)
    held=row(sid)
    qa.oracle.wait_for(lambda:review.locator('#review-result').inner_text()==held.get('result',{}).get('text') and bool(held.get('result',{}).get('text')),review)
    terminal=review.evaluate('async()=>{const s=await chrome.storage.session.get("directStatus");const r=s.directStatus?.receipt;return {phaseText:document.querySelector("#review-status").textContent,resultText:document.querySelector("#review-result").textContent,code:s.directStatus?.code,receipt:r?{status:r.status,job_id:r.job_id,payload_sha256:r.payload_sha256,review_provenance:r.review_provenance,clean_status:r.clean_status,raw_status:r.raw_status,clean_delivered:r.clean_delivered,raw_delivered:r.raw_delivered,maya_mode:r.maya_mode,rollback:r.rollback?.status}:null}}')
    report['terminal_evidence']=terminal
    review.screenshot(path=str(out/'trusted-terminal.png'))
    if args.endpoint and args.complex_ambiguity:
     assert held['phase']=='held' and held['attempts']==['clean']
     assert staged['selection']['triangles']==13728 and staged['selection']['texture_count']==2
     assert terminal['receipt']['clean_status']=='CLEAN_HOLD' and terminal['receipt']['rollback']=='PASS' and terminal['receipt']['clean_delivered'] is False
     review.screenshot(path=str(out/'complex-clean-HOLD.png'))
     assert msg(popup,'P03_REVIEW_RESUME',sessionId=sid)['ok'] and row(sid)['attempts']==['clean']
     assert review.locator('#review-raw').is_disabled()
     review.locator('#review-raw-ack').check();review.locator('#review-raw').click()
     qa.oracle.wait_for(lambda:row(sid)['phase'] in ['done','unconfirmed'],review,120)
     final=row(sid);assert final['phase']=='done' and final['attempts']==['clean','raw_preserve'] and final['sha256']==staged['sha256']
     assert final['result']['status']=='RAW_IMPORTED_WITH_WARNINGS'
     qa.oracle.wait_for(lambda:review.locator('#review-result').inner_text()==final['result']['text'],review)
     review.screenshot(path=str(out/'complex-explicit-Raw.png'))
     report['cases']['native-complex-Clean-HOLD-explicit-Raw']={'status':'PASS','selection':staged['selection'],'sha256':staged['sha256'],'clean_result':held['result'],'raw_result':final['result'],'same_session_same_bytes':True,'automatic_fallback':False,'attempts':final['attempts']}
    elif args.endpoint and args.raw_only:
     assert held['phase']=='done',{k:held.get(k) for k in ['phase','code','result','attempts','sha256']};assert held['attempts']==['raw_preserve']
     report['cases']['native-raw-selected-part']={'status':'PASS','result':held['result'],'sha256':staged['sha256'],'selection':staged['selection']}
     review.screenshot(path=str(out/'trusted-native-raw.png'))
    elif args.endpoint:
     assert held['phase']=='done',{k:held.get(k) for k in ['phase','code','result','attempts','sha256']};report['cases']['native-clean']={'status':'PASS','result':held['result'],'sha256':staged['sha256']};review.screenshot(path=str(out/'trusted-native-clean.png'))
     if not args.clean_only:
      review.close();sid,review=stage();rawrow=row(sid);review.locator('#review-raw-ack').check();review.locator('#review-raw').click()
      qa.oracle.wait_for(lambda:row(sid)['phase'] in ['done','held','unconfirmed'],review,120);rawresult=row(sid)
      assert rawresult['phase']=='done',{k:rawresult.get(k) for k in ['phase','code','result','attempts','sha256']};assert rawresult['attempts']==['raw_preserve']
      qa.oracle.wait_for(lambda:review.locator('#review-result').inner_text()==rawresult['result']['text'],review)
      report['cases']['native-raw-selected-part']={'status':'PASS','result':rawresult['result'],'sha256':rawrow['sha256'],'selection':rawrow['selection']}
      review.screenshot(path=str(out/'trusted-native-raw.png'))
    else:
     assert held['phase']=='held';assert len(sink.qa['jobs'])==1;assert msg(popup,'P03_REVIEW_RESUME',sessionId=sid)['ok'];assert row(sid)['attempts']==['clean'];review.screenshot(path=str(out/'trusted-clean-HOLD-simulated.png'))
     assert msg(review,'P03_REVIEW_CONFIRM',sessionId=sid,sha256=staged['sha256'],mode='clean')['error']=='REVIEW_REPLAY_HOLD'
     assert review.locator('#review-raw').is_disabled();assert len(sink.qa['jobs'])==1
     review.locator('#review-raw-ack').check();review.locator('#review-raw').click();qa.oracle.wait_for(lambda:row(sid)['phase']=='done',review)
     final=row(sid);assert final['attempts']==['clean','raw_preserve'];assert len(sink.qa['jobs'])==2
     jobs=list(sink.qa['jobs'].values());assert all(j['sha256']==staged['sha256'] for j in jobs);assert jobs[0]['bytes']==jobs[1]['bytes']
     (out/'same-selected-bytes.glb').write_bytes(jobs[0]['bytes']);review.screenshot(path=str(out/'trusted-Raw-simulated.png'))
     report['cases']['Clean-HOLD-explicit-Raw-simulated']={'status':'PASS','automatic_fallback':False,'clean_uploads':1,'raw_uploads':1,'same_SHA_same_bytes':True,'sha256':staged['sha256'],'receipt_scope':'SIMULATED_NO_DCC','attempts':final['attempts']}
     review.close();sid,review=stage();before=len(sink.qa['jobs']);msg(review,'P03_REVIEW_CANCEL',sessionId=sid);assert row(sid).get('bytes') is None;assert len(sink.qa['jobs'])==before
     report['cases']['staged-cancel']={'status':'PASS','bytes_deleted':True,'new_jobs':0};review.close()
     sid,review=stage();site.reload();qa.oracle.wait_for(lambda:row(sid)['phase']=='cancelled',review)
     response=msg(review,'P03_REVIEW_CONFIRM',sessionId=sid,sha256=row(sid)['sha256'],mode='clean');assert not response['ok'];assert len(sink.qa['jobs'])==before
     report['cases']['source-reload-blocks-replay']={'status':'PASS','error':response['error'],'new_jobs':0};review.close()
     sid,review=start();wire=site.evaluate('p03Wire.filter(e=>e.name==="meshscout:ripper-review").at(-1).rid')
     site.evaluate('rid=>window.dispatchEvent(new CustomEvent("meshscout:review-data",{detail:{rid,index:0,data:"A".repeat(349529),last:true}}))',wire)
     qa.oracle.wait_for(lambda:row(sid)['phase']=='cancelled',review);assert len(sink.qa['jobs'])==before
     report['cases']['oversize-page-chunk']={'status':'PASS','new_jobs':0};review.close()
     if args.acceptance_edges:
      sid,review=stage();old_sha=row(sid)['sha256'];jobs_before=len(sink.qa['jobs'])
      site.goto(origin+'/no-context.html');qa.oracle.wait_for(lambda:row(sid)['phase']=='cancelled',review)
      site.go_back();qa.oracle.wait_for(lambda:site.url==origin+'/two-parts.html',site)
      back=msg(review,'P03_REVIEW_CONFIRM',sessionId=sid,sha256=old_sha,mode='clean');assert not back['ok']
      site.go_forward();qa.oracle.wait_for(lambda:site.url==origin+'/no-context.html',site)
      site.go_back();qa.oracle.wait_for(lambda:site.url==origin+'/two-parts.html',site)
      second_back=msg(review,'P03_REVIEW_CONFIRM',sessionId=sid,sha256=old_sha,mode='clean');assert not second_back['ok']
      assert row(sid)['phase']=='cancelled' and len(sink.qa['jobs'])==jobs_before and not download
      report['cases']['source-away-back-forward-stale-session']={'status':'PASS','navigation':['away','back','forward','back'],'first_back_error':back['error'],'second_back_error':second_back['error'],'old_phase':'cancelled','new_jobs':0,'downloads':0}
      review.screenshot(path=str(out/'trusted-history-stale-session.png'));review.close()
      sid,review=start();prior=row(sid);assert prior['next']==0 and prior['size']==0
      focus=site.evaluate('()=>{const b=__p03Root.querySelector("button[data-action=cancel]");b.focus();return __p03Root.activeElement?.dataset.action}')
      assert focus=='cancel';site.screenshot(path=str(out/'preview-keyboard-Cancel-focus.png'));site.keyboard.press('Enter')
      qa.oracle.wait_for(lambda:row(sid)['phase']=='cancelled',review);cancelled=row(sid)
      assert cancelled['next']==0 and cancelled['size']==0 and not cancelled.get('bytes') and not cancelled['attempts']
      assert len(sink.qa['jobs'])==jobs_before and not download
      report['cases']['focused-Cancel-Enter']={'status':'PASS','focus':focus,'activation':'real keyboard Enter','phase':'cancelled','staged_chunks':0,'staged_bytes':0,'attempts':[],'new_jobs':0,'downloads':0};review.close()
      assert keyboard_proofs and all(p['phase']=='staged' and p['downloads_delta']==0 for p in keyboard_proofs)
      report['cases']['focused-Maya-Enter']={'status':'PASS','positive_assertions_completed':True,'proofs':keyboard_proofs,'downloads':0}

    if not args.endpoint:
     sid,review=stage();retained=row(sid)['sha256'];events=len(sink.qa['events'])
     review.goto(origin+'/no-context.html')
     stale=msg(popup,'P03_REVIEW_RESUME',sessionId=sid);assert stale['error']=='REVIEW_DOCUMENT_HOLD'
     assert row(sid)['sha256']==retained and row(sid)['phase']=='staged' and len(sink.qa['events'])==events
     review.goto(f'chrome-extension://{ident}/review.html?session={sid}')
     msg(review,'P03_REVIEW_CANCEL',sessionId=sid);review.close()
     report['cases']['stale-review-tab-no-reset']={'status':'PASS','same_SHA_retained':True,'error':stale['error'],'new_HTTP_requests':0}
     sid,review=stage();events=len(sink.qa['events']);oldsha=row(sid)['sha256']
     worker().evaluate('globalThis.__p03QaClockOffset=21*60*1000')
     assert msg(review,'P03_REVIEW_GET',sessionId=sid)['result']['phase']=='expired'
     assert msg(popup,'P03_REVIEW_RESUME',sessionId=sid)['error']=='REVIEW_RESUME_HOLD'
     assert not msg(review,'P03_REVIEW_CONFIRM',sessionId=sid,sha256=oldsha,mode='clean')['ok']
     assert len(sink.qa['events'])==events
     msg(review,'P03_REVIEW_CANCEL',sessionId=sid);review.close();worker().evaluate('globalThis.__p03QaClockOffset=0')
     report['cases']['expired-review-no-resume-no-send']={'status':'PASS','clock_scope':'LOGICAL_21_MINUTES','new_HTTP_requests':0}
    if not args.endpoint:
     # Explicit fault fixtures in THIS disposable IDB only. Exercise actual production
     # STATUS/START/RESUME/store retention; do not infer a real importing job from them.
     protected=[];before_events=len(sink.qa['events']);before_jobs=len(sink.qa['jobs'])
     for phase in ['importing','cancelling','unconfirmed','future_unknown_phase']:
      worker().evaluate('async p=>{const rows=await P03ReviewStore.all();const r=rows[0];await P03ReviewStore.change(r.id,(v,s)=>s.put({...v,phase:p,expires:0,qaWitness:"retained"}));}',phase)
      snapshot=worker().evaluate('async()=>JSON.stringify(await P03ReviewStore.all())')
      info=msg(popup,'P03_REVIEW_STATUS')['result'];assert not info['canResume']
      assert info['phase']==('unconfirmed' if phase=='importing' else 'unknown' if phase=='future_unknown_phase' else phase)
      assert msg(popup,'P03_REVIEW_START',tabId=tab)['error']=='REVIEW_BUSY'
      assert msg(popup,'P03_REVIEW_RESUME',sessionId=info['id'])['error']=='REVIEW_RESUME_HOLD'
      assert worker().evaluate('async()=>JSON.stringify(await P03ReviewStore.all())')==snapshot
      qa.oracle.wait_for(lambda:'HOLD' in popup.locator('#direct-status').inner_text(),popup)
      assert popup.locator('#review-resume').is_hidden()
      if phase=='future_unknown_phase':popup.screenshot(path=str(out/'popup-unknown-job-HOLD.png'))
      protected.append({'injected_phase':phase,'display_phase':info['phase'],'snapshot_preserved':True,'resume':False})
     assert len(sink.qa['events'])==before_events and len(sink.qa['jobs'])==before_jobs
     report['cases']['actual-IDB-protected-unknown-TTL']={'status':'PASS','scope':'EXPLICIT_DISPOSABLE_IDB_FAULT_FIXTURES_NO_REAL_ACTIVE_DCC_JOB','states':protected,'new_HTTP_requests':0,'new_jobs':0}
    assert not download;report['downloads']=0
    report['sink_events']=sink.qa['events'];report['source_changed_during_test']={p:qa.sha(source/p) for p,h in report['source_working_sha256'].items() if qa.sha(source/p)!=h}
    cohort=git_byte_cohort(args.source,report,ext);assert cohort['all_copy_inputs_match'] and cohort['unmodified_git_LF_equivalence'];(out/'git-byte-cohort.json').write_text(json.dumps(cohort,indent=2),encoding='utf8')
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
   finally:
    if not (out/'report.json').exists():
     try:
      report['failure_ui']={'popup_status':popup.locator('#direct-status').inner_text(),'wire':site.evaluate('window.p03Wire'),'states':site.evaluate('window.p03States'),'owned':site.evaluate('window.ownedDraw?.().parts.map(p=>({draws:p.draws,vertices:p.attributes.position.length/3,triangles:p.indices.length/3}))')}
      site.screenshot(path=str(out/'failure-owned-site.png'));popup.screenshot(path=str(out/'failure-popup.png'))
     except Exception as diag:report['failure_diagnostic_error']=str(diag)
    if not (out/'report.json').exists():(out/'partial-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    ctx.close()
  site_server.shutdown();sink.shutdown()
 print(json.dumps({'status':'PASS','report':str(out/'report.json'),'cases':list(report['cases'])}),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--chrome',required=True);p.add_argument('--endpoint');p.add_argument('--control',type=Path);p.add_argument('--raw-only',action='store_true');p.add_argument('--clean-only',action='store_true');p.add_argument('--acceptance-edges',action='store_true');p.add_argument('--advanced-entry',action='store_true');p.add_argument('--complex-ambiguity',action='store_true');main(p.parse_args())

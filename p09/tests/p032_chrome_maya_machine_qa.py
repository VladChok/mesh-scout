"""Real private Chrome→real standalone Maya. Only QA-copy port/cohort adaptation."""
import argparse,hashlib,json,os,pathlib,subprocess,time,uuid
from playwright.sync_api import sync_playwright
from p032_qa_fixture_support import ID,TARGET,TOKEN,private_guard,exact_package,isolated_manifest,launch,build_frozen_prepared,transfer_prepared
P=argparse.ArgumentParser();P.add_argument('--repo',type=pathlib.Path,required=True);P.add_argument('--backup',type=pathlib.Path,required=True);P.add_argument('--private-runtime',type=pathlib.Path,required=True);P.add_argument('--out',type=pathlib.Path,required=True);P.add_argument('--chrome',required=True);P.add_argument('--mayapy',required=True);P.add_argument('--git-head',required=True);A=P.parse_args()
private_guard(A.private_runtime);private=A.private_runtime/('real-chain-'+uuid.uuid4().hex[:8]);private.mkdir();A.out.mkdir(parents=True,exist_ok=False)
maya_root=private/'maya';maya_root.mkdir();(maya_root/'temp').mkdir();scripts=maya_root/'scripts'
maya_hashes=exact_package(A.repo,A.git_head,scripts,'p09/payload/maya')
env={**os.environ,'P032_QA_ROOT':str(maya_root),'P032_QA_SCRIPTS':str(scripts),'MAYA_APP_DIR':str(maya_root/'profile'),'LOCALAPPDATA':str(maya_root/'localappdata'),'MESHSCOUT_MAYA_IMPORT_ROOT':str(maya_root/'imports'),'TEMP':str(maya_root/'temp'),'TMP':str(maya_root/'temp'),'MAYA_SKIP_USERSETUP_PY':'1','MAYA_DISABLE_CIP':'1','PYTHONDONTWRITEBYTECODE':'1'}
log=(maya_root/'mayapy.private.log').open('w',encoding='utf8')
child=subprocess.Popen([A.mayapy,str(pathlib.Path(__file__).with_name('p032_isolated_maya_signer.py'))],env=env,stdout=log,stderr=subprocess.STDOUT)
report={'scope':'REAL_ISOLATED_CHROME_TO_REAL_MAYAPY_MAINTHREAD_MACHINE_RECOVERY','source_git_head':A.git_head,'primary_calls':0,'model_Sends':0,'nativeMessaging_calls':0,'exact_production17556_E2E':False,'limitation':'Primary17556 untouched. Candidate private copy changes only fixed port literals and recomputes its QA-only cohort. Maya files remain exact Git bytes; trusted test harness selects ephemeral listener via bridge.PORT=0 in new process.','tests':[]}
try:
 end=time.monotonic()+30
 while not (maya_root/'ready.private.json').exists() and child.poll() is None and time.monotonic()<end:time.sleep(.1)
 assert (maya_root/'ready.private.json').exists(),'ISOLATED_MAYA_START_HOLD'
 ready=json.loads((maya_root/'ready.private.json').read_text());port=ready['port'];assert ready['pid']==child.pid and port!=17556
 report['receiver_pins']=ready['pins'];report['maya_source_package_SHA256']=maya_hashes;report['Maya_API']=ready['maya_api'];report['QA_port']=port
 with sync_playwright() as pw:
  graph=build_frozen_prepared(pw,A.repo,A.chrome,private,A.backup)
  ext=private/'candidate-extension';original_hashes=exact_package(A.repo,A.git_head,ext);isolated_manifest(ext,network=True)
  machine=ext/'recovery-machine.js';code=machine.read_text(encoding='utf8');assert code.count('17556')==2,'QA_PORT_ADAPTER_SCOPE_CHANGED';machine.write_text(code.replace('17556',str(port)),encoding='utf8',newline='\n')
  cohort_file=ext/'recovery-machine-cohort.json';cohort=json.loads(cohort_file.read_text());cohort['extensionFiles']['recovery-machine.js']=hashlib.sha256(machine.read_bytes()).hexdigest();assert cohort['receiverFiles']==ready['pins'];cohort_file.write_text(json.dumps(cohort,indent=2)+'\n',encoding='utf8',newline='\n')
  report['production_extension_source_SHA256']=original_hashes
  report['QA_copy_deltas']={n:hashlib.sha256((ext/n).read_bytes()).hexdigest() for n in ('manifest.json','recovery-machine.js','recovery-machine-cohort.json')}
  ctx,sw=launch(pw,A.chrome,private/'candidate-profile',ext)
  try:
   transfer_prepared(sw,graph)
   sw.evaluate('''port=>{globalThis.__qa={HTTP:0,native:0};const real=fetch.bind(globalThis);globalThis.fetch=(input,opts)=>{const url=String(input);if(url.startsWith(chrome.runtime.getURL('')))return real(input,opts);if(url==='http://127.0.0.1:'+port+'/v1/recovery/idle-witness'){__qa.HTTP++;return real(input,opts);}throw Error('QA_FORBIDDEN_PRIMARY_OR_EXTERNAL_IO');};chrome.runtime.sendNativeMessage=async()=>{__qa.native++;throw Error('QA_NO_NATIVE')};}''',port)
   before=sw.evaluate('''async()=>{const r=(await P03ReviewStore.snapshot()).stores.find(s=>s.name==='sessions').values;return {control:await createP031StateCodec().hash(r.find(v=>v.id.endsWith('~control'))),evidence:await createP031StateCodec().hash(r.find(v=>v.id.endsWith('~evidence')))};}''')
   page=ctx.new_page();page.goto(f'chrome-extension://{ID}/recovery.html');page.wait_for_timeout(100);assert page.locator('input[type=file]:visible').count()==0
   dialogs=[];downloads=[];page.on('dialog',lambda d:(dialogs.append(d.message),d.accept()));page.on('download',lambda d:downloads.append(d.suggested_filename))
   started=time.monotonic();page.locator('#recover-machine').click();page.wait_for_function("()=>/^(Готово|HOLD)/.test(document.querySelector('#machine-result').textContent)",timeout=15000)
   text=page.locator('#machine-result').inner_text();assert text.startswith('Готово'),text
   actual=sw.evaluate('''async()=>{const r=(await P03ReviewStore.snapshot()).stores.find(s=>s.name==='sessions').values,m=r.find(v=>v.id.endsWith('~machine'));return {machine:m.data.state,target:r.find(v=>v.id===TARGET_PLACEHOLDER).phase,control:await createP031StateCodec().hash(r.find(v=>v.id.endsWith('~control'))),evidence:await createP031StateCodec().hash(r.find(v=>v.id.endsWith('~evidence'))),initial:m.data.initialWitness,final:m.data.finalWitness,maintenance:await P031Recovery.maintenance(),statusOwn:Object.hasOwn(await chrome.storage.session.get('directStatus'),'directStatus'),HTTP:__qa.HTTP,native:__qa.native};}'''.replace('TARGET_PLACEHOLDER',json.dumps(TARGET)))
   assert actual['machine']=='active' and actual['target']=='archived_unresolved' and not actual['maintenance'] and not actual['statusOwn']
   assert actual['control']==before['control'] and actual['evidence']==before['evidence'] and actual['HTTP']==2 and actual['native']==0 and len(dialogs)==1 and not downloads
   for phase in ('initial','final'):
    witness=actual[phase];payload=witness['payload'];assert payload['pid']==payload['listenerOwnerPid']==child.pid and payload['port']==port and payload['receiverPins']==ready['pins']
   report['elapsed_seconds']=round(time.monotonic()-started,3);report['one_confirm_dialogs']=len(dialogs);report['machine_owned_HTTP_calls']=actual['HTTP'];report['status_own_property']=actual['statusOwn'];report['initial_final_same_receiver']=all(actual['initial']['payload'][k]==actual['final']['payload'][k] for k in ('pid','processCreated','listenerOwnerPid','instance','generation','activityEpoch','port'))
   assert report['initial_final_same_receiver']
   report['tests'].append('real_UI_one_confirmation_two_real_HTTP_mainthread_signed_witnesses_guarded_IDB_archive_active_no_manual_files_or_new_Send')
   report['tests'].append('prior_control_evidence_unchanged_status_absence_preserved_exact_actual_receiver_identity_source_pins')
   page.screenshot(path=str(A.out/'isolated-real-chrome-maya-success.png'))
  finally:ctx.close()
finally:
 (maya_root/'stop').write_text('stop')
 try:child.wait(timeout=15)
 finally:log.close()
assert child.returncode==0,'ISOLATED_MAYA_EXIT_HOLD'
summary=json.loads((maya_root/'result.private.json').read_text());assert summary['scene_unchanged'] and summary['meshes']==0 and summary['actual_MTimer_ticks']>0 and summary['HTTP_seen_request_count']==2
report['Maya_observation']=summary;report['status']='PASS';(A.out/'real-machine-chain.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps(report))

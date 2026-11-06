"""Bounded exact-Git, private-profile Chrome G1 QA. No primary browser/port/state."""
import argparse,hashlib,json,pathlib,time,uuid
from playwright.sync_api import sync_playwright
from p032_qa_fixture_support import ID,TOKEN,TARGET,private_guard,exact_package,isolated_manifest,launch,build_frozen_prepared,transfer_prepared
P=argparse.ArgumentParser();P.add_argument('--repo',type=pathlib.Path,required=True);P.add_argument('--backup',type=pathlib.Path,required=True);P.add_argument('--private-runtime',type=pathlib.Path,required=True);P.add_argument('--out',type=pathlib.Path,required=True);P.add_argument('--chrome',required=True);P.add_argument('--git-head',required=True);A=P.parse_args()
private_guard(A.private_runtime);private=A.private_runtime/('chrome-'+uuid.uuid4().hex[:8]);private.mkdir();A.out.mkdir(parents=True,exist_ok=False)
report={'scope':'ISOLATED_REAL_CHROME_EXACT_GIT_WITH_SIGNED_TEST_RECEIVER','source_git_head':A.git_head,'fixture':'FrozenP031 original3339 authenticated private evidence, QA-key signed prepared, bound status absent, prior challenge expired; production-shaped3/0, NOT byte-identical current primary clone','primary_changes':False,'primary_calls':0,'real_Maya_in_this_run':False,'tests':[],'private_raw_data_published':False}
SIGNER=r'''mode=>{globalThis.__qa={mode,requests:[],native:0,unexpectedIO:0};const real=fetch.bind(globalThis);globalThis.fetch=async(input,opts)=>{const u=String(input);if(u.startsWith(chrome.runtime.getURL('')))return real(input,opts);if(u!=='http://127.0.0.1:17556/v1/recovery/idle-witness'){__qa.unexpectedIO++;throw Error('QA_FORBIDDEN_IO');}if(opts.method!=='POST'||opts.cache!=='no-store'||opts.headers.Authorization!=='Bearer '+TOKEN_PLACEHOLDER)throw Error('QA_REQUEST_AUTH');const c=JSON.parse(opts.body);__qa.requests.push(c.phase);if((__qa.mode==='timeoutInitial'&&c.phase==='initial')||(__qa.mode==='timeoutFinal'&&c.phase==='final'))return new Promise((resolve,reject)=>opts.signal.addEventListener('abort',()=>reject(Error('QA_TIMEOUT')),{once:true}));const payload={...c,format:'mesh-scout-machine-idle/v1',observedAt:Date.now(),pid:1234,processCreated:'134067744000000000',listenerOwnerPid:1234,port:17556,origin:chrome.runtime.getURL('').slice(0,-1),instance:'11111111-1111-4111-8111-111111111111',generation:1,activityEpoch:0,uploads:0,queue:0,ready:0,activeJobs:0,busy:false,pending:false,timer:true,threadAlive:true};if(__qa.mode==='pidDrift'&&c.phase==='final'){payload.pid=payload.listenerOwnerPid=2345;}if(__qa.mode==='epochDrift'&&c.phase==='final')payload.activityEpoch=1;if(__qa.mode==='queueBusy')payload.queue=1;if(__qa.mode==='expired')payload.observedAt=c.created-1;if(__qa.mode==='statusDrift'&&c.phase==='initial')await chrome.storage.session.set({directStatus:{code:'QA_CHANGED'}});const key=await crypto.subtle.importKey('raw',new TextEncoder().encode(TOKEN_PLACEHOLDER),{name:'HMAC',hash:'SHA-256'},false,['sign']),mac=Array.from(new Uint8Array(await crypto.subtle.sign('HMAC',key,new TextEncoder().encode('mesh-scout-machine-idle/v1\n'+p031RecoveryCanonical(payload)))),v=>v.toString(16).padStart(2,'0')).join('');return new Response(JSON.stringify({payload,mac:__qa.mode==='wrongMAC'?'0'.repeat(64):mac}),{status:200,headers:{'Content-Type':'application/json'}});};chrome.runtime.sendNativeMessage=async()=>{__qa.native++;throw Error('QA_NO_NATIVE')};}'''.replace('TOKEN_PLACEHOLDER',json.dumps(TOKEN))
with sync_playwright() as pw:
 graph=build_frozen_prepared(pw,A.repo,A.chrome,private,A.backup)
 ext=private/'candidate-extension';hashes=exact_package(A.repo,A.git_head,ext);isolated_manifest(ext)
 report['source_files_sha256']=hashes;report['qa_package_deltas']={'manifest.json':{'reason':'remove nativeMessaging and all network host permissions; signer is explicit test stub','sha256':hashlib.sha256((ext/'manifest.json').read_bytes()).hexdigest()}}
 ctx=None
 def fresh(mode='ok'):
  global ctx,sw,page,current_profile
  if ctx:ctx.close()
  current_profile=private/('p-'+uuid.uuid4().hex[:6])
  ctx,sw=launch(pw,A.chrome,current_profile,ext);transfer_prepared(sw,graph);sw.evaluate(SIGNER,mode)
  page=ctx.new_page();page.goto(f'chrome-extension://{ID}/recovery.html');page.wait_for_timeout(100)
  return page
 def state():return sw.evaluate('''async()=>{const s=await P03ReviewStore.snapshot(),r=s.stores.find(x=>x.name==='sessions').values,m=r.find(x=>x.id.endsWith('~machine'));return {machine:m?.data.state||null,target:r.find(x=>x.id===TARGET_PLACEHOLDER)?.phase,controlSHA:await createP031StateCodec().hash(r.find(x=>x.id.endsWith('~control'))),evidenceSHA:await createP031StateCodec().hash(r.find(x=>x.id.endsWith('~evidence'))),dbSHA:await createP031StateCodec().hash(s),maintenance:await P031Recovery.maintenance(),own:Object.hasOwn(await chrome.storage.session.get('directStatus'),'directStatus'),requests:__qa.requests,native:__qa.native,unexpectedIO:__qa.unexpectedIO};}'''.replace('TARGET_PLACEHOLDER',json.dumps(TARGET)))
 def click(accept=True):
  dialogs=[]
  def confirm(d):dialogs.append(d.message);d.accept() if accept else d.dismiss()
  page.once('dialog',confirm);page.locator('#recover-machine').click()
  if accept:page.wait_for_function("()=>/^(Р“РѕС‚РѕРІРѕ|HOLD)/.test(document.querySelector('#machine-result').textContent)",timeout=14000)
  else:page.wait_for_timeout(50)
  assert len(dialogs)==1 and 'РґСЂСѓРіРёС… РєР»РёРµРЅС‚РѕРІ' in dialogs[0]
  return page.locator('#machine-result').inner_text()
 try:
  fresh();before=state();assert before['machine'] is None and not before['own'] and before['maintenance']
  assert page.locator('input[type=file]:visible').count()==0
  downloads=[];page.on('download',lambda d:downloads.append(d.suggested_filename))
  click(False);assert state()==before;report['tests'].append('one_plain_confirmation_cancel_leaves_exact_prepared_no_HTTP_or_IDB_transition')
  # Synthetic events cannot get past the trusted DOM gesture handler.
  page.evaluate("document.querySelector('#recover-machine').click()");page.wait_for_timeout(30);assert state()==before
  report['tests'].append('synthetic_click_no_confirmation_no_attempt')
  result=click();after=state();assert result.startswith('Р“РѕС‚РѕРІРѕ') and after['machine']=='active' and after['target']=='archived_unresolved' and not after['maintenance']
  assert before['controlSHA']==after['controlSHA'] and before['evidenceSHA']==after['evidenceSHA'] and after['requests']==['initial','final'] and not after['own'] and after['native']==after['unexpectedIO']==0 and downloads==[]
  page.screenshot(path=str(A.out/'isolated-one-confirm-success.png'))
  report['tests'].append('one_real_UI_button_one_confirmation_machine_two_witnesses_archive_exact_old_attempt_preserve_original_control_evidence_absence_no_new_Send')
  await_no_retry=page.evaluate('''async()=>chrome.runtime.sendMessage({type:'P032_RECOVERY_ARCHIVE_ONCE',ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,confirmed:true,quiescenceAcknowledged:true})''')
  assert not await_no_retry['ok'] and state()['requests']==['initial','final']
  review=ctx.new_page();review.goto(f'chrome-extension://{ID}/review.html')
  denied=review.evaluate('''async id=>chrome.runtime.sendMessage({type:'P03_REVIEW_CONFIRM',sessionId:id,mode:'clean'})''',TARGET);assert not denied['ok'] and 'HISTORICAL' in denied['error']
  assert state()['requests']==['initial','final'];report['tests'].append('durable_single_use_and_permanent_old_UUID_no_retry_before_receiver')
  # A real full browser process restart preserves authenticated active truth; it does not retry.
  ctx.close();ctx,sw=launch(pw,A.chrome,current_profile,ext);sw.evaluate(SIGNER,'ok');page=ctx.new_page();page.goto(f'chrome-extension://{ID}/recovery.html')
  restarted=state();assert restarted['machine']=='active' and not restarted['maintenance'] and restarted['requests']==[]
  report['tests'].append('real_browser_process_restart_preserves_active_archive_and_never_reissues_witness')
  for mode,phase in [('wrongMAC','requesting'),('queueBusy','requesting'),('expired','requesting'),('statusDrift','requesting'),('pidDrift','pending'),('epochDrift','pending'),('timeoutInitial','requesting'),('timeoutFinal','pending')]:
   fresh(mode);base=state();text=click();current=state();assert text.startswith('HOLD') and current['machine']==phase and current['maintenance']
   assert current['controlSHA']==base['controlSHA'] and current['evidenceSHA']==base['evidenceSHA'] and not current['native'] and not current['unexpectedIO']
   before_calls=current['requests'][:];again=page.evaluate('''async()=>chrome.runtime.sendMessage({type:'P032_RECOVERY_ARCHIVE_ONCE',ownerTabId:(await chrome.tabs.getCurrent()).id,gesture:true,confirmed:true,quiescenceAcknowledged:true})''');assert not again['ok'] and state()['requests']==before_calls
   if mode=='timeoutFinal':page.screenshot(path=str(A.out/'isolated-pending-no-retry.png'))
   report['tests'].append('signed_stub_'+mode+'_durable_'+phase+'_HOLD_no_retry')
   if mode in ('timeoutInitial','timeoutFinal'):
    ctx.close();ctx,sw=launch(pw,A.chrome,current_profile,ext);sw.evaluate(SIGNER,'ok');page=ctx.new_page();page.goto(f'chrome-extension://{ID}/recovery.html')
    restarted=state();assert restarted['machine']==phase and restarted['maintenance'] and restarted['requests']==[]
    report['tests'].append('real_browser_restart_'+phase+'_holds_no_resume_or_auto_retry')
  for mutation in ('statusNull','foreignRow','badHMAC'):
   fresh();base=state()
   if mutation=='statusNull':sw.evaluate('chrome.storage.session.set({directStatus:null})')
   elif mutation=='foreignRow':sw.evaluate("P03ReviewStore.atomic(async a=>a.write(s=>s.add({id:'qa-foreign',phase:'unconfirmed'})))")
   else:sw.evaluate("P03ReviewStore.atomic(async a=>a.write(s=>s.put({...a.snapshot.stores.find(x=>x.name==='sessions').values.find(v=>v.id.endsWith('~control')),mac:'0'.repeat(64)})))")
   text=click();current=state();assert text.startswith('HOLD') and current['machine'] is None and not current['requests'] and current['target']=='unconfirmed'
   report['tests'].append('before_attempt_'+mutation+'_HOLD_no_witness_no_reprepare')
  # Normal profiles must retain the pre-existing Download policy, not require this historical fixture.
  ctx.close();ctx,sw=launch(pw,A.chrome,private/'ordinary-profile',ext);sw.evaluate(SIGNER,'ok')
  normal=sw.evaluate('''async()=>{await chrome.storage.local.set({bridgeToken:TOKEN_PLACEHOLDER});return P031Recovery.gate('download',async()=>true);}'''.replace('TOKEN_PLACEHOLDER',json.dumps(TOKEN)))
  assert normal is True;report['tests'].append('ordinary_empty_profile_download_gate_not_regressed')
  report['status']='PASS';(A.out/'headless-machine.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps(report))
 finally:
  if ctx:ctx.close()

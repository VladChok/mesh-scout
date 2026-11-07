"""Narrow real-browser crash/CAS/activation edge supplement, no primary I/O."""
import argparse,ast,json,pathlib,uuid
from playwright.sync_api import sync_playwright
from p032_qa_fixture_support import ID,TOKEN,TARGET,private_guard,exact_package,isolated_manifest,launch,build_frozen_prepared,transfer_prepared
P=argparse.ArgumentParser();P.add_argument('--repo',type=pathlib.Path,required=True);P.add_argument('--backup',type=pathlib.Path,required=True);P.add_argument('--private-runtime',type=pathlib.Path,required=True);P.add_argument('--out',type=pathlib.Path,required=True);P.add_argument('--chrome',required=True);P.add_argument('--git-head',required=True);A=P.parse_args()
private_guard(A.private_runtime);private=A.private_runtime/('edges-'+uuid.uuid4().hex[:8]);private.mkdir();A.out.mkdir(parents=True,exist_ok=False)
tree=ast.parse(pathlib.Path(__file__).with_name('p032_automated_handshake_qa.py').read_text(encoding='utf8'))
node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SIGNER' for t in n.targets));SIGNER=ast.literal_eval(node.value.func.value).replace('TOKEN_PLACEHOLDER',json.dumps(TOKEN))
report={'scope':'NARROW_ACTIVATION_CAS_REAL_ISOLATED_CHROME','source_git_head':A.git_head,'primary_calls':0,'signed_receiver':'TEST_STUB','tests':[]}
with sync_playwright() as pw:
 graph=build_frozen_prepared(pw,A.repo,A.chrome,private,A.backup);ext=private/'extension';exact_package(A.repo,A.git_head,ext);isolated_manifest(ext);ctx=None
 def fresh():
  global ctx,sw,page,profile
  if ctx:ctx.close()
  profile=private/('p-'+uuid.uuid4().hex[:6]);ctx,sw=launch(pw,A.chrome,profile,ext);transfer_prepared(sw,graph);sw.evaluate(SIGNER,'ok');page=ctx.new_page();page.goto(f'chrome-extension://{ID}/recovery.html');page.wait_for_timeout(100)
 def status():return sw.evaluate('''async()=>({row:(await P03ReviewStore.get(P032Machine.machineId))?.data.state||null,hold:await P031Recovery.maintenance(),requests:__qa.requests,own:Object.hasOwn(await chrome.storage.session.get('directStatus'),'directStatus'),target:(await P03ReviewStore.get(TARGET_PLACEHOLDER)).phase})'''.replace('TARGET_PLACEHOLDER',json.dumps(TARGET)))
 def press(wait=True):
  page.once('dialog',lambda d:d.accept());page.locator('#recover-machine').click()
  if wait:page.wait_for_function("()=>/^(Готово|HOLD)/.test(document.querySelector('#machine-result').textContent)",timeout=14000)
 def restart():
  global ctx,sw,page
  ctx.close();ctx,sw=launch(pw,A.chrome,profile,ext);sw.evaluate(SIGNER,'ok');page=ctx.new_page();page.goto(f'chrome-extension://{ID}/recovery.html')
 try:
  fresh();allowed=sw.evaluate("P031Recovery.gate('download',()=>P03Review.standaloneAllowed())");assert allowed is True and status()['hold']
  refused=sw.evaluate("P031Recovery.gate('native',()=>true).then(()=>false,()=>true)");assert refused is True and not status()['requests']
  report['tests'].append('prepared_controller_download_lane_admitted_while_Maya_native_Send_gate_remains_HOLD')
  sw.evaluate('''()=>{const atomic=P03ReviewStore.atomic.bind(P03ReviewStore);P03ReviewStore.atomic=async fn=>{const result=await atomic(fn),r=await P03ReviewStore.get(P032Machine.machineId);if(r?.data.state==='finalizing')return new Promise(()=>{});return result;};}''')
  press(False)
  # Poll only this disposable worker; no additional command or recovery request.
  for _ in range(100):
   if status()['row']=='finalizing':break
   page.wait_for_timeout(30)
  assert status()['row']=='finalizing';restart();s=status();assert s['row']=='finalizing' and s['hold'] and s['requests']==[]
  report['tests'].append('actual_browser_restart_after_finalizing_commit_keeps_durable_HOLD_no_resume')
  fresh();sw.evaluate('''()=>{const real=fetch.bind(globalThis);globalThis.fetch=async(input,opts)=>{const response=await real(input,opts);if(String(input).endsWith('/v1/recovery/idle-witness')&&JSON.parse(opts.body).phase==='initial')await P03ReviewStore.atomic(async a=>a.write(s=>s.add({id:'qa-concurrent-foreign',phase:'unconfirmed'})));return response;};}''')
  press();s=status();assert s['row']=='requesting' and s['target']=='unconfirmed' and s['hold'] and s['requests']==['initial']
  report['tests'].append('foreign_IDB_writer_after_initial_witness_full_projection_CAS_HOLD_no_tomb')
  fresh();press();s=status();assert s['row']=='active' and not s['hold']
  sw.evaluate("chrome.storage.session.set({directStatus:{code:'QA_OBSERVED_AFTER_ACTIVE_DRIFT'}})")
  drift=status();assert drift['hold']
  gate=sw.evaluate("P031Recovery.gate('native',()=>true).then(()=>false,()=>true)");assert gate is True
  restart();after=status();report['post_active_observed_drift']={'before_restart':drift,'after_restart':after}
  assert after['hold'],'OBSERVED_ACTIVE_STATUS_DRIFT_LOST_AFTER_BROWSER_RESTART'
  report['tests'].append('observed_post_active_status_drift_durably_HOLDs_even_after_volatile_status_clears_on_restart')
  intact=sw.evaluate('''async()=>{const p=await P031Recovery.policy();return p.retained.has(P032Machine.machineId);}''');assert intact is True
  sw.evaluate("P03ReviewStore.atomic(async a=>{const d=a.snapshot.stores.find(s=>s.name==='sessions').values.find(v=>v.id.endsWith('~machine_drift'));if(!d)throw Error('QA_NO_DRIFT_AUDIT');await a.write(s=>s.put({...d,mac:'0'.repeat(64)}));})")
  forged=sw.evaluate("P031Recovery.policy().then(p=>({hold:p.hold,retained:p.retained.size}))");assert forged=={'hold':True,'retained':0}
  report['tests'].append('forged_drift_audit_HMAC_rejected_held_state_not_reactivated')
  sw.evaluate("P03ReviewStore.atomic(async a=>{const d=a.snapshot.stores.find(s=>s.name==='sessions').values.find(v=>v.id.endsWith('~machine_drift'));await a.write(s=>s.delete(d.id));})")
  missing=sw.evaluate("P031Recovery.policy().then(p=>({hold:p.hold,retained:p.retained.size}))");assert missing=={'hold':True,'retained':0}
  report['tests'].append('missing_drift_audit_HOLD_without_repair_or_retry')
  fresh();press();assert not status()['hold']
  created=sw.evaluate('''async()=>{const id=crypto.randomUUID();await P031Recovery.gate('capture',()=>P03ReviewStore.create({id,phase:'arming',expires:Date.now()+60000},Date.now()));const r=await P03ReviewStore.get(id),m=await P03ReviewStore.get(P032Machine.machineId);return {phase:r.phase,work:m.data.hasWork,tracked:m.data.workIds.includes(id),hold:await P031Recovery.maintenance()};}''')
  assert created=={'phase':'arming','work':True,'tracked':True,'hold':False}
  report['tests'].append('healthy_active_archive_allows_one_new_distinct_tracked_Review_without_native_Send')
  report['status']='PASS'
 finally:
  if ctx:ctx.close()
  (A.out/'activation-edges.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8',newline='\n')
print(json.dumps(report))

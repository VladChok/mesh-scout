"""Machine-owned HTTP to real mayapy/MTimer QA; no primary listener."""
import argparse,hashlib,hmac,json,os,pathlib,subprocess,time,urllib.request,urllib.error,uuid
from p032_qa_fixture_support import TOKEN,ID,TARGET,private_guard
P=argparse.ArgumentParser();P.add_argument('--root',type=pathlib.Path,required=True);P.add_argument('--mayapy',required=True);P.add_argument('--scripts',type=pathlib.Path,required=True);P.add_argument('--out',type=pathlib.Path,required=True);P.add_argument('--mode',choices=['epoch','wrong-pin','stall'],default='epoch');A=P.parse_args()
root=A.root.resolve();private_guard(root.parent);assert not root.exists();root.mkdir();(root/'temp').mkdir()
scripts=root/'scripts';scripts.mkdir()
for f in A.scripts.glob('*.py'):(scripts/f.name).write_bytes(f.read_bytes())
env={**os.environ,'P032_QA_ROOT':str(root),'P032_QA_SCRIPTS':str(scripts),'MAYA_APP_DIR':str(root/'maya-profile'),'LOCALAPPDATA':str(root/'localappdata'),'MESHSCOUT_MAYA_IMPORT_ROOT':str(root/'imports'),'TEMP':str(root/'temp'),'TMP':str(root/'temp'),'MAYA_SKIP_USERSETUP_PY':'1','MAYA_DISABLE_CIP':'1','PYTHONDONTWRITEBYTECODE':'1'}
log=(root/'mayapy.private.log').open('w',encoding='utf8')
child=subprocess.Popen([A.mayapy,str(pathlib.Path(__file__).with_name('p032_isolated_maya_signer.py'))],env=env,stdout=log,stderr=subprocess.STDOUT)
report={'scope':'REAL_ISOLATED_MAYAPY_MAIN_THREAD_SIGNER_HTTP','mode':A.mode,'primary_calls':0,'model_Sends':0,'source_pins':{},'tests':[]}
try:
    end=time.monotonic()+30
    while not (root/'ready.private.json').exists() and child.poll() is None and time.monotonic()<end:time.sleep(.1)
    assert (root/'ready.private.json').exists(),'ISOLATED_MAYA_START_HOLD'
    ready=json.loads((root/'ready.private.json').read_text());port=ready['port'];assert ready['pid']==child.pid and port!=17556 and ready['isolated'] and ready['maya_api']==20260300
    report['source_pins']=ready['pins'];report['Maya_API']=ready['maya_api'];report['QA_port']=port;report['production17556_exercised']=False
    def request(c=None,route='/v1/recovery/idle-witness',method='POST',origin='chrome-extension://'+ID,token=TOKEN):
        assert port!=17556
        req=urllib.request.Request(f'http://127.0.0.1:{port}'+route,data=json.dumps(c).encode() if c is not None else b'{}',method=method,headers={'Origin':origin,'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=6) as r:return r.status,json.loads(r.read())
        except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
    attempt=str(uuid.uuid4());operation=str(uuid.uuid4())
    def challenge(phase='initial'):
        created=int(time.time()*1000)
        return {'format':'mesh-scout-machine-idle-challenge/v1','requestId':str(uuid.uuid4()),'nonce':str(uuid.uuid4()),'attemptId':attempt,'operation':operation,'phase':phase,'sessionId':TARGET,'payloadSHA':'c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911','rowSHA':'9554f71e5dc9af39acaceee14c83767ec78d159511b7c33561e7c03e98baf645','dbSHA':'bed0b826278f80fb9399000cc7538514461546eeb8eda8d1f27360485bcae9de','backupSHA':'4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b','preparedDBSHA':'1'*64,'originalControlSHA':'2'*64,'candidateSHA':'3'*64,'currentStatusSHA':'f3f80722292bb4644c5934759b5c5d732cec771b57178b2bd2809163984fdb32','statusOwnProperty':False,'receiverPins':ready['pins'],'created':created,'expires':created+15000}
    def verified(c):
        code,result=request(c);assert code==200,(code,result)
        p=result['payload'];actual=hmac.new(TOKEN.encode(),('mesh-scout-machine-idle/v1\n'+json.dumps(p,sort_keys=True,separators=(',',':'),ensure_ascii=False)).encode(),hashlib.sha256).hexdigest()
        assert hmac.compare_digest(result['mac'],actual)
        assert p['pid']==p['listenerOwnerPid']==child.pid and p['port']==port and p['origin']=='chrome-extension://'+ID
        assert p['timer'] and p['threadAlive'] and not p['busy'] and not p['pending'] and all(p[k]==0 for k in ('uploads','queue','ready','activeJobs'))
        assert p['created']<=p['observedAt']<=p['expires'] and int(time.time()*1000)-p['observedAt']<15000
        for k,v in c.items():
            if k!='format':assert p[k]==v,k
        return p
    assert request(challenge(),origin='https://example.invalid')[0]==403
    assert request(challenge(),token='wrong')[0]==403
    assert request(challenge(),method='GET')[0]==405
    extra=challenge();extra['script']='forbidden';assert request(extra)[0]==409
    report['tests'].append('actual_auth_origin_method_closed_schema_fail_closed')
    expired=challenge();expired['created']-=16000;expired['expires']-=16000;assert request(expired)[0]==409
    report['tests'].append('actual_expired_challenge_refused_before_mailbox')
    if A.mode=='epoch':
        first=challenge();one=verified(first)
        assert request(route='/v1/health')[0]==200
        two=verified(challenge('final'));assert one['activityEpoch']!=two['activityEpoch']
        assert all(one[k]==two[k] for k in ('pid','processCreated','listenerOwnerPid','port','instance','generation','receiverPins'))
        assert request(first)[0]==409 and request(challenge('final'))[0]==409
        report['tests'].append('actual_authenticated_other_client_command_changes_signed_epoch_across_two_mainthread_witnesses')
        report['tests'].append('actual_single_use_request_nonce_and_phase_no_reissue')
    elif A.mode=='wrong-pin':
        bad=challenge();bad['receiverPins']={**bad['receiverPins'],'mesh_scout_recovery.py':'0'*64};assert request(bad)[0]==409
        assert request(bad)[0]==409
        report['tests'].append('actual_loaded_source_pin_mismatch_mainthread_HOLD_then_no_retry')
    else:
        (root/'pause-main-thread').write_text('pause')
        end=time.monotonic()+2
        while not (root/'pause-ack').exists() and time.monotonic()<end:time.sleep(.02)
        assert (root/'pause-ack').exists()
        stalled=challenge();started=time.monotonic();assert request(stalled)[0]==409
        report['bounded_timeout_seconds']=round(time.monotonic()-started,3)
        (root/'pause-main-thread').unlink();time.sleep(.6)
        assert request(stalled)[0]==409
        report['tests'].append('actual_mainthread_stall_bounded_timeout_and_no_late_retry')
finally:
    (root/'stop').write_text('stop')
    try:child.wait(timeout=15)
    finally:log.close()
assert child.returncode==0,'ISOLATED_MAYA_EXIT_HOLD'
result=json.loads((root/'result.private.json').read_text());assert result['scene_unchanged'] and result['meshes']==0 and result['actual_MTimer_ticks']>0
report['Maya_observation']=result;report['status']='PASS';A.out.parent.mkdir(parents=True,exist_ok=True);A.out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8',newline='\n')
print(json.dumps(report))

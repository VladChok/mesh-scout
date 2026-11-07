"""Isolated port-0 protocol tests; synthetic state is NOT a real Maya/MTimer PASS."""
import copy,hashlib,hmac,http.client,json,os,queue,sys,tempfile,threading,time,types,unittest,uuid
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'deps'));sys.path.insert(0,str(HERE))
import mesh_scout_receiver as transport
import mesh_scout_recovery as recovery
import mesh_scout_maya as maya
ORIGIN='chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi'
TOKEN='qa-native-retirement-only-000000000000000000000000000000'
PINS={name:hashlib.sha256(Path(sys.modules[name[:-3]].__file__).read_bytes()).hexdigest() for name in recovery.PINS}

def challenge(phase='initial',base=None,retirement=True):
    now=int(time.time()*1000)
    c={'format':'mesh-scout-review-retirement-idle-challenge/v1' if retirement else 'mesh-scout-machine-idle-challenge/v1','requestId':str(uuid.uuid4()),'nonce':str(uuid.uuid4()),'attemptId':str(uuid.uuid4()),'operation':str(uuid.uuid4()),'phase':phase,'sessionId':recovery.RETIREMENT_TARGET if retirement else recovery.TARGET,'payloadSHA':'1'*64 if retirement else recovery.PAYLOAD,'rowSHA':'2'*64 if retirement else recovery.ROW,'dbSHA':'3'*64 if retirement else recovery.DB,'backupSHA':'2'*64 if retirement else recovery.BACKUP,'preparedDBSHA':'3'*64 if retirement else '5'*64,'originalControlSHA':'6'*64,'candidateSHA':'7'*64,'currentStatusSHA':'8'*64,'statusOwnProperty':False,'receiverPins':PINS.copy(),'created':now,'expires':now+15000}
    if retirement:c['jobId']=recovery.RETIREMENT_JOB
    if base:
        for name in c:
            if name not in ('requestId','nonce','phase'):c[name]=copy.deepcopy(base[name])
    return c

class NativeRetirementTests(unittest.TestCase):
    def setUp(self):
        self.private=tempfile.TemporaryDirectory(prefix='native-retirement-qa-',dir=HERE)
        self.tmp_patch=patch.object(tempfile,'tempdir',self.private.name);self.tmp_patch.start()
        self.rec=transport.Receiver(ORIGIN,TOKEN,port=0)
        self.assertTrue(self.rec.root.resolve().is_relative_to(Path(self.private.name).resolve()))
        self.assertNotIn(self.rec.server.server_port,[17553,17556]);self.expirations=0
        self.rec.expire=lambda:setattr(self,'expirations',self.expirations+1)
    def tearDown(self):
        self.assertFalse(self.rec.jobs);self.assertFalse(self.rec.uploads);self.assertEqual(self.rec.queue.qsize(),0)
        self.assertEqual(self.expirations,0)
        self.rec.close();self.tmp_patch.stop();self.private.cleanup()
    def call(self,body,path='/v1/recovery/idle-witness',method='POST',headers=None,raw=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.rec.server.server_port,timeout=5)
        h={'Origin':ORIGIN,'Authorization':'Bearer '+TOKEN,'Content-Type':'application/json'};h.update(headers or {})
        conn.request(method,path,raw if raw is not None else json.dumps(body).encode(),h)
        response=conn.getresponse();result=(response.status,json.loads(response.read()));conn.close();return result
    def complete(self,c,collector=None):
        answer=[];errors=[]
        def request():
            try:answer.append(self.call(c))
            except Exception as exc:errors.append(type(exc).__name__)
        thread=threading.Thread(target=request);thread.start();deadline=time.monotonic()+2
        while self.rec.recovery_mailbox.empty() and thread.is_alive() and time.monotonic()<deadline:time.sleep(.002)
        self.assertFalse(self.rec.recovery_mailbox.empty(),errors or answer)
        self.assertTrue(self.rec.service_recovery_witness(collector or (lambda value:{'TEST_COLLECTOR_NOT_MAYA':True})))
        thread.join(4);self.assertFalse(thread.is_alive());self.assertFalse(errors);return answer[0]
    def state(self):
        compiled=compile(Path(maya.__file__).read_bytes(),str(Path(maya.__file__).resolve()),'exec',dont_inherit=True,optimize=0)
        code=recovery._code_at(compiled,('start','dispatch'))
        def cell(value):return (lambda:value).__closure__[0]
        values={'generation':1,'rec':self.rec}
        dispatch=types.FunctionType(code,maya.__dict__,closure=tuple(cell(values[n]) for n in code.co_freevars))
        return {'receiver':self.rec,'pending_receiver':None,'timer_callback':dispatch,'timer':object(),'enabled':True,'generation':1,'ready':queue.Queue(),'busy':None}
    def test_closed_new_schema_fixed_target_job_aliases_and_types(self):
        c=challenge();self.assertEqual(recovery.validate_challenge(c),c)
        mutations=[('format','unknown'),('sessionId',recovery.TARGET),('jobId',str(uuid.uuid4())),('statusOwnProperty',None),('created',True),('created',-1),('expires',c['expires']+1),('nonce','bad'),('attemptId',str(uuid.uuid4()).upper()),('operation',None),('payloadSHA','A'*64),('rowSHA',7),('dbSHA',None),('backupSHA','0'*64),('preparedDBSHA','0'*64),('originalControlSHA','bad'),('candidateSHA',False),('currentStatusSHA',None),('receiverPins',{}),('phase','retry')]
        for name,value in mutations:
            bad=copy.deepcopy(c);bad[name]=value
            with self.subTest(name=name),self.assertRaises((ValueError,TypeError,KeyError)):recovery.validate_challenge(bad)
        for name in ('jobId','rowSHA'):
            bad=copy.deepcopy(c);del bad[name]
            with self.assertRaises(ValueError):recovery.validate_challenge(bad)
        bad=copy.deepcopy(c);bad['extra']=1
        with self.assertRaises(ValueError):recovery.validate_challenge(bad)
        bad=copy.deepcopy(c);bad['created']-=16000;bad['expires']-=16000
        with self.assertRaises(ValueError):recovery.validate_challenge(bad)
    def test_original_format_and_pins_stay_strict(self):
        c=challenge(retirement=False);self.assertEqual(recovery.validate_challenge(c),c)
        for name,value in [('sessionId',recovery.RETIREMENT_TARGET),('payloadSHA','0'*64),('jobId',recovery.RETIREMENT_JOB)]:
            bad=copy.deepcopy(c);bad[name]=value
            with self.assertRaises(ValueError):recovery.validate_challenge(bad)
    def test_existing_endpoint_auth_method_query_and_duplicate_json_remain_closed(self):
        c=challenge()
        for path in ['/v1/recovery/idle-witness?x=1','/v1/recovery/idle-witness/','/v1/recovery/retire']:
            self.assertEqual(self.call(c,path=path)[0],404)
        self.assertEqual(self.call(c,method='GET')[0],405)
        self.assertEqual(self.call(c,headers={'Origin':'https://foreign.invalid'})[0],403)
        self.assertEqual(self.call(c,headers={'Authorization':'Bearer bad'})[0],403)
        self.assertEqual(self.call(c,raw=(json.dumps(c)[:-1]+',"jobId":"duplicate"}').encode())[0],409)
        self.assertFalse(self.rec.retirement_seen);self.assertFalse(self.rec.recovery_seen)
    def test_two_retirement_phases_preserve_old_ledger_and_reject_replay(self):
        self.rec.recovery_seen.add(('old-request','old-nonce'));self.rec.recovery_attempt=('old','attempt');self.rec.recovery_phases.update(['initial','final'])
        old=(copy.deepcopy(self.rec.recovery_seen),self.rec.recovery_attempt,copy.deepcopy(self.rec.recovery_phases))
        first=challenge();last=challenge('final',first)
        self.assertEqual(self.complete(first)[0],200);self.assertEqual(self.complete(last)[0],200)
        self.assertEqual(old,(self.rec.recovery_seen,self.rec.recovery_attempt,self.rec.recovery_phases))
        self.assertEqual(self.rec.retirement_phases,{'initial','final'});self.assertEqual(len(self.rec.retirement_seen),2)
        self.assertEqual(self.call(first)[0],409);self.assertEqual(self.call(challenge())[0],409)
    def test_original_pair_remains_independent_after_retirement_pair(self):
        first=challenge();self.assertEqual(self.complete(first)[0],200);self.assertEqual(self.complete(challenge('final',first))[0],200)
        retired=(copy.deepcopy(self.rec.retirement_seen),self.rec.retirement_attempt,copy.deepcopy(self.rec.retirement_phases))
        old=challenge(retirement=False);self.assertEqual(self.complete(old)[0],200);self.assertEqual(self.complete(challenge('final',old,retirement=False))[0],200)
        self.assertEqual(retired,(self.rec.retirement_seen,self.rec.retirement_attempt,self.rec.retirement_phases))
    def test_final_first_changed_attempt_or_binding_and_duplicate_nonce_hold(self):
        self.assertEqual(self.call(challenge('final'))[0],409)
        initial=challenge();self.assertEqual(self.complete(initial)[0],200)
        for name,value in [('attemptId',str(uuid.uuid4())),('payloadSHA','9'*64),('currentStatusSHA','9'*64),('created',initial['created']+1)]:
            final=challenge('final',initial);final[name]=value
            if name=='created':final['expires']=value+15000
            self.assertEqual(self.call(final)[0],409,name)
        final=challenge('final',initial);final['nonce']=initial['nonce'];self.assertEqual(self.call(final)[0],409)
        self.assertEqual(self.rec.retirement_phases,{'initial'})
    def test_shared_mailbox_blocks_cross_capability_without_consuming_retirement(self):
        old=challenge(retirement=False);answers=[]
        thread=threading.Thread(target=lambda:answers.append(self.call(old)));thread.start();deadline=time.monotonic()+2
        while self.rec.recovery_mailbox.empty() and time.monotonic()<deadline:time.sleep(.002)
        self.assertFalse(self.rec.recovery_mailbox.empty())
        self.assertEqual(self.call(challenge())[0],409);self.assertFalse(self.rec.retirement_seen);self.assertIsNone(self.rec.retirement_attempt)
        self.rec.service_recovery_witness(lambda c:{'TEST_COLLECTOR_NOT_MAYA':True});thread.join(4);self.assertFalse(thread.is_alive());self.assertEqual(answers[0][0],200)
    def test_timeout_consumes_once_and_never_signs_late(self):
        c=challenge();self.assertEqual(self.call(c)[0],409);called=[]
        self.rec.service_recovery_witness(lambda value:called.append(value));self.assertFalse(called)
        self.assertEqual(self.call(c)[0],409);self.assertEqual(self.rec.retirement_phases,{'initial'})
    def test_current_loaded_guard_covers_new_validator(self):
        state=self.state();recovery._verify_loaded_code(state,self.rec)
        with patch.object(recovery,'validate_retirement_challenge',lambda c,now=None:c):
            with self.assertRaisesRegex(ValueError,'MACHINE_RUNTIME_SOURCE_HOLD'):recovery._verify_loaded_code(state,self.rec)
    def test_real_collector_signs_echo_in_own_python_process_with_synthetic_timer_NOT_MAYA(self):
        state=self.state();c=challenge();status,value=self.complete(c,lambda v:recovery.collect_machine_witness(v,state,self.rec))
        self.assertEqual(status,200);p=value['payload'];self.assertEqual(p['format'],'mesh-scout-machine-idle/v1')
        for name,expected in c.items():
            if name!='format':self.assertEqual(p[name],expected,name)
        self.assertEqual(p['pid'],os.getpid());self.assertEqual(p['listenerOwnerPid'],os.getpid());self.assertEqual(p['port'],self.rec.server.server_port)
        self.assertEqual(value['mac'],hmac.new(TOKEN.encode(),('mesh-scout-machine-idle/v1\n'+json.dumps(p,sort_keys=True,separators=(',',':'),ensure_ascii=False)).encode(),hashlib.sha256).hexdigest())
        self.assertTrue(p['timer']);self.assertTrue(p['threadAlive']);self.assertEqual(p['queue'],0)
    def test_collector_refuses_non_main_thread_and_busy_state(self):
        c=challenge();errors=[]
        def run():
            try:recovery.collect_machine_witness(c,{},self.rec)
            except ValueError as exc:errors.append(str(exc))
        t=threading.Thread(target=run);t.start();t.join();self.assertEqual(errors,['MACHINE_MAIN_THREAD_HOLD'])
        state=self.state();state['busy']='synthetic busy marker'
        with self.assertRaisesRegex(ValueError,'MACHINE_RECEIVER_NOT_IDLE_HOLD'):recovery.collect_machine_witness(c,state,self.rec)
    def test_unchanged_collector_body_and_old_guard_ast(self):
        import ast
        old=ast.parse((HERE/'base/mesh_scout_recovery.py').read_text())
        new=ast.parse((HERE/'mesh_scout_recovery.py').read_text())
        funcs=lambda tree:{n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
        a,b=funcs(old),funcs(new)
        for name in ('collect_machine_witness','_listener_owner','_process_created','_code_at'):
            self.assertEqual(ast.dump(a[name],include_attributes=False),ast.dump(b[name],include_attributes=False),name)
        self.assertEqual(ast.dump(ast.Module(body=a['validate_challenge'].body,type_ignores=[]),include_attributes=False),ast.dump(ast.Module(body=b['validate_challenge'].body[1:],type_ignores=[]),include_attributes=False))

if __name__=='__main__':unittest.main(verbosity=2)

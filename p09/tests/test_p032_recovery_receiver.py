"""G1 changed-boundary units: isolated ephemeral Receiver, no Maya/17556/imports.
Transport positive uses an explicitly named TEST COLLECTOR; real MTimer QA is separate.
"""
import hashlib,http.client,json,queue,sys,threading,time,types,unittest,uuid
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]/'payload'/'maya';sys.path.insert(0,str(ROOT))
import mesh_scout_receiver as transport
import mesh_scout_recovery as recovery
ORIGIN='chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi';TOKEN='qa-recovery-test-key-000000000000000000000000000000'
def challenge(phase='initial',base=None):
 now=int(time.time()*1000)
 c={'format':'mesh-scout-machine-idle-challenge/v1','requestId':str(uuid.uuid4()),'nonce':str(uuid.uuid4()),'attemptId':str(uuid.uuid4()),'operation':str(uuid.uuid4()),'phase':phase,'sessionId':recovery.TARGET,'payloadSHA':recovery.PAYLOAD,'rowSHA':recovery.ROW,'dbSHA':recovery.DB,'backupSHA':recovery.BACKUP,'preparedDBSHA':'1'*64,'originalControlSHA':'2'*64,'candidateSHA':'3'*64,'currentStatusSHA':'4'*64,'statusOwnProperty':False,'receiverPins':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in recovery.PINS},'created':now,'expires':now+15000}
 if base:
  for k in ('attemptId','operation','preparedDBSHA','candidateSHA'):c[k]=base[k]
 return c
class RecoveryTests(unittest.TestCase):
 def setUp(self):
  self.rec=transport.Receiver(ORIGIN,TOKEN,port=0);self.expirations=0
  self.rec.expire=lambda:setattr(self,'expirations',self.expirations+1)
 def tearDown(self):self.rec.close()
 def call(self,path,body=None,method='POST',headers=None):
  conn=http.client.HTTPConnection('127.0.0.1',self.rec.server.server_port,timeout=5);h={'Origin':ORIGIN,'Authorization':'Bearer '+TOKEN,'Content-Type':'application/json'};h.update(headers or {});conn.request(method,path,json.dumps(body or {}).encode(),h);r=conn.getresponse();value=json.loads(r.read());code=r.status;conn.close();return code,value
 def test_closed_auth_method_query_schema_expiry_no_expire_or_jobs(self):
  for path in ['/v1/recovery/idle-witness?x=1','/v1/recovery/idle-witness/','/v1/recovery/idle-witness-extra']:
   self.assertEqual(self.call(path)[0],404)
  self.assertEqual(self.call('/v1/recovery/idle-witness',method='GET')[0],405)
  self.assertEqual(self.call('/v1/recovery/idle-witness',headers={'Origin':'https://foreign.invalid'})[0],403)
  self.assertEqual(self.call('/v1/recovery/idle-witness',headers={'Authorization':'Bearer wrong'})[0],403)
  c=challenge();c['extra']='not-a-script';self.assertEqual(self.call('/v1/recovery/idle-witness',c)[0],409)
  c=challenge();c['created']-=16000;c['expires']-=16000;self.assertEqual(self.call('/v1/recovery/idle-witness',c)[0],409)
  self.assertEqual(self.expirations,0);self.assertFalse(self.rec.jobs);self.assertFalse(self.rec.uploads)
 def test_mailbox_main_thread_TEST_collector_single_use_and_activity_epoch(self):
  c=challenge();answer=[];worker=threading.Thread(target=lambda:answer.append(self.call('/v1/recovery/idle-witness',c)));worker.start()
  deadline=time.monotonic()+2
  while self.rec.recovery_mailbox.empty() and time.monotonic()<deadline:time.sleep(.005)
  self.assertTrue(self.rec.service_recovery_witness(lambda value:{'TEST_COLLECTOR_NOT_MAYA':True}));worker.join(3)
  self.assertEqual(answer[0],(200,{'TEST_COLLECTOR_NOT_MAYA':True}));self.assertEqual(self.expirations,0)
  self.assertEqual(self.call('/v1/recovery/idle-witness',c)[0],409)
  before=self.rec.recovery_activity_epoch;self.assertEqual(self.call('/v1/health')[0],200);self.assertEqual(self.rec.recovery_activity_epoch,before+1)
 def test_mainthread_timeout_is_single_use_no_late_witness(self):
  c=challenge();code,_=self.call('/v1/recovery/idle-witness',c);self.assertEqual(code,409);called=[]
  self.rec.service_recovery_witness(lambda c:called.append(c));self.assertFalse(called);self.assertEqual(self.call('/v1/recovery/idle-witness',c)[0],409);self.assertEqual(self.expirations,0)
 def test_closed_challenge_integer_presence_and_fixed_original_pins(self):
  for name,value in [('statusOwnProperty',None),('created',True),('sessionId',str(uuid.uuid4())),('payloadSHA','0'*64),('receiverPins',{})]:
   c=challenge();c[name]=value
   with self.assertRaises(ValueError):recovery.validate_challenge(c)
 def test_loaded_runtime_anchors_reject_stale_instance_and_HTTP_handler(self):
  import mesh_scout_maya as maya
  code=recovery._code_at(compile((ROOT/'mesh_scout_maya.py').read_bytes(),str(ROOT/'mesh_scout_maya.py'),'exec',dont_inherit=True,optimize=0),('start','dispatch'))
  def cell(value):return (lambda:value).__closure__[0]
  values={'generation':1,'rec':self.rec}
  dispatch=types.FunctionType(code,maya.__dict__,closure=tuple(cell(values[n]) for n in code.co_freevars));state={'timer_callback':dispatch}
  recovery._verify_loaded_code(state,self.rec)
  with self.assertRaises(ValueError):recovery._verify_loaded_code(state,types.SimpleNamespace())
  original=self.rec.server.RequestHandlerClass
  class StaleHandler(original):
   def dispatch(self):pass
  self.rec.server.RequestHandlerClass=StaleHandler
  with self.assertRaises(ValueError):recovery._verify_loaded_code(state,self.rec)
 def test_collector_rejects_non_main_thread_before_signing(self):
  errors=[]
  def work():
   try:recovery.collect_machine_witness(challenge(),{},self.rec)
   except ValueError as e:errors.append(str(e))
  t=threading.Thread(target=work);t.start();t.join();self.assertEqual(errors,['MACHINE_MAIN_THREAD_HOLD'])
 def test_runtime_same_file_spelling_and_foreign_path_rejection(self):
  # Real Windows imports may use / and \\ interchangeably in co_filename.
  # Keep the complete code and line-table comparison for every anchor.
  import os,tempfile
  import mesh_scout_maya as maya
  compiled=compile((ROOT/'mesh_scout_maya.py').read_bytes(),str(ROOT/'mesh_scout_maya.py'),'exec',dont_inherit=True,optimize=0)
  code=recovery._code_at(compiled,('start','dispatch'))
  def cell(value):return (lambda:value).__closure__[0]
  values={'generation':1,'rec':self.rec}
  dispatch=types.FunctionType(code,maya.__dict__,closure=tuple(cell(values[n]) for n in code.co_freevars))
  state={'timer_callback':dispatch}
  fn=recovery.validate_challenge
  original=fn.__code__
  source=Path(recovery.__file__).resolve()
  if os.name=='nt':
   alias=str(source).replace('\\','/')
   if alias==str(source):alias=str(source).replace('/','\\')
  else:
   alias=str(source.parent/'..'/source.parent.name/source.name)
  self.assertNotEqual(alias,str(source))
  self.assertTrue(os.path.samefile(alias,source))
  try:
   fn.__code__=original.replace(co_filename=alias)
   recovery._verify_loaded_code(state,self.rec)
   with tempfile.TemporaryDirectory() as tmp:
    foreign=Path(tmp)/source.name
    foreign.write_bytes(source.read_bytes())
    self.assertFalse(os.path.samefile(foreign,source))
    fn.__code__=original.replace(co_filename=str(foreign))
    with self.assertRaisesRegex(ValueError,'MACHINE_RUNTIME_SOURCE_HOLD'):
     recovery._verify_loaded_code(state,self.rec)
    fn.__code__=original.replace(co_filename=str(Path(tmp)/'missing.py'))
    with self.assertRaisesRegex(ValueError,'MACHINE_RUNTIME_SOURCE_HOLD'):
     recovery._verify_loaded_code(state,self.rec)
   fn.__code__=original.replace(co_consts=original.co_consts+('SOURCE_TAMPER',))
   with self.assertRaisesRegex(ValueError,'MACHINE_RUNTIME_SOURCE_HOLD'):
    recovery._verify_loaded_code(state,self.rec)
  finally:
   fn.__code__=original
 def test_runtime_cohort_pins_exact_maya_bytes(self):
  manifest=json.loads((ROOT.parent/'extension'/'recovery-machine-cohort.json').read_text())
  self.assertEqual(manifest['format'],'mesh-scout-machine-recovery-cohort/v1')
  self.assertEqual(set(manifest['receiverFiles']),set(recovery.PINS))
  for name,expected in manifest['receiverFiles'].items():
   with self.subTest(file=name):
    self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),expected)

if __name__=='__main__':unittest.main()

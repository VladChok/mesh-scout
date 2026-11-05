"""Source-only probe tests: no Maya or primary receiver access."""
import hashlib,hmac,json,os,queue,runpy,socket,sys,threading,time,types,unittest
from pathlib import Path
PROBE=Path(__file__).resolve().parents[1]/'payload/extension/recovery-probe.py'
class RecoveryProbeTests(unittest.TestCase):
 def setUp(self):self.m=runpy.run_path(str(PROBE))
 def test_python_js_canonical_hmac_golden(self):
  payload={'timer':True,'processCreated':'134067744000000000','observedAt':1794000000123,'busy':False,'pid':42,'nonce':'golden-nonce','format':'mesh-scout-recovery-idle/v1'}
  self.assertEqual(self.m['sign_idle'](payload,'qa-golden-key-32-characters-0000000000'),'06172591e439e9ce80edfea9cac3c36f01b2a34529d8fee3f8d93af7dd8fb64d')
 @unittest.skipUnless(os.name=='nt','Windows read-only OS API')
 def test_own_process_creation_and_owned_ephemeral_listener(self):
  self.assertGreater(int(self.m['_process_created']()),0)
  with socket.socket() as sock:
   sock.bind(('127.0.0.1',0));sock.listen();port=sock.getsockname()[1];self.assertNotIn(port,(17553,17556));self.assertEqual(self.m['_listener_owner'](port),os.getpid())
 def test_unknown_receiver_job_status_never_counts_as_idle(self):
  receiver=types.SimpleNamespace(server=types.SimpleNamespace(server_port=17556),lock=threading.RLock(),uploads={},queue=queue.Queue(),jobs={'qa-only':{'status':'unknown'}},thread=types.SimpleNamespace(is_alive=lambda:True),origin='chrome-extension://'+'a'*32,token='qa-key-never-primary-00000000000000')
  fake=types.SimpleNamespace(_STATE={'receiver':receiver,'pending_receiver':None,'ready':queue.Queue(),'busy':None,'timer':1,'timer_callback':object(),'enabled':True})
  now=int(time.time()*1000);challenge={k:'qa' for k in ('nonce','operation','candidateSHA','sessionId','payloadSHA','rowSHA','dbSHA','statusSHA','currentStatusSHA','backupSHA')};challenge.update(format='mesh-scout-recovery-challenge/v1',sessionId=self.m['TARGET'],mode='archive',probeSHA=hashlib.sha256(PROBE.read_bytes()).hexdigest(),created=now-100,expires=now+1000)
  fn=self.m['collect_attestation'];scope=fn.__globals__;scope['_listener_owner']=lambda port:os.getpid();scope['_process_created']=lambda:'134067744000000000'
  prior=sys.modules.get('mesh_scout_maya');sys.modules['mesh_scout_maya']=fake
  try:
   with self.assertRaisesRegex(RuntimeError,'RECEIVER_NOT_IDLE'):fn(challenge)
  finally:
   if prior is None:sys.modules.pop('mesh_scout_maya',None)
   else:sys.modules['mesh_scout_maya']=prior
if __name__=='__main__':unittest.main()

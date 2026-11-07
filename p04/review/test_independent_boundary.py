"""Reviewer-owned adversarial source checks; mocked runner is not native evidence."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from uuid import uuid4

P04 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P04))
sys.path.insert(0, str(P04.parent / 'p09' / 'payload' / 'maya'))
import adapter


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=P04 / 'review')
        self.root = Path(self.temp.name)
        self.jid, self.sid = str(uuid4()), str(uuid4())
        self.job = self.root / self.jid
        self.job.mkdir()
        source = b'original owned fixture bytes'
        self.sha = hashlib.sha256(source).hexdigest()
        (self.job / 'payload.glb').write_bytes(source)
        self.record = dict(job_id=self.jid, status='done', result='PARTIAL',
            clean_maya=True, clean_status='CLEAN_PASS', clean_delivered=True,
            rollback={'status':'NOT_REQUIRED'}, payload_sha256=self.sha,
            originals_dir=str(self.job), model_path=str(self.job / 'payload.glb'),
            files=[dict(path='payload.glb',size=len(source),sha256=self.sha)],
            review_provenance=dict(schema='mesh-scout-review/v1',session_id=self.sid,
                engine='webglripper-1.3.2',selected_indices=[0],selected_names=['Owned'],
                selected_count=1,triangles=12,texture_count=0))
        self.receiver = type('Receiver', (), {})()
        self.receiver.import_root = str(self.root)
        self.receiver.lock = threading.RLock()
        self.receiver.jobs = {self.jid:self.record}
        self.clock = [1.0]
        self.ledger = adapter.Ledger(self.receiver, now=lambda:self.clock[0],ttl=20)
        self.write()
        self.request = dict(session_id=self.sid,job_uuid=self.jid,source_glb_sha256=self.sha)

    def tearDown(self):
        self.temp.cleanup()

    def write(self):
        (self.job / 'receipt.json').write_bytes(json.dumps(self.record,ensure_ascii=False,indent=2).encode('utf8'))

    def ready(self):
        self.ledger.observe_terminal(self.jid)
        bound = self.ledger.resolve(self.request)
        return dict(self.request,receipt_sha256=bound['receipt_sha256'])

    def assertHold(self,call,code=None):
        with self.assertRaises(ValueError) as caught:
            call()
        if code:
            self.assertEqual(str(caught.exception),code)
        else:
            self.assertTrue(str(caught.exception).startswith('HOLD_'))

    def test_disk_receipt_does_not_grant_authority(self):
        self.assertHold(lambda:self.ledger.resolve(self.request),'HOLD_NO_LOCAL_LEDGER')

    def test_terminal_clean_partial_is_not_topology_acceptance(self):
        request=self.ready()
        bound=self.ledger.resolve(request,receipt=True)
        self.assertEqual(bound['import_status'],'CLEAN_PASS')
        self.assertEqual(bound['import_result'],'PARTIAL')
        self.assertEqual(bound['topology_acceptance'],'NOT_VERIFIED')

    def test_raw_never_becomes_clean(self):
        self.record.update(maya_mode='raw_preserve',clean_maya=False,raw_status='RAW_IMPORTED_WITH_WARNINGS',raw_delivered=True)
        self.record.pop('clean_status'); self.write()
        self.assertEqual(self.ledger.resolve(self.ready(),receipt=True)['import_status'],'RAW_IMPORTED_WITH_WARNINGS')

    def test_queued_unknown_hold_and_unconfirmed_rollback(self):
        for status in ('queued','uploading','unknown','cancelled','error'):
            self.record['status']=status; self.write()
            self.assertHold(lambda:self.ledger.observe_terminal(self.jid),'HOLD_TERMINAL')
        self.record['status']='done';self.record['rollback']['status']='UNKNOWN';self.write()
        self.assertHold(lambda:self.ledger.observe_terminal(self.jid),'HOLD_TERMINAL')

    def test_exact_receipt_byte_pin(self):
        request=self.ready()
        path=self.job / 'receipt.json'
        path.write_bytes(path.read_bytes()+b'\n')
        self.assertHold(lambda:self.ledger.resolve(request,receipt=True),'HOLD_CHANGED_RECEIPT')

    def test_substituted_original_and_mutated_selection(self):
        request=self.ready()
        original=(self.job / 'payload.glb').read_bytes()
        (self.job / 'payload.glb').write_bytes(b'different source')
        self.assertHold(lambda:self.ledger.resolve(request,receipt=True),'HOLD_ORIGINAL_SHA')
        (self.job / 'payload.glb').write_bytes(original)
        self.record['review_provenance']['selected_indices']=[1];self.write()
        self.assertHold(lambda:self.ledger.resolve(request,receipt=True),'HOLD_CHANGED_RECEIPT')

    def test_browser_cannot_choose_path_command_or_substitute_identity(self):
        request=self.ready()
        for field in ('path','command','profile','approval','output'):
            self.assertHold(lambda:self.ledger.resolve(dict(request,**{field:'repair'}),receipt=True),'HOLD_WIRE')
        for field,value in [('job_uuid',str(uuid4())),('session_id',str(uuid4())),('source_glb_sha256','0'*64),('receipt_sha256','0'*64)]:
            self.assertHold(lambda:self.ledger.resolve(dict(request,**{field:value}),receipt=True))

    def test_wrong_registered_root_and_missing_original(self):
        self.record['model_path']=str(self.root/'wrong'/'payload.glb');self.write()
        self.assertHold(lambda:self.ledger.observe_terminal(self.jid),'HOLD_ORIGINAL_ROOT')
        self.record['model_path']=str(self.job/'payload.glb');self.write()
        (self.job/'payload.glb').unlink()
        with self.assertRaises(OSError):self.ledger.observe_terminal(self.jid)

    def test_expiry_not_refreshed_by_repeated_terminal_callback(self):
        request=self.ready();self.clock[0]=19
        self.ledger.observe_terminal(self.jid);self.clock[0]=22
        self.assertHold(lambda:self.ledger.resolve(request,receipt=True),'HOLD_EXPIRED_RECEIPT')

    def test_ambiguous_duplicate_session_revokes_first(self):
        request=self.ready();other=str(uuid4());folder=self.root/other;folder.mkdir()
        record=copy.deepcopy(self.record);record.update(job_id=other,originals_dir=str(folder),model_path=str(folder/'payload.glb'))
        (folder/'payload.glb').write_bytes((self.job/'payload.glb').read_bytes())
        (folder/'receipt.json').write_text(json.dumps(record),encoding='utf8')
        self.receiver.jobs[other]=record
        self.assertHold(lambda:self.ledger.observe_terminal(other),'HOLD_DUPLICATE_SESSION')
        self.assertHold(lambda:self.ledger.resolve(request,receipt=True),'HOLD_DUPLICATE_SESSION')

    def test_singleflight_cancel_and_no_hidden_retry(self):
        request=self.ready();started=threading.Event();release=threading.Event();calls=[]
        def runner(binding,cancel):
            calls.append(binding);started.set();release.wait(3)
            return {'status':'HOLD'}
        service=adapter.Companion(self.ledger,runner)
        self.assertEqual(service.handle('status',self.request)['status'],'READY')
        self.assertEqual(calls,[])
        self.assertHold(lambda:service.handle('repair',request),'HOLD_OPERATION')
        service.handle('inspect',request);self.assertTrue(started.wait(2))
        self.assertHold(lambda:service.handle('inspect',request),'HOLD_BUSY')
        self.assertEqual(service.handle('cancel',request)['reason'],'HOLD_CANCEL_PENDING')
        release.set()
        for _ in range(100):
            if service.active is None:break
            time.sleep(.01)
        self.assertEqual(service.handle('status',self.request)['reason'],'HOLD_CANCELLED')
        self.assertHold(lambda:service.handle('inspect',request),'HOLD_ALREADY_ATTEMPTED')
        self.assertEqual(len(calls),1)

    def test_active_cancel_remains_possible_after_receipt_expiry(self):
        request=self.ready();started=threading.Event();release=threading.Event()
        def runner(binding,cancel):
            started.set();release.wait(3)
            return {'status':'HOLD'}
        service=adapter.Companion(self.ledger,runner)
        self.clock[0]=20
        service.handle('inspect',request);self.assertTrue(started.wait(2))
        self.clock[0]=22
        try:
            result=service.handle('cancel',request)
            self.assertEqual(result['reason'],'HOLD_CANCEL_PENDING')
            self.assertTrue(service.active['cancel'].is_set())
        finally:
            release.set()
            for _ in range(100):
                if service.active is None:break
                time.sleep(.01)

    def test_verified_mapping_never_retains_hold_reason(self):
        request=self.ready()
        proof=dict(status='DIAGNOSTIC_VERIFIED',job_id='a'*32,source_sha256=self.sha,
            asset_acceptance='NOT_VERIFIED',eligible_repairs=[],images=31,
            inspection_sha256='1'*64,diagnostic_sha256='2'*64,manifest_sha256='3'*64,
            summary=dict(schema='mesh-scout-forge-summary/v1',source={'vertices':24,'triangles':12,'texture_count':1},comparison={'uv':'VERIFIED_CORNERS'},issues={'count':0,'codes':[],'codes_complete':True}))
        service=adapter.Companion(self.ledger,lambda binding,cancel:proof)
        service.handle('inspect',request)
        for _ in range(100):
            if service.active is None:break
            time.sleep(.01)
        result=service.handle('status',self.request)
        self.assertEqual(result['status'],'PASS')
        self.assertNotIn('reason',result)

    def test_missing_structured_report_cannot_become_pass(self):
        request=self.ready()
        proof=dict(status='DIAGNOSTIC_VERIFIED',job_id='a'*32,source_sha256=self.sha,
            asset_acceptance='NOT_VERIFIED',eligible_repairs=[],images=31,
            inspection_sha256='1'*64,diagnostic_sha256='2'*64,manifest_sha256='3'*64)
        service=adapter.Companion(self.ledger,lambda binding,cancel:proof)
        service.handle('inspect',request)
        for _ in range(100):
            if service.active is None:break
            time.sleep(.01)
        result=service.handle('status',self.request)
        self.assertEqual(result['status'],'HOLD')
        self.assertEqual(result['reason'],'HOLD_REPORT_SUMMARY')

if __name__=='__main__':unittest.main(verbosity=2)

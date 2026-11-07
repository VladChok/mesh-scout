"""Fresh-job and control-channel tests; actual listeners are ephemeral, never primary."""
import copy
import json
from pathlib import Path
import queue
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch
from uuid import uuid4

P04=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(P04),str(P04.parent),str(Path(__file__).resolve().parent)]
import adapter
import test_independent_boundary as boundary
from p04.operator_host import bootstrap

class OperatorContext(unittest.TestCase):
    write=boundary.Boundaries.write
    def setUp(self):
        boundary.Boundaries.setUp(self)
        self.receiver.origin='chrome-extension://'+'a'*32;self.receiver.token='review_'+'x'*40
        self.receiver.uploads={};self.receiver.queue=queue.Queue()
        def write(jid):(self.root/jid/'receipt.json').write_text(json.dumps(self.receiver.jobs[jid],indent=2),encoding='utf8')
        self.receiver.write_receipt=write;self.original=write
        self.state={'busy':None,'pending_receiver':None,'ready':queue.Queue()}
        self.valid=True;self.ports=[];self.context=None;self.calls=[]
        def check():
            if not self.valid:raise ValueError('HOLD_OPERATOR_RECEIVER_RESTARTED')
            return True
        self.guard=types.SimpleNamespace(receiver=self.receiver,bridge=types.SimpleNamespace(_STATE=self.state),observer=None,check=check,live=lambda:self.valid,full_check=check)
        self.patches=[patch('ui.maya_panel.close_all',lambda:None)]
        for item in self.patches:item.start()
    def tearDown(self):
        if self.context:
            if self.context.companion.active:self.context.companion.active['cancel'].set()
            for _ in range(300):
                if self.context.companion.active is None:break
                time.sleep(.01)
            self.context.close()
        for item in reversed(self.patches):item.stop()
        boundary.Boundaries.tearDown(self)
    def create(self,runner=None):
        def attach(rec,run,*,port):
            self.ports.append(port)
            service=adapter.attach(rec,run,port=0)
            self.assertNotIn(service.server.server_port,(17553,17556,17557))
            return service
        def default_runner(binding,cancel):self.calls.append(binding);return {'status':'HOLD'}
        with patch.object(bootstrap,'attach',side_effect=attach):self.context=bootstrap.Context({},self.guard,runner or default_runner)
        return self.context
    def fresh(self):
        jid,sid=str(uuid4()),str(uuid4());folder=self.root/jid;folder.mkdir()
        record=copy.deepcopy(self.record);record.update(job_id=jid,originals_dir=str(folder),model_path=str(folder/'payload.glb'))
        record['review_provenance']['session_id']=sid
        (folder/'payload.glb').write_bytes((self.job/'payload.glb').read_bytes())
        self.receiver.jobs[jid]=record;self.receiver.write_receipt(jid)
        wire={'session_id':sid,'job_uuid':jid,'source_glb_sha256':self.sha}
        ready=self.context.companion.handle('status',wire)
        return dict(wire,receipt_sha256=ready['receipt_sha256'])
    def test_old_terminal_rewrite_cannot_create_authority(self):
        context=self.create();self.receiver.write_receipt(self.jid)
        self.assertEqual(context.companion.ledger.rows,{})
        with self.assertRaisesRegex(ValueError,'HOLD_NO_LOCAL_LEDGER'):context.companion.handle('status',self.request)
        self.assertEqual(self.ports,[17557]);self.assertEqual(self.calls,[])
    def test_only_new_terminal_callback_becomes_ready_and_never_auto_inspects(self):
        context=self.create();wire=self.fresh()
        self.assertEqual(context.companion.handle('status',{k:wire[k] for k in adapter.WIRE})['status'],'READY')
        self.assertEqual(self.calls,[]);self.assertIsNone(context.companion.active)
    def test_inflight_job_or_upload_refuses_before_listener_creation(self):
        for mutate,restore in [(lambda:self.receiver.uploads.update({'pending':{}}),lambda:self.receiver.uploads.clear()),(lambda:self.record.update(status='queued'),lambda:self.record.update(status='done'))]:
            mutate()
            try:
                with patch.object(bootstrap,'attach') as attach:
                    with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_RECEIVER_BUSY'):bootstrap.Context({},self.guard,lambda *_:None)
                    attach.assert_not_called()
            finally:restore()
    def test_restart_blocks_new_work_but_preserves_exact_active_cancel(self):
        started=threading.Event();release=threading.Event()
        def runner(binding,cancel):started.set();release.wait(3);return {'status':'HOLD'}
        context=self.create(runner);wire=self.fresh();context.companion.handle('inspect',wire);self.assertTrue(started.wait(1))
        self.valid=False
        try:
            reply=context.companion.handle('cancel',wire)
            self.assertEqual(reply['reason'],'HOLD_CANCEL_PENDING');self.assertTrue(context.companion.active['cancel'].is_set())
            with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_RECEIVER_RESTARTED'):context.companion.handle('status',self.request)
        finally:release.set()
    def test_fixed_port_bind_failure_never_falls_back_or_mutates_receiver(self):
        with patch.object(bootstrap,'attach',side_effect=OSError('controlled busy port')) as attach:
            with self.assertRaises(OSError):bootstrap.Context({},self.guard,lambda *_:None)
        self.assertEqual(attach.call_args.kwargs,{'port':17557})
        self.assertIs(self.receiver.write_receipt,self.original);self.assertFalse(hasattr(self.receiver,'_p04_companion'))

if __name__=='__main__':unittest.main(verbosity=2)

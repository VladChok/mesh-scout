"""Reviewer-only UI authority/race tests. No Maya, GUI or native success claim."""
from pathlib import Path
import sys
import threading
import time
import unittest
from uuid import uuid4

P04=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P04));sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_independent_boundary as boundary
import adapter
from ui.controller import Controller,report_text

class UIController(unittest.TestCase):
    write=boundary.Boundaries.write
    ready=boundary.Boundaries.ready
    def setUp(self):
        boundary.Boundaries.setUp(self)
        self.calls=[];self.live=True
        def runner(binding,cancel):self.calls.append(binding);return {'status':'HOLD'}
        self.companion=adapter.Companion(self.ledger,runner)
        self.controller=Controller(self.companion,receiver_live=lambda:self.live)
    def tearDown(self):
        if self.companion.active:self.companion.active['cancel'].set()
        for _ in range(200):
            if self.companion.active is None and not self.controller.working:break
            time.sleep(.01)
        boundary.Boundaries.tearDown(self)
    def settle(self):
        worker=self.controller.worker
        if worker:worker.join(3)
        self.assertFalse(self.controller.working)
        return self.controller.snapshot()
    def test_no_receipt_or_job_adoption_by_ui_refresh(self):
        self.controller.refresh();state=self.settle()
        self.assertEqual(state['rows'],[]);self.assertEqual(self.ledger.rows,{})
        self.assertFalse(state['can_inspect']);self.assertEqual(self.calls,[])
    def test_live_terminal_only_enables_explicit_action(self):
        self.ready();self.controller.refresh();state=self.settle()
        self.assertTrue(state['can_inspect']);self.assertEqual(self.calls,[])
        self.assertEqual(state['selected'],self.jid)
        self.live=False;self.controller.refresh();state=self.settle()
        self.assertFalse(state['can_inspect']);self.assertEqual(self.calls,[])
    def test_arbitrary_job_cannot_replace_ledger_selection(self):
        self.ready();self.controller.refresh();self.settle()
        with self.assertRaisesRegex(ValueError,'HOLD_UI_SELECTION'):self.controller.select(str(uuid4()))
        self.assertEqual(self.controller.selected,self.jid);self.assertEqual(self.calls,[])
    def test_backend_rechecks_original_after_enabled_ui(self):
        self.ready();self.controller.refresh();self.settle()
        (self.job/'payload.glb').write_bytes(b'changed after refresh')
        self.controller.inspect();state=self.settle()
        self.assertEqual(state['status'],'HOLD');self.assertEqual(state['reason'],'HOLD_ORIGINAL_SHA')
        self.assertEqual(self.calls,[])
    def test_pending_inspect_blocks_teardown_before_companion_active(self):
        self.ready();self.controller.refresh();self.settle()
        entered=threading.Event();release=threading.Event()
        def live():entered.set();release.wait(2);return True
        self.controller.receiver_live=live
        try:
            self.controller.inspect();self.assertTrue(entered.wait(1))
            self.assertIsNone(self.companion.active)
            with self.assertRaisesRegex(ValueError,'HOLD_UI_BUSY'):self.controller.close()
        finally:release.set()
        self.settle()
    def test_active_cancel_survives_ttl_and_receiver_disconnect(self):
        request=self.ready();entered=threading.Event();release=threading.Event()
        def runner(binding,cancel):entered.set();release.wait(3);return {'status':'HOLD'}
        self.companion.runner=runner;self.companion.handle('inspect',request);self.assertTrue(entered.wait(1))
        self.live=False;self.clock[0]=22
        try:
            self.controller.refresh();state=self.settle()
            self.assertTrue(state['can_cancel']);self.assertFalse(state['can_inspect'])
            self.controller.cancel();self.settle();self.assertTrue(self.companion.active['cancel'].is_set())
        finally:release.set()
    def test_unknown_fields_in_report_are_not_measured_zero(self):
        result={'status':'PASS','import_status':'RAW_IMPORTED_WITH_WARNINGS','summary':{'schema':'mesh-scout-forge-summary/v1','source':{},'comparison':{}},'images':30,
            'job_uuid':self.jid,'source_glb_sha256':self.sha,'receipt_sha256':'a'*64,'inspection_sha256':'b'*64,'diagnostic_sha256':'c'*64,'manifest_sha256':'d'*64}
        text=report_text(result)
        self.assertIn('Замечания сканирования: NOT_VERIFIED',text)
        self.assertNotIn('Вершины: 0',text);self.assertNotIn('Замечания сканирования: 0',text)
        self.assertNotIn('C:/',text)

if __name__=='__main__':unittest.main(verbosity=2)

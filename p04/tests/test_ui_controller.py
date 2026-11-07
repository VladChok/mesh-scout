"""Async UI trust/state checks; synthetic proofs here do not claim native GUI QA."""
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from test_adapter import Fixture
from adapter import Companion
from ui.controller import Controller, report_text


class UIControllerTests(Fixture):
    def settle(self, controller):
        until = time.monotonic() + 3
        while controller.working and time.monotonic() < until:
            time.sleep(.005)
        self.assertFalse(controller.working)

    def controller(self, runner=None):
        companion = Companion(self.ledger, runner or (lambda binding, _:self.proof(binding['source_glb_sha256'])))
        return Controller(companion, receiver_live=lambda:True)

    def test_no_disk_or_receiver_job_adoption_and_no_automatic_inspect(self):
        self.job()  # Valid-looking disk+receiver record still has no observer authority.
        controller = self.controller()
        controller.refresh(); self.settle(controller)
        state = controller.snapshot()
        self.assertEqual(state['status'],'NO_RECEIPT'); self.assertEqual(state['rows'],[])
        self.assertFalse(state['can_inspect']); self.assertIsNone(controller.companion.active)
        with self.assertRaisesRegex(ValueError,'HOLD_UI_INSPECT_DISABLED'):
            controller.inspect()

    def test_exact_new_terminal_explicit_inspect_and_truthful_report(self):
        wire = self.job(mode='raw_preserve'); self.bound(wire)
        thread_ids = []
        def runner(binding, cancel):
            thread_ids.append(threading.get_ident())
            return self.proof(binding['source_glb_sha256'])
        controller = self.controller(runner)
        controller.refresh(); self.settle(controller)
        self.assertEqual(controller.snapshot()['selected'],wire['job_uuid'])
        self.assertTrue(controller.snapshot()['can_inspect'])
        controller.inspect(); self.settle(controller); self.wait(controller.companion)
        controller.refresh(); self.settle(controller)
        result = controller.snapshot()['result']
        self.assertEqual(result['status'],'PASS'); self.assertNotIn(threading.get_ident(),thread_ids)
        text = report_text(result)
        self.assertIn('RAW_IMPORTED_WITH_WARNINGS',text); self.assertIn('Вершины: 24',text)
        self.assertIn('NOT_VERIFIED',text); self.assertIn(result['receipt_sha256'],text)
        self.assertNotIn(str(self.root),text)

    def test_multiple_jobs_require_explicit_selection_and_arbitrary_selection_holds(self):
        first=self.job(); self.bound(first); second=self.job(); self.bound(second)
        controller = self.controller(); controller.refresh(); self.settle(controller)
        self.assertIsNone(controller.snapshot()['selected'])
        self.assertFalse(controller.snapshot()['can_inspect'])
        with self.assertRaisesRegex(ValueError,'HOLD_UI_SELECTION'):
            controller.select(str(uuid4()))
        controller.select(second['job_uuid']); self.settle(controller)
        self.assertEqual(controller.snapshot()['selected'],second['job_uuid'])

    def test_active_cancel_survives_expiry_and_receiver_disconnect(self):
        wire=self.job(); self.bound(wire)
        def runner(binding,cancel):
            cancel.wait(2); return self.proof(binding['source_glb_sha256'])
        controller=self.controller(runner); connected=[True]; controller.receiver_live=lambda:connected[0]
        controller.refresh(); self.settle(controller); controller.inspect(); self.settle(controller)
        connected[0]=False; self.clock[0]=22
        controller.refresh(); self.settle(controller)
        self.assertFalse(controller.snapshot()['connected']); self.assertTrue(controller.snapshot()['can_cancel'])
        controller.cancel(); self.settle(controller); self.wait(controller.companion)
        self.assertEqual(controller.companion.results[wire['job_uuid']]['status'],'HOLD')

    def test_pending_inspect_cannot_be_teardown_or_selected_away(self):
        wire=self.job(); self.bound(wire); controller=self.controller()
        controller.refresh(); self.settle(controller)
        original=controller.companion.handle; pending=threading.Event(); release=threading.Event()
        def held(operation, request):
            if operation=='inspect':pending.set(); release.wait(2)
            return original(operation, request)
        controller.companion.handle=held
        controller.inspect(); self.assertTrue(pending.wait(1))
        with self.assertRaisesRegex(ValueError,'HOLD_UI_BUSY'):
            controller.close()
        with self.assertRaisesRegex(ValueError,'HOLD_UI_BUSY'):
            controller.select(wire['job_uuid'])
        release.set(); self.settle(controller); self.wait(controller.companion)
        controller.close(); self.assertFalse(controller.refresh())

    def test_receiver_failure_disables_new_inspect_unknown_metrics_stay_unknown(self):
        wire=self.job(); self.bound(wire); controller=self.controller()
        controller.receiver_live=lambda:False
        controller.refresh(); self.settle(controller)
        self.assertFalse(controller.snapshot()['can_inspect'])
        proof=self.proof(wire['source_glb_sha256'])
        proof.update(status='PASS',import_status='CLEAN_PASS',job_uuid=wire['job_uuid'],source_glb_sha256=wire['source_glb_sha256'],receipt_sha256='4'*64)
        proof['summary']={'schema':'mesh-scout-forge-summary/v1','source':{},'comparison':{}}
        text=report_text(proof)
        self.assertNotIn('Вершины:',text); self.assertIn('Замечания сканирования: NOT_VERIFIED',text)

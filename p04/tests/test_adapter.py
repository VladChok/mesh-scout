"""Source trust/transport regressions. Synthetic terminal fixtures are not native QA."""
import copy
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from uuid import uuid4

P04 = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(P04), str(P04.parent / 'p09' / 'payload' / 'maya')]
from adapter import Companion, Ledger, WIRE, attach, digest
from build_overlay import BASE, build, inventory
from pins import verify_release
from process_tree import execute
from server import Service

RC02 = P04.parents[1] / 'rc02-verified'


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='p04-source-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.receiver = types.SimpleNamespace(import_root=self.root, jobs={}, lock=threading.RLock(),
            origin='chrome-extension://' + 'a'*32, token='s'*40)
        self.clock = [1.0]
        self.ledger = Ledger(self.receiver, now=lambda: self.clock[0], ttl=20)

    def job(self, *, mode='clean', status='done', session=None):
        jid, session = str(uuid4()), session or str(uuid4())
        folder = self.root / jid; folder.mkdir()
        source = b'glTF-source-test-fixture-not-native'
        sha = digest(source)
        receipt = dict(job_id=jid, status=status, payload_sha256=sha, originals_dir=str(folder),
            model_path=str(folder / 'payload.glb'), files=[dict(path='payload.glb', size=len(source), sha256=sha)],
            review_provenance=dict(schema='mesh-scout-review/v1', session_id=session, engine='webglripper-1.3.2',
                selected_indices=[2], selected_names=['Owned Fixture'], selected_count=1, triangles=12, texture_count=0),
            rollback={'status': 'NOT_REQUIRED'}, result='PARTIAL', fbx_fidelity='PARTIAL')
        if mode == 'clean':
            receipt.update(clean_maya=True, clean_status='CLEAN_PASS', clean_delivered=True)
        else:
            receipt.update(maya_mode='raw_preserve', raw_status='RAW_IMPORTED_WITH_WARNINGS', raw_delivered=True)
        self.receiver.jobs[jid] = receipt
        (folder / 'payload.glb').write_bytes(source)
        self.write(jid)
        return dict(session_id=session, job_uuid=jid, source_glb_sha256=sha)

    def write(self, jid):
        (self.root / jid / 'receipt.json').write_text(json.dumps(self.receiver.jobs[jid], indent=2), encoding='utf8')

    def bound(self, wire):
        self.ledger.observe_terminal(wire['job_uuid'])
        binding = self.ledger.resolve(wire)
        return {**wire, 'receipt_sha256': binding['receipt_sha256']}

    def proof(self, source):
        return dict(status='DIAGNOSTIC_VERIFIED', source_sha256=source, asset_acceptance='NOT_VERIFIED',
                    eligible_repairs=[], images=30, job_id='c'*32, unavailable={'full_pbr': 'NOT_VERIFIED'},
                    summary={'schema':'mesh-scout-forge-summary/v1','source':{'vertices':24,'triangles':12,'texture_count':1},'comparison':{'uv':'VERIFIED_CORNERS'}},
                    inspection_sha256='1'*64, diagnostic_sha256='2'*64, manifest_sha256='3'*64)

    def wait(self, companion):
        until = time.monotonic() + 3
        while companion.active is not None and time.monotonic() < until:
            time.sleep(.005)
        self.assertIsNone(companion.active)


class LedgerTests(Fixture):
    def test_clean_and_raw_bound_to_exact_receipt_bytes(self):
        for mode, expected in [('clean', 'CLEAN_PASS'), ('raw_preserve', 'RAW_IMPORTED_WITH_WARNINGS')]:
            wire = self.job(mode=mode); request = self.bound(wire)
            binding = self.ledger.resolve(request, receipt=True)
            self.assertEqual(binding['import_status'], expected)
            self.assertEqual(binding['import_result'], 'PARTIAL')
            self.assertEqual(binding['topology_acceptance'], 'NOT_VERIFIED')
            raw = (self.root / wire['job_uuid'] / 'receipt.json').read_bytes()
            self.assertEqual(binding['receipt_sha256'], hashlib.sha256(raw).hexdigest())
            self.assertNotEqual(binding['receipt_sha256'], digest(json.dumps(json.loads(raw)).encode()))

    def test_disk_receipt_never_grants_ledger_authority(self):
        wire = self.job()
        with self.assertRaisesRegex(ValueError, 'HOLD_NO_LOCAL_LEDGER'):
            self.ledger.resolve(wire)

    def test_queued_unknown_hold_and_missing_rollback_cannot_register(self):
        for status in ['queued', 'importing', 'error', 'cancelled', 'unconfirmed']:
            wire = self.job(status=status)
            with self.assertRaisesRegex(ValueError, 'HOLD_TERMINAL'):
                self.ledger.observe_terminal(wire['job_uuid'])
        wire = self.job(); self.receiver.jobs[wire['job_uuid']]['rollback'] = {'status': 'PASS'}; self.write(wire['job_uuid'])
        with self.assertRaisesRegex(ValueError, 'HOLD_TERMINAL'):
            self.ledger.observe_terminal(wire['job_uuid'])

    def test_raw_may_not_claim_clean(self):
        wire = self.job(mode='raw_preserve')
        self.receiver.jobs[wire['job_uuid']]['clean_maya'] = True; self.write(wire['job_uuid'])
        with self.assertRaisesRegex(ValueError, 'HOLD_TERMINAL'):
            self.ledger.observe_terminal(wire['job_uuid'])

    def test_actual_byte_change_same_json_holds(self):
        wire = self.job(); request = self.bound(wire)
        path = self.root / wire['job_uuid'] / 'receipt.json'
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'HOLD_CHANGED_RECEIPT'):
            self.ledger.resolve(request, receipt=True)

    def test_receiver_memory_and_receipt_must_agree(self):
        wire = self.job(); self.bound(wire)
        self.receiver.jobs[wire['job_uuid']]['review_provenance']['selected_names'] = ['Substitute']
        with self.assertRaisesRegex(ValueError, 'HOLD_RECEIVER_RECEIPT'):
            self.ledger.resolve(wire)

    def test_substituted_session_uuid_sha_and_browser_paths_hold(self):
        wire = self.job(); request = self.bound(wire)
        for key, value in [('session_id', str(uuid4())), ('job_uuid', str(uuid4())),
                           ('source_glb_sha256', 'f'*64), ('receipt_sha256', 'e'*64), ('path', 'C:/secret')]:
            bad = {**request, key: value}
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.ledger.resolve(bad, receipt=True)

    def test_duplicate_private_session_revokes_both(self):
        first = self.job(); self.bound(first)
        second = self.job(session=first['session_id'])
        with self.assertRaisesRegex(ValueError, 'HOLD_DUPLICATE_SESSION'):
            self.ledger.observe_terminal(second['job_uuid'])
        with self.assertRaisesRegex(ValueError, 'HOLD_DUPLICATE_SESSION'):
            self.ledger.resolve(first)

    def test_repeated_callback_does_not_extend_expiry(self):
        wire = self.job(); self.bound(wire)
        self.clock[0] = 20; self.ledger.observe_terminal(wire['job_uuid'])
        self.clock[0] = 22
        with self.assertRaisesRegex(ValueError, 'HOLD_EXPIRED_RECEIPT'):
            self.ledger.resolve(wire)

    def test_reparse_or_symlink_source_holds(self):
        wire = self.job(); self.bound(wire)
        path = self.root / wire['job_uuid'] / 'payload.glb'
        other = self.root / 'other.glb'; other.write_bytes(path.read_bytes()); path.unlink()
        try:
            path.symlink_to(other)
        except OSError:
            self.skipTest('symlink permission unavailable; native path checks remain required')
        with self.assertRaisesRegex(ValueError, 'HOLD_LOCAL_PATH'):
            self.ledger.resolve(wire)

    def test_wrong_registered_original_root_and_modified_source_hold(self):
        wire = self.job(); self.bound(wire)
        path = self.root / wire['job_uuid'] / 'payload.glb'; path.write_bytes(b'substituted')
        with self.assertRaisesRegex(ValueError, 'HOLD_ORIGINAL_SHA'):
            self.ledger.resolve(wire)
        wire = self.job(); self.receiver.jobs[wire['job_uuid']]['originals_dir'] = str(self.root); self.write(wire['job_uuid'])
        with self.assertRaisesRegex(ValueError, 'HOLD_ORIGINAL_ROOT'):
            self.ledger.observe_terminal(wire['job_uuid'])


class CompanionTests(Fixture):
    def test_ui_pass_is_only_diagnostic_and_keeps_raw_partial(self):
        wire = self.job(mode='raw_preserve'); request = self.bound(wire)
        companion = Companion(self.ledger, lambda b, _: self.proof(b['source_glb_sha256']))
        companion.handle('inspect', request); self.wait(companion)
        result = companion.handle('status', wire)
        self.assertEqual(result['status'], 'PASS')
        self.assertNotIn('reason', result)
        self.assertEqual(result['summary']['source']['vertices'], 24)
        self.assertEqual(result['import_status'], 'RAW_IMPORTED_WITH_WARNINGS')
        self.assertEqual(result['import_result'], 'PARTIAL')
        self.assertEqual(result['asset_acceptance'], 'NOT_VERIFIED')
        self.assertEqual(result['scope'], 'READ_ONLY_DIAGNOSTIC_ONLY')
        with self.assertRaisesRegex(ValueError, 'HOLD_ALREADY_ATTEMPTED'):
            companion.handle('inspect', request)

    def test_wrong_native_result_unknown_or_exception_never_pass(self):
        for change in [{'source_sha256':'0'*64}, {'asset_acceptance':'PASS'}, {'images':31.0},
                       {'status':'HOLD'}, {'eligible_repairs':['apply']}, {'manifest_sha256':'bad'},
                       {'summary':None}, {'summary':{'schema':'mesh-scout-forge-summary/v1','source':{},'comparison':{},'path':'C:/private'}}]:
            wire = self.job(); request = self.bound(wire)
            companion = Companion(self.ledger, lambda b, _, c=change: {**self.proof(b['source_glb_sha256']), **c})
            companion.handle('inspect', request); self.wait(companion)
            self.assertEqual(companion.handle('status', wire)['status'], 'HOLD')

    def test_concurrency_and_cancel_even_after_expiry(self):
        wire = self.job(); request = self.bound(wire)
        started = threading.Event()
        def run(binding, cancel):
            started.set(); cancel.wait(2)
            return self.proof(binding['source_glb_sha256'])
        companion = Companion(self.ledger, run)
        companion.handle('inspect', request); self.assertTrue(started.wait(1))
        with self.assertRaisesRegex(ValueError, 'HOLD_BUSY'):
            companion.handle('inspect', request)
        self.clock[0] = 22
        self.assertEqual(companion.handle('status', wire)['status'], 'RUNNING')
        companion.handle('cancel', request); self.wait(companion)
        self.assertEqual(companion.results[wire['job_uuid']]['status'], 'HOLD')

    def test_changed_original_during_diagnostic_revokes_success(self):
        wire = self.job(); request = self.bound(wire)
        def run(binding, cancel):
            (self.root / wire['job_uuid'] / 'payload.glb').write_bytes(b'swapped')
            return self.proof(binding['source_glb_sha256'])
        companion = Companion(self.ledger, run)
        companion.handle('inspect', request); self.wait(companion)
        self.assertEqual(companion.results[wire['job_uuid']]['reason'], 'HOLD_ORIGINAL_SHA')


class HTTPTests(Fixture):
    def setUp(self):
        super().setUp()
        self.wire = self.job(); self.bound(self.wire)
        self.companion = Companion(self.ledger, lambda *_: {})
        self.service = Service(self.receiver.origin, self.receiver.token, self.companion, port=0)
        self.addCleanup(self.service.close)

    def request(self, path='/v1/forge/status', body=None, **headers):
        port = self.service.server.server_port
        connection = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
        self.addCleanup(connection.close)
        base = {'Origin':self.receiver.origin, 'Authorization':'Bearer '+self.receiver.token, 'Content-Type':'application/json'}
        base.update(headers)
        connection.request('POST', path, json.dumps(self.wire if body is None else body), headers=base)
        response = connection.getresponse()
        return response.status, json.loads(response.read())

    def test_exact_origin_bearer_fixed_route_and_closed_wire(self):
        self.assertEqual(self.request()[1]['status'], 'READY')
        for headers in [{'Origin':'https://website.invalid'}, {'Authorization':'Bearer '+ 'wrong'*8}, {'Host':'localhost'}]:
            self.assertEqual(self.request(**headers)[0], 403)
        for path in ['/v1/forge/repair', '/v1/forge/export', '/v1/forge/status?path=secret']:
            self.assertEqual(self.request(path)[0], 409)
        self.assertEqual(self.request(body={**self.wire, 'command':'diagnose'})[0], 409)

    def test_duplicate_json_keys_are_rejected(self):
        port = self.service.server.server_port
        connection = http.client.HTTPConnection('127.0.0.1',port,timeout=3)
        self.addCleanup(connection.close)
        raw = json.dumps(self.wire)[:-1] + ',"job_uuid":"'+self.wire['job_uuid']+'"}'
        connection.request('POST', '/v1/forge/status', raw, {'Origin':self.receiver.origin,
            'Authorization':'Bearer '+self.receiver.token, 'Content-Type':'application/json'})
        response = connection.getresponse()
        self.assertEqual(response.status, 409); self.assertEqual(json.loads(response.read())['reason'], 'HOLD_JSON')


class DependencyAndOverlayTests(unittest.TestCase):
    @unittest.skipUnless(RC02.is_dir(), 'exact extracted RC02 absent')
    def test_exact_release_and_real_existing_receiver_intake(self):
        self.assertEqual(verify_release(RC02), RC02)
        # Independent interpreter: no active P03 module can shadow RC02 intake dependencies.
        script = '''import sys,json,hashlib,tempfile,uuid
from pathlib import Path
r=Path(sys.argv[1]);sys.path[:0]=[str(r/'maya-toolkit/scripts'),str(r/'mesh-scout/p09/payload/maya')]
from mesh_scout_forge import resolve_received_glb
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp);jid=str(uuid.uuid4());job=root/jid;job.mkdir();source=(r/'examples/ForgeBrackets.glb').read_bytes();sha=hashlib.sha256(source).hexdigest();(job/'payload.glb').write_bytes(source)
 raw=json.dumps(dict(job_id=jid,status='done',payload_sha256=sha,originals_dir=str(job),model_path=str(job/'payload.glb'),files=[dict(path='payload.glb',size=len(source),sha256=sha)])).encode();(job/'receipt.json').write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
 assert resolve_received_glb(root,jid,pin,sha)==job/'payload.glb'
 (job/'receipt.json').write_bytes(raw+b'\\n')
 try:resolve_received_glb(root,jid,pin,sha)
 except ValueError:pass
 else:raise AssertionError('tampered exact receipt accepted')
print('RC02_REAL_INTAKE_PASS_NO_DCC')'''
        result = subprocess.run([sys.executable, '-I', '-B', '-c', script, str(RC02)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('RC02_REAL_INTAKE_PASS_NO_DCC', result.stdout)

    def test_overlay_build_leaves_entire_p03_payload_unchanged(self):
        before = inventory(BASE)
        with tempfile.TemporaryDirectory() as root:
            out = Path(root)/'new-extension'
            record = build(out)
            self.assertEqual(record['original_product_changes'], [])
            for name, sha in before.items():
                if name not in ('review.html', 'background.js', 'vendor/webglripper/webglripper.js'):
                    self.assertEqual(digest((out/name).read_bytes()), sha, name)
            self.assertIn('Проверить в FORGE', (out/'review.html').read_text(encoding='utf8'))
            self.assertIn('P04Forge.handle(message,sender)', (out/'background.js').read_text(encoding='utf8'))
            probe = subprocess.run(['node',str(Path(__file__).with_name('producer_compat_probe.js')),
                str(BASE/'vendor/webglripper/webglripper.js'), str(out/'vendor/webglripper/webglripper.js')],
                capture_output=True,text=True,timeout=20)
            self.assertEqual(probe.returncode,0,probe.stderr)
            with self.assertRaisesRegex(ValueError,'HOLD_OUTPUT_DIRECTORY'):
                build(out)
        self.assertEqual(inventory(BASE), before)

    def test_contained_own_process_timeout_and_cancel(self):
        with tempfile.TemporaryDirectory() as root:
            script = Path(root)/'child.py'
            # Wait before spawning descendants; mirrors fixed worker startup gate.
            script.write_text("import sys,time,subprocess\nassert sys.stdin.buffer.readline(32)==b'P04_GO\\n'\nsubprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])\ntime.sleep(60)\n")
            with self.assertRaisesRegex(ValueError,'HOLD_TIMEOUT'):
                execute([sys.executable,'-I','-B',str(script)],cwd=root,env=os.environ.copy(),cancel=threading.Event(),timeout=.25)
            cancel = threading.Event(); cancel.set()
            with self.assertRaisesRegex(ValueError,'HOLD_CANCELLED'):
                execute([sys.executable,'-I','-B',str(script)],cwd=root,env=os.environ.copy(),cancel=cancel,timeout=1)


if __name__ == '__main__':
    unittest.main()

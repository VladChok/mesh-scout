import ast
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
import queue
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAYA = ROOT / 'payload' / 'maya'
sys.path.insert(0, str(MAYA))
import mesh_scout_receiver as receiver
import mesh_scout_maya as maya
import maya_convert

class P09MayaBridgeTest(unittest.TestCase):
    def test_cancelled_queued_job_never_starts_conversion(self):
        class LocalQueue:
            def __init__(self):
                self.jobs={'job':{'status':'cancelled'}}
                self.queue=queue.Queue()
                self.queue.put(('job',Path('gone.glb'),'fixture'))
                self.released=[]
            def service_recovery_witness(self,collector):return False
            def expire(self):pass
            def release(self,jid):self.released.append(jid)
        old=maya._STATE.copy()
        rec=LocalQueue()
        try:
            maya._STATE.update(receiver=rec,busy=None,ready=queue.Queue())
            with patch.object(maya.threading,'Thread') as worker:
                maya._tick(0,0)
                worker.assert_not_called()
            self.assertEqual(rec.jobs['job']['status'],'cancelled')
            self.assertEqual(rec.released,['job'])
        finally:maya._STATE.clear();maya._STATE.update(old)

    def test_old_conversion_does_not_clear_new_busy_job(self):
        class CurrentReceiver:
            jobs={'new':{'status':'converting'}}
            def service_recovery_witness(self,collector):return False
            def expire(self):pass
        old=maya._STATE.copy()
        try:
            ready=queue.Queue();ready.put(('old',None,None,'stale conversion'))
            maya._STATE.update(receiver=CurrentReceiver(),busy='new',ready=ready)
            maya._tick(0,0)
            self.assertEqual(maya._STATE['busy'],'new')
        finally:maya._STATE.clear();maya._STATE.update(old)

    def test_maya_import_only_on_timer_and_fixed_port(self):
        src = (MAYA/'mesh_scout_maya.py').read_text('utf-8')
        ast.parse(src)
        self.assertEqual(maya.PORT, 17556)
        self.assertIn("def _tick(_elapsed, _last, _data=None):",src)
        self.assertIn('MTimerMessage.addTimerCallback',src)
        self.assertIn("'--disable-autoexec'",src)
        self.assertNotIn('cmds.file(save=',src)
        self.assertNotIn('0.0.0.0',src)
    def test_receiver_is_origin_and_token_guarded_and_explicit_local(self):
        a='chrome-extension://'+'a'*32
        with tempfile.TemporaryDirectory() as d:
            server=receiver.Receiver(a,'b'*40,port=0,import_root=d)
            try:
                self.assertEqual(server.server.server_address[0],'127.0.0.1')
                self.assertTrue(server.import_root.samefile(Path(d)), 'Receiver must use the same physical temp directory')
                self.assertFalse(server.queue.qsize())
            finally:server.close()
    def test_original_image_bytes_are_copied_without_reencode(self):
        class Dummy:
            packed_file = type('Packed',(),{'data':b'\x89PNG\r\n\x1a\n\x00'*12})()
            filepath = ''
        raw=maya_convert.image_bytes(Dummy())
        self.assertTrue(raw.startswith(b'\x89PNG'))
        self.assertEqual(raw,bytes(Dummy.packed_file.data))
        self.assertEqual(maya_convert.encoded_format(raw),'.png')
    def test_unrecognized_encoded_images_are_not_faked(self):
        self.assertIsNone(maya_convert.encoded_format(b'not-a-png'))
    def test_cli_validates_source_and_destination(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            file=folder/'example.glb'
            file.write_bytes(b'glTF')
            a,b=maya_convert.options(['blender','--',str(file),str(folder/'converted')])
            self.assertTrue(a.samefile(file), 'CLI must resolve to the same real GLB file')
            self.assertTrue(b.is_dir())
            with self.assertRaises(ValueError):maya_convert.options(['blender','--','none'])
            with self.assertRaises(ValueError):maya_convert.options(['blender','--',str(folder/'malicious.exe'),str(b)])

class P09ReceiverHTTPTest(unittest.TestCase):
    def test_health_rejects_website_and_wrong_token(self):
        import urllib.request
        import urllib.error
        import json
        origin='chrome-extension://'+'a'*32
        with tempfile.TemporaryDirectory() as d:
            server=receiver.Receiver(origin,'b'*40,port=0,import_root=d)
            url='http://127.0.0.1:'+str(server.server.server_port)+'/v1/health'
            def status(o,t):
                req=urllib.request.Request(url,data=b'{}',headers={
                    'Origin':o,'Authorization':'Bearer '+t},method='POST')
                try:
                    with urllib.request.urlopen(req,timeout=3) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read())
            try:
                code,payload=status(origin,'b'*40)
                self.assertEqual(code,200)
                self.assertTrue(payload.get('running'))
                self.assertIn(status(origin,'bad')[0],(403,429))
                self.assertIn(status('https://random-site.example','b'*40)[0],(403,429))
            finally:
                server.close()

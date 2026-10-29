"""Real loopback HTTP tests; no bpy stub or Blender integration claim."""
import hashlib
import base64
import struct
import http.client
import importlib.util
import io
import json
from pathlib import Path
import secrets
import stat
import tempfile
import unittest
import uuid
import zipfile

BASE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('receiver', BASE / 'blender/mesh_scout_bridge/receiver.py')
receiver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receiver)


class SecurityTest(unittest.TestCase):
    def setUp(self):
        self.token = secrets.token_urlsafe(32)
        self.origin = 'chrome-extension://' + 'a' * 32
        self.server = receiver.Receiver(self.origin, self.token, port=0)
        self.port = self.server.server.server_port

    def tearDown(self):
        self.server.close()

    def http(self, path, data=b'', headers=None, method='POST'):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
        hs = {'Origin': self.origin, 'Authorization': 'Bearer ' + self.token}
        hs.update(headers or {})
        conn.request(method, '/v1/' + path, body=data, headers=hs)
        res = conn.getresponse()
        result = res.status, json.loads(res.read()), dict(res.getheaders())
        conn.close()
        return result

    def begin(self, kind='glb', **extra):
        jid = str(uuid.uuid4())
        res = self.http('uploads/' + jid, json.dumps(dict(kind=kind, source_host='example.org', **extra)).encode())
        self.assertEqual(res[0], 201, res)
        return jid

    def transfer(self, data, kind='glb'):
        jid = self.begin(kind)
        for at in range(0, len(data), receiver.CHUNK):
            res = self.http('uploads/' + jid, data[at:at+receiver.CHUNK], {'X-Offset': str(at)}, 'PUT')
            self.assertEqual(res[0], 200, res)
        res = self.http('commit/' + jid, json.dumps({'sha256': hashlib.sha256(data).hexdigest()}).encode())
        return jid, res

    def test_pairing_origin_and_csrf(self):
        for hs in ({'Origin': 'https://attacker.test'}, {'Origin': ''}, {'Authorization': ''}, {'Authorization': 'Bearer wrong'}, {'Host': 'localhost:' + str(self.port)}):
            with self.subTest(headers=list(hs)):
                res = self.http('health', headers=hs)
                self.assertEqual(res[0], 403)
                if hs.get('Origin', self.origin) != self.origin:
                    self.assertNotIn('Access-Control-Allow-Origin', res[2])
        self.assertEqual(self.http('health')[0], 200)
        self.assertEqual(self.server.queue.qsize(), 0)

    def test_valid_glb_duplicate_and_checksum(self):
        data = (BASE / 'demo/sample-triangle.glb').read_bytes()
        jid, res = self.transfer(data)
        self.assertEqual(res[0], 202, res)
        self.assertEqual(self.server.queue.qsize(), 1)
        self.assertEqual(self.http('uploads/' + jid, b'{}')[0], 400)
        self.assertEqual(self.http('commit/' + jid, b'{}')[0], 400)
        self.assertEqual(self.server.jobs[jid]['status'], 'queued')
        self.assertTrue((self.server.root / jid / 'payload.glb').exists())
        self.server.jobs[jid]['status'] = 'importing'
        self.assertEqual(self.http('cancel/' + jid)[0], 400)
        self.assertEqual(self.server.jobs[jid]['status'], 'importing')
        other = self.begin()
        self.assertEqual(self.http('commit/' + other, b'{"sha256":"bad"}')[0], 400)

    def test_malformed_glb(self):
        for raw in (b'glTF' + b'\0' * 30, b'not a GLB', (BASE / 'demo/sample-triangle.glb').read_bytes()[:-1]):
            jid, res = self.transfer(raw)
            self.assertEqual(res[0], 400, res)
            self.assertFalse((self.server.root / jid).exists())
        self.assertEqual(self.server.queue.qsize(), 0)

    def test_size_offsets_and_chunk_limit(self):
        jid = self.begin()
        self.assertEqual(self.http('uploads/' + jid, b'x', {'X-Offset': '1'}, 'PUT')[0], 400)
        self.assertEqual(self.http('uploads/' + jid, b'x' * (receiver.CHUNK + 1), {'X-Offset': '0'}, 'PUT')[0], 400)
        # Exercise total ceiling without transferring 32 MiB over the test socket.
        self.server.uploads[jid]['size'] = receiver.LIMIT
        self.assertEqual(self.http('uploads/' + jid, b'x', {'X-Offset': str(receiver.LIMIT)}, 'PUT')[0], 400)

    def test_metadata_cannot_control_paths_and_cancel(self):
        jid = self.begin(path='C:/bad', folder='C:/bad', size=999999)
        self.assertIsInstance(self.server.uploads[jid]['path'], Path)
        self.assertEqual(self.server.uploads[jid]['size'], 0)
        self.assertEqual(self.http('cancel/' + jid)[0], 200)
        self.assertFalse((self.server.root / jid).exists())
        self.assertEqual(self.http('cancel/' + str(uuid.uuid4()))[0], 400)

    def test_zip_traversal_symlink_ratio_and_external_uri(self):
        cases = [('../evil.obj', b'v 0 0 0'), ('C:/evil.obj', b'x'), ('a\\evil.obj', b'x'),
                 ('.. /escape.obj', b'x'), ('NUL.obj', b'x'), ('huge.bin', b'0' * 100000), ('scene.gltf', json.dumps({'asset': {'version': '2.0'}, 'images': [{'uri': 'https://evil.test/image.png'}]}).encode())]
        link = zipfile.ZipInfo('link.obj')
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        cases.append((link, b'target'))
        for name, data in cases:
            with self.subTest(name=str(name)):
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
                    info = name if isinstance(name, zipfile.ZipInfo) else zipfile.ZipInfo(name)
                    if isinstance(name, str):
                        info.filename = name
                    info.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(info, data)
                    z.writestr('mesh-scout-manifest.json', json.dumps({'root_asset': 'scene.gltf'}))
                self.assertEqual(self.transfer(buf.getvalue(), 'zip')[1][0], 400)
        self.assertEqual(self.server.queue.qsize(), 0)

    def test_expiry_queue_and_port_release(self):
        jid = self.begin()
        self.server.uploads[jid]['time'] -= 121
        self.server.expire()
        self.assertEqual(self.server.jobs[jid]['status'], 'error')
        for _ in range(5):
            self.begin()
        self.assertEqual(self.http('uploads/' + str(uuid.uuid4()), b'{}')[0], 400)
        port = self.port
        self.server.close()
        self.server = receiver.Receiver(self.origin, self.token, port=port)
        self.assertEqual(self.http('health')[0], 200)

    def test_graph_and_decoded_image_budgets(self):
        for field, count in [('nodes', 2001), ('materials', 513), ('images', 151)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                receiver.validate_gltf({'asset': {'version': '2.0'}, field: [{}] * count}, Path('.'), set())
        # Header-only fixture: rejection must happen before invoking an image decoder.
        header = b'\x89PNG\r\n\x1a\n' + b'\0' * 8 + struct.pack('>II', 2048, 2048)
        uri = 'data:image/png;base64,' + base64.b64encode(header).decode()
        with self.assertRaisesRegex(ValueError, 'memory budget'):
            receiver.validate_gltf({'asset': {'version': '2.0'}, 'images': [{'uri': uri}] * 5}, Path('.'), set())


if __name__ == '__main__':
    unittest.main()

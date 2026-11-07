"""Focused candidate transport tests: own port 0, synthetic assets, no Maya/Chrome.
Optional 4K capacity delta is evaluated only in a separate in-memory module.
"""
from pathlib import Path
from unittest.mock import patch
import hashlib, http.client, importlib.util, json, struct, tempfile, types
import unittest, uuid, zlib

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'mesh_scout_receiver.py'
spec = importlib.util.spec_from_file_location('candidate_receiver', SOURCE)
transport = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transport)
ORIGIN = 'chrome-extension://' + 'a' * 32
TOKEN = 'synthetic-qa-key-' + '0' * 40
QA = HERE / ('qa-' + uuid.uuid4().hex)
QA.mkdir()


def png(width, height):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    compressor = zlib.compressobj()
    row = bytes(1 + width * 4)
    compressed = b''.join(compressor.compress(row) for _ in range(height)) + compressor.flush()
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)) + chunk(b'IDAT', compressed) + chunk(b'IEND', b'')


def glb(images):
    binary = bytearray(); views = []
    for data in images:
        views.append({'buffer': 0, 'byteOffset': len(binary), 'byteLength': len(data)})
        binary += data
        binary += bytes((-len(binary)) % 4)
    doc = {'asset': {'version': '2.0'}, 'buffers': [{'byteLength': len(binary)}],
           'bufferViews': views, 'images': [{'bufferView': i, 'mimeType': 'image/png'} for i in range(len(images))]}
    body = json.dumps(doc, separators=(',', ':')).encode()
    body += b' ' * ((-len(body)) % 4)
    return struct.pack('<5I', 0x46546c67, 2, 28 + len(body) + len(binary), len(body), 0x4e4f534a) + body + struct.pack('<II', len(binary), 0x004e4942) + binary


def provenance():
    return {'schema': 'mesh-scout-review/v1', 'session_id': str(uuid.uuid4()),
            'engine': 'webglripper-1.3.2', 'selected_indices': [0], 'selected_names': ['QA_mesh'],
            'selected_count': 1, 'triangles': 12, 'texture_count': 1}


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original = tempfile.mkdtemp
        with patch.object(transport.tempfile, 'mkdtemp', side_effect=lambda prefix: original(prefix=prefix, dir=QA)):
            cls.rec = transport.Receiver(ORIGIN, TOKEN, port=0, import_root=QA / 'originals')
        cls.port = cls.rec.server.server_port
        assert cls.port not in (17556, 17553)
        cls.bad = glb([png(4097, 1)])
        cls.good = glb([png(2, 2)])

    @classmethod
    def tearDownClass(cls):
        assert cls.rec.root.resolve().is_relative_to(QA.resolve())
        cls.rec.close()

    def call(self, path, value=None, method='POST', raw=None, extra=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
        headers = {'Origin': ORIGIN, 'Authorization': 'Bearer ' + TOKEN, 'Content-Type': 'application/json'}
        headers.update(extra or {})
        connection.request(method, path, raw if raw is not None else json.dumps(value or {}).encode(), headers)
        response = connection.getresponse()
        code, result = response.status, json.loads(response.read())
        connection.close()
        return code, result

    def upload(self, data=None, mode='clean'):
        data = self.bad if data is None else data
        jid = str(uuid.uuid4()); proof = provenance()
        metadata = {'kind': 'glb', 'source_host': 'review', 'review_provenance': proof}
        metadata.update({'clean_maya': True} if mode == 'clean' else {'maya_mode': mode})
        self.assertEqual(self.call('/v1/uploads/' + jid, metadata)[0], 201)
        self.assertEqual(self.call('/v1/uploads/' + jid, method='PUT', raw=data, extra={'X-Offset': '0'})[0], 200)
        return jid, proof, hashlib.sha256(data).hexdigest()

    def test_known_rejection_identity_no_queue_no_preserve_both_modes_and_replay(self):
        for mode in ('clean', 'raw_preserve'):
            jid, proof, digest = self.upload(mode=mode)
            with patch.object(self.rec, 'preserve', side_effect=AssertionError('MUST_NOT_PRESERVE')) as preserve:
                code, receipt = self.call('/v1/commit/' + jid, {'sha256': digest})
            self.assertEqual(code, 200); self.assertFalse(preserve.called)
            self.assertEqual(receipt['proofschema'], 'mesh-scout-prequeue-rejection/v1')
            self.assertEqual((receipt['job_id'], receipt['payload_sha256'], receipt['review_provenance']), (jid, digest, proof))
            self.assertEqual(receipt['requested_mode'], mode)
            self.assertEqual(receipt['error_code'], 'PAYLOAD_IMAGE_LIMIT')
            self.assertEqual(receipt['failure_stage'], 'payload_validation')
            self.assertEqual(receipt['import_outcome'], 'REJECTED_BEFORE_QUEUE')
            self.assertEqual(receipt['no_scene_changes_scope'], 'this_job')
            self.assertIs(receipt['no_scene_changes'], True)
            self.assertTrue(all(receipt[k] is False for k in ('scene_import_started', 'clean_delivered', 'raw_delivered')))
            self.assertNotIn('rollback', receipt)
            self.assertTrue(self.rec.queue.empty()); self.assertNotIn(jid, self.rec.uploads)
            self.assertFalse((self.rec.root / jid).exists())
            self.assertFalse((QA / 'originals' / jid).exists())
            self.assertEqual(self.call('/v1/jobs/' + jid), (200, receipt))
            self.assertEqual(self.call('/v1/commit/' + jid, {'sha256': digest})[0], 400)
            self.assertEqual(self.rec.jobs[jid], receipt)

    def test_checksum_mismatch_is_not_typed_proof(self):
        jid, _, _ = self.upload()
        with patch.object(transport, 'validate_payload') as validation:
            code, receipt = self.call('/v1/commit/' + jid, {'sha256': '0' * 64})
        self.assertEqual(code, 400); self.assertFalse(validation.called)
        self.assertNotIn('proofschema', receipt); self.assertNotIn('proofschema', self.rec.jobs[jid])

    def test_unknown_validation_and_runtime_errors_stay_hold(self):
        for error, expected in ((ValueError('Unclassified validation'), 400), (RuntimeError('Unexpected'), 500)):
            jid, _, digest = self.upload()
            with patch.object(transport, 'validate_payload', side_effect=error):
                code, receipt = self.call('/v1/commit/' + jid, {'sha256': digest})
            self.assertEqual(code, expected); self.assertNotIn('proofschema', receipt)
            self.assertNotIn('proofschema', self.rec.jobs[jid])
            if jid in self.rec.uploads:
                del self.rec.uploads[jid]; self.rec.release(jid); self.rec.jobs[jid] = {'status': 'error'}

    def test_preserve_failure_is_not_typed_proof(self):
        jid, _, digest = self.upload(self.good)
        with patch.object(self.rec, 'preserve', side_effect=ValueError('Local originals storage budget/free space limit')):
            code, receipt = self.call('/v1/commit/' + jid, {'sha256': digest})
        self.assertEqual(code, 400); self.assertNotIn('proofschema', receipt)

    def test_existing_queued_identity_prevents_rejection_proof(self):
        jid, _, digest = self.upload()
        self.rec.queue.put_nowait((jid, None, 'test_only'))
        try:
            code, receipt = self.call('/v1/commit/' + jid, {'sha256': digest})
            self.assertEqual(code, 400); self.assertNotIn('proofschema', receipt)
        finally:
            self.assertEqual(self.rec.queue.get_nowait()[0], jid)

    def test_valid_payload_keeps_original_queued_contract(self):
        jid, proof, digest = self.upload(self.good)
        self.assertEqual(self.call('/v1/commit/' + jid, {'sha256': digest}), (202, {'job_id': jid}))
        self.assertEqual(self.rec.jobs[jid]['status'], 'queued')
        self.assertEqual(self.rec.jobs[jid]['review_provenance'], proof)
        self.assertNotIn('proofschema', self.rec.jobs[jid])
        self.assertEqual(self.rec.queue.get_nowait()[0], jid)
        self.rec.jobs[jid]['status'] = 'done'  # Test-only drain: no Maya/import consumer exists.

    def test_bad_provenance_rejected_before_upload_creation(self):
        jid = str(uuid.uuid4()); invalid = provenance(); invalid['session_id'] = 'not-a-uuid'
        code, receipt = self.call('/v1/uploads/' + jid, {'kind': 'glb', 'source_host': 'review', 'clean_maya': True, 'review_provenance': invalid})
        self.assertEqual(code, 400); self.assertNotIn(jid, self.rec.jobs); self.assertNotIn(jid, self.rec.uploads)
        self.assertNotIn('proofschema', receipt)

    def test_optional_capacity_delta_is_separate_and_bounded(self):
        original = SOURCE.read_text(encoding='utf8')
        old = 'width * height * 4 > 16 * 1024 * 1024'
        self.assertEqual(original.count(old), 1)
        modified = original.replace(old, 'width * height * 4 > 64 * 1024 * 1024')
        optional = types.ModuleType('optional_4k_capacity_NOT_INSTALLED')
        exec(compile(modified, '<optional-4k-capacity>', 'exec'), optional.__dict__)
        image = png(4096, 4096)
        with self.assertRaisesRegex(ValueError, 'Image dimension/memory limit'):
            transport.validate_image(image)
        self.assertEqual(optional.validate_image(image), 64 * 1024 * 1024)
        for name, images, error in [('one4k', [image], None), ('two4k', [image, image], 'Decoded image memory budget'),
                                    ('over_axis', [png(4097, 1)], 'Image dimension/memory limit')]:
            path = QA / (name + '.glb'); path.write_bytes(glb(images))
            if error:
                with self.assertRaisesRegex(ValueError, error): optional.validate_glb(path)
            else:
                self.assertEqual(optional.validate_glb(path)['asset']['version'], '2.0')


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Tests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {'status': 'PASS' if result.wasSuccessful() else 'FAIL', 'cases': result.testsRun,
              'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              'QA_loopback_port': Tests.port, 'primary_calls': 0, 'Maya_or_Chrome_processes': 0,
              'limits_in_baseline_candidate_unchanged': True,
              'optional_4K_delta': 'IN_MEMORY_ONLY_NOT_BASELINE_NOT_INSTALLED',
              'actual_Tripo_dimensions': 'UNKNOWN', 'real_4K_DCC_memory_QA': 'NOT_RUN'}
    (HERE / 'qa-results.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    raise SystemExit(0 if result.wasSuccessful() else 1)

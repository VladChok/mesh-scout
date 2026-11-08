"""Pure, disk-backed boundary tests for the receiver's GLB and image budgets."""
import argparse
import ast
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import zipfile
import zlib


HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'mesh_scout_receiver.py'
BASELINE_SHA = '752711f551834e106ddab23574ff31643f82dd5d44f30cffc6f7f754294e32b7'
MIB = 1 << 20
ZEROES = bytes(MIB)


def load_receiver(path):
    spec = importlib.util.spec_from_file_location('scout_image_limit_test_target', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def png_chunk(tag, data):
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(data, zlib.crc32(tag)))


def png(width=1, height=1, depth=8, color=6):
    compress = zlib.compressobj(1)
    channels = {0:1, 2:3, 3:1, 4:2, 6:4}[color]
    row = bytes(1 + (width * channels * depth + 7) // 8)
    pixels = b''.join(compress.compress(row) for _ in range(height)) + compress.flush()
    return (b'\x89PNG\r\n\x1a\n' + png_chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, depth, color, 0, 0, 0))
            + png_chunk(b'IDAT', pixels) + png_chunk(b'IEND', b''))


def json_chunk(doc):
    raw = json.dumps(doc, separators=(',', ':')).encode('utf8')
    return raw + b' ' * (-len(raw) % 4)


def write_png(stream, data, size):
    if len(data) == size:
        stream.write(data)
        return
    # Valid private ancillary chunk supplies exact encoded size without growing the pixel cost.
    remaining = size - len(data) - 12
    assert remaining >= 0
    stream.write(data[:-12])
    tag = b'qaAA'
    stream.write(struct.pack('>I', remaining) + tag)
    crc = zlib.crc32(tag)
    while remaining:
        slab = ZEROES[:min(remaining, len(ZEROES))]
        stream.write(slab)
        crc = zlib.crc32(slab, crc)
        remaining -= len(slab)
    stream.write(struct.pack('>I', crc) + data[-12:])


def write_glb(path, images=(), *, total=None, inline=(), repeat_first=0):
    views, declarations = [], []
    minimum = 0
    for i, (data, size) in enumerate(images):
        views.append({'buffer': 0, 'byteOffset': minimum, 'byteLength': size})
        declarations.append({'bufferView': i, 'mimeType': 'image/png'})
        minimum += (size + 3) // 4 * 4
    for data in inline:
        declarations.append({'uri': 'data:image/png;base64,' + base64.b64encode(data).decode('ascii')})
    for _ in range(repeat_first):
        declarations.append({'bufferView': 0, 'mimeType':'image/png'})
    doc = {'asset': {'version': '2.0'}, 'buffers': [{'byteLength': minimum}],
           'bufferViews': views, 'images': declarations}
    if total is not None:
        assert total % 4 == 0
        for _ in range(4):
            doc['buffers'][0]['byteLength'] = total - 28 - len(json_chunk(doc))
    n = doc['buffers'][0]['byteLength']
    body = json_chunk(doc)
    assert n >= minimum and (total is None or total == 28 + len(body) + n)
    with path.open('wb') as file:
        file.write(struct.pack('<5I', 0x46546c67, 2, 28 + len(body) + n, len(body), 0x4e4f534a))
        file.write(body)
        file.write(struct.pack('<II', n, 0x004e4942))
        for data, size in images:
            write_png(file, data, size)
            file.write(bytes((-size) % 4))
        if n > minimum:
            file.seek(n - minimum - 1, 1)
            file.write(b'\0')
    return path


def isolated_upload_route(module, owner):
    # Invoke the installed nested HTTP routing code with an in-process request double.
    # This exercises its real cumulative and offset guards without binding a socket.
    tree = ast.parse(Path(module.__file__).read_bytes())
    receiver, = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Receiver']
    handler, = [n for n in ast.walk(receiver) if isinstance(n, ast.ClassDef) and n.name == 'Handler']
    function, = [n for n in handler.body if isinstance(n, ast.FunctionDef) and n.name == 'route']
    namespace = {**vars(module), 'owner': owner}
    exec(compile(ast.Module(body=[function], type_ignores=[]), '<receiver-upload-route>', 'exec'), namespace)
    return namespace['route']


class ImageLimits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receiver = load_receiver(SOURCE)
        cls.small = png()
        cls.high = png(8192, 8192)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='mesh-scout-image64-')
        self.addCleanup(self.tmp.cleanup)
        # Match Receiver.__init__, which canonicalizes the import root before preserve().
        self.folder = Path(self.tmp.name).resolve()
        self.glb = self.folder / 'synthetic.glb'

    def typed_rejection(self, code, func, *args):
        with self.assertRaises(ValueError) as caught:
            func(*args)
        self.assertEqual(self.receiver.PAYLOAD_REJECTION_CODES.get(str(caught.exception)), code)

    def test_accepted_4k_and_previous_encoded_limit_plus_one(self):
        self.assertEqual(self.receiver.validate_image(png(4096, 4096)), 64*MIB)
        write_glb(self.glb, [(self.small, 16*MIB + 1)])
        self.assertEqual(self.receiver.validate_glb(self.glb)['asset']['version'], '2.0')

    def test_64_mib_image_exact_boundary_and_old_32_mib_transport_boundary(self):
        write_glb(self.glb, [(self.small, 64*MIB)])
        self.assertGreater(self.glb.stat().st_size, 32*MIB)
        self.assertEqual(self.receiver.validate_glb(self.glb)['bufferViews'][0]['byteLength'], 64*MIB)

    def test_64_mib_image_plus_one_has_the_same_typed_prequeue_code(self):
        write_glb(self.glb, [(self.small, 64*MIB + 1)])
        self.typed_rejection('PAYLOAD_IMAGE_BYTES_LIMIT', self.receiver.validate_glb, self.glb)

    def test_8192_rgba_is_exactly_256_mib_and_one_extra_pixel_exceeds_aggregate(self):
        self.assertEqual(self.receiver.validate_image(self.high), 256*MIB)
        write_glb(self.glb, [(self.high, len(self.high))])
        self.receiver.validate_glb(self.glb)
        write_glb(self.glb, [(self.high, len(self.high)), (self.small, len(self.small))])
        self.typed_rejection('PAYLOAD_IMAGE_BUDGET', self.receiver.validate_glb, self.glb)

    def test_8193_rejected_on_either_axis_in_png_and_jpeg_header(self):
        for w,h in ((8193,1),(1,8193)):
            self.typed_rejection('PAYLOAD_IMAGE_LIMIT', self.receiver.validate_image, png(w,h))
            # SOF0 frame header, matching the deployed JPEG dimension parser.
            jpeg = b'\xff\xd8\xff\xc0' + struct.pack('>HBHHB', 11, 8, h, w, 1) + b'\x01\x11\x00\xff\xd9'
            self.typed_rejection('PAYLOAD_IMAGE_LIMIT', self.receiver.validate_image, jpeg)

    def test_16bit_png_estimate_accounts_for_format_channels(self):
        rgba16 = png(4096, 4096, depth=16)
        self.assertEqual(self.receiver.validate_image(rgba16), 128*MIB)
        self.assertEqual(self.receiver.validate_image(png(100, 100, depth=16, color=2)), 60000)
        for w,h,budget in ((8192,4096,256*MIB),(4096,8192,256*MIB)):
            data = png(w,h,depth=16)
            self.assertEqual(self.receiver.validate_image(data), budget)
        for w,h in ((8192,4097),(8192,8192)):
            self.typed_rejection('PAYLOAD_IMAGE_LIMIT', self.receiver.validate_image, png(w,h,depth=16))
        write_glb(self.glb, [(rgba16,len(rgba16))], repeat_first=1)
        self.receiver.validate_glb(self.glb)
        write_glb(self.glb, [(rgba16,len(rgba16)),(self.small,len(self.small))], repeat_first=1)
        self.typed_rejection('PAYLOAD_IMAGE_BUDGET', self.receiver.validate_glb, self.glb)

    def test_repeated_64mib_view_is_charged_before_reading_the_third_reference(self):
        write_glb(self.glb, [(self.small,64*MIB)], repeat_first=2)
        reads = []
        class Reader:
            def __enter__(wrapped):
                wrapped.file = self.glb.open('rb')
                return wrapped
            def __exit__(wrapped,*exception):
                wrapped.file.close()
            def read(wrapped,size):
                reads.append(size)
                return wrapped.file.read(size)
            def __getattr__(wrapped, key):
                return getattr(wrapped.file,key)
        path = SimpleNamespace(stat=self.glb.stat, open=lambda mode: Reader())
        with self.assertRaisesRegex(ValueError,'^Encoded image reference budget$') as caught:
            self.receiver.validate_glb(path)
        self.assertEqual(self.receiver.PAYLOAD_REJECTION_CODES[str(caught.exception)], 'PAYLOAD_IMAGE_BUDGET')
        self.assertLessEqual(reads.count(64*MIB),2)

    def test_preserve_reserves_incoming_copy_plus_100mib_before_copying(self):
        incoming = self.folder/'incoming'
        saved = self.folder/'saved'
        jid = '10000000-0000-4000-8000-000000000001'
        (incoming/jid).mkdir(parents=True)
        file = write_glb(incoming/jid/'payload.glb', total=128*MIB)
        receiver = SimpleNamespace(root=incoming,import_root=saved)
        with patch.object(self.receiver.shutil, 'disk_usage', return_value=SimpleNamespace(free=228*MIB-1)):
            with self.assertRaisesRegex(ValueError, '^Local originals storage budget/free space limit$'):
                self.receiver.Receiver.preserve(receiver,jid,file,'','')
            self.assertFalse((saved/jid).exists())
        file.write_bytes(b'owned')
        with patch.object(self.receiver.shutil, 'disk_usage', return_value=SimpleNamespace(free=100*MIB+5)):
            result = self.receiver.Receiver.preserve(receiver,jid,file,'','')
        self.assertEqual(result['files'][0]['sha256'],hashlib.sha256(b'owned').hexdigest())

    def test_mixed_bin_and_inline_images_share_the_same_decoded_budget(self):
        write_glb(self.glb, [(self.high, len(self.high))], inline=[self.small])
        self.typed_rejection('PAYLOAD_IMAGE_BUDGET', self.receiver.validate_glb, self.glb)

    def test_image_views_resolve_their_actual_inline_or_zip_buffer_at_the_declared_offset(self):
        for bad in (False,True):
            image = png(8193 if bad else 8, 1)
            backing = b'12345678' + image + b'extra'
            doc = {'asset':{'version':'2.0'},'buffers':[{'byteLength':len(backing)}],
                   'bufferViews':[{'buffer':0,'byteOffset':8,'byteLength':len(image)}],
                   'images':[{'bufferView':0,'mimeType':'image/png'}]}
            doc['buffers'][0]['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(backing).decode()
            jd = json_chunk(doc)
            self.glb.write_bytes(struct.pack('<5I',0x46546c67,2,20+len(jd),len(jd),0x4e4f534a)+jd)
            if bad:
                self.typed_rejection('PAYLOAD_IMAGE_LIMIT',self.receiver.validate_glb,self.glb)
            else:
                self.receiver.validate_glb(self.glb)
            doc['buffers'][0]['uri'] = 'buffer.bin'
            archive = self.folder/'external-buffer.zip'
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('mesh-scout-manifest.json','{"root_asset":"mesh.gltf"}')
                z.writestr('mesh.gltf',json.dumps(doc));z.writestr('buffer.bin',backing)
            if bad:
                self.typed_rejection('PAYLOAD_IMAGE_LIMIT',self.receiver.validate_payload,archive,'zip',self.folder/'bad')
            else:
                self.receiver.validate_payload(archive,'zip',self.folder/'ok')

    def test_zip_image_references_are_counted_once_per_image_in_both_archive_orders(self):
        for image_first in (False,True):
            for count in (1,2):
                archive=self.folder/'referenced.zip'
                doc={'asset':{'version':'2.0'},'images':[{'uri':'same.png'} for _ in range(count)]}
                entries=[('mesh.gltf',json.dumps(doc)),('same.png',self.high)]
                if image_first:
                    entries.reverse()
                with zipfile.ZipFile(archive,'w') as z:
                    z.writestr('mesh-scout-manifest.json','{"root_asset":"mesh.gltf"}')
                    for name,data in entries:
                        z.writestr(name,data)
                if count==2:
                    self.typed_rejection('PAYLOAD_IMAGE_BUDGET',self.receiver.validate_payload,archive,'zip',self.folder/'bad')
                else:
                    self.receiver.validate_payload(archive,'zip',self.folder/'ok')

    def test_exact_128_mib_glb_and_first_larger_structurally_valid_glb(self):
        write_glb(self.glb, [(self.small, len(self.small))], total=128*MIB)
        self.assertEqual(self.glb.stat().st_size, 128*MIB)
        self.receiver.validate_glb(self.glb)
        write_glb(self.glb, [(self.small, len(self.small))], total=128*MIB + 4)
        with self.assertRaisesRegex(ValueError, '^GLB payload size limit$'):
            self.receiver.validate_glb(self.glb)

    def test_actual_route_exact_limits_plus_one_and_wrong_offset(self):
        jid = '10000000-0000-4000-8000-000000000001'
        path = self.folder / 'upload'
        for kind, limit in (('glb', 128*MIB), ('zip', 32*MIB)):
            path.write_bytes(b'')
            upload = {'size': limit-1, 'kind': kind, 'path': path}
            route = isolated_upload_route(self.receiver, SimpleNamespace(uploads={jid: upload}))
            request = SimpleNamespace(command='PUT', path='/v1/uploads/'+jid, headers={'X-Offset': str(limit-1)},
                                      body=lambda cap: b'x' if cap == 256*1024 else self.fail('chunk limit'),
                                      reply=lambda code,obj:(code,obj))
            self.assertEqual(route(request), (200, {'received': limit}))
            request.headers['X-Offset'] = str(limit)
            with self.assertRaisesRegex(ValueError, '^Offset or payload size limit$'):
                route(request)
            upload['size'] = 0
            with self.assertRaisesRegex(ValueError, '^Offset or payload size limit$'):
                route(request)
            self.assertEqual(path.read_bytes(), b'x')

    def test_zip_root_glb_and_external_image_cannot_bypass_aggregate_limit(self):
        write_glb(self.glb, [(self.high,len(self.high))])
        archive = self.folder / 'mesh.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as z:
            z.writestr('mesh-scout-manifest.json', '{"root_asset":"mesh.glb"}')
            z.write(self.glb, 'mesh.glb')
            z.writestr('one-pixel.png', self.small)
        self.typed_rejection('PAYLOAD_IMAGE_BUDGET', self.receiver.validate_payload,
                             archive, 'zip', self.folder/'assets')

    def test_malformed_bin_and_traversal_still_refused(self):
        write_glb(self.glb, [(self.small,len(self.small))])
        with self.glb.open('r+b') as f:
            f.seek(12)
            json_len = struct.unpack('<I', f.read(4))[0]
            f.seek(20+json_len)
            f.write(struct.pack('<I', 2**31))
        with self.assertRaisesRegex(ValueError, '^Malformed BIN length$'):
            self.receiver.validate_payload(self.glb, 'glb', self.folder/'stage')
        for path in ('../bad.png', '%2e%2e/bad.png', 'D:/bad.png', 'https://invalid.example/bad.png'):
            with self.assertRaises(ValueError):
                self.receiver.relative(path)
        with self.assertRaisesRegex(ValueError, '^Unsupported image'):
            self.receiver.validate_image(b'not-a-png-or-jpeg')
        bad = bytearray(self.small)
        bad[24] = 1
        with self.assertRaisesRegex(ValueError, '^Malformed PNG header$'):
            self.receiver.validate_image(bad)
        for invalid in (-1,True,1):
            doc={'asset':{'version':'2.0'},'buffers':[{'byteLength':12}],
                 'bufferViews':[{'buffer':0,'byteLength':12}],'images':[{'bufferView':invalid}]}
            with self.assertRaisesRegex(ValueError,'^Invalid image bufferView$'):
                self.receiver.validate_gltf(doc,Path('.'),set())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--result', type=Path)
    args = parser.parse_args()
    if args.baseline and hashlib.sha256(args.baseline.read_bytes()).hexdigest() != BASELINE_SHA:
        raise SystemExit('baseline digest mismatch')
    outcome = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ImageLimits))
    if args.result:
        report = dict(status='PASS' if outcome.wasSuccessful() else 'FAIL', cases=outcome.testsRun,
                      failures=len(outcome.failures),errors=len(outcome.errors),skipped=len(outcome.skipped),
                      candidate_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                      baseline_sha256=BASELINE_SHA if args.baseline else None,
                      encoded_image_mib=64, glb_mib=128, zip_mib=32, decoded_raster_estimate_mib=256,
                      estimate='RGBA8 minimum, increased for higher-precision encoded samples and channel counts',
                      max_axis_px=8192, encoded_semantic_image_reference_mib=128, free_disk_reserve_mib=100,
                      chunk_kib=256, receiver_instances=0, network_calls=0, maya_calls=0, installed_writes=0)
        args.result.write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    sys.exit(0 if outcome.wasSuccessful() else 1)

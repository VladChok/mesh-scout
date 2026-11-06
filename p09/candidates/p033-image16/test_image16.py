"""Focused pure validation: no Receiver instance, network, Blender or Maya.

Run without arguments for portable CI. Optional --asset/--asset-result verifies
one pre-existing owner file without copying or modifying its bytes.
"""
from pathlib import Path, PurePosixPath
from urllib.parse import unquote
import argparse
import ast
import base64
import hashlib
import json
import re
import struct
import tempfile
import unittest
import zlib

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'mesh_scout_receiver.py'
BASE = HERE / 'accepted_receiver.py'
BASE_SHA = 'fa16f50998ffbef6545ecb405ab6b6f059ef8c2d15abbb72ffe9e1d35ce05b48'
SOURCE_SHA = '752711f551834e106ddab23574ff31643f82dd5d44f30cffc6f7f754294e32b7'
MiB = 1024 * 1024
sha = lambda b: hashlib.sha256(b).hexdigest()


def pure(path):
    source = path.read_bytes()
    tree = ast.parse(source.decode('utf-8'))
    names = {'validate_image', 'relative', 'validate_gltf', 'validate_glb'}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert {n.name for n in nodes} == names
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in {'LIMIT', 'CHUNK', 'PAYLOAD_REJECTION_CODES'}:
                # Closed accepted literal arithmetic/dict expressions only.
                values[name] = eval(compile(ast.Expression(node.value), '<accepted-constant>', 'eval'), {'__builtins__': {}})
    namespace = {'struct': struct, 'json': json, 'PurePosixPath': PurePosixPath,
                 'base64': base64, 're': re, 'unquote': unquote, **values}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), '<pure-validators>', 'exec'), namespace)
    return namespace


def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


def png(width=1, height=1, encoded_size=None):
    compressor = zlib.compressobj()
    row = bytes(1 + width * 4)
    compressed = b''.join(compressor.compress(row) for _ in range(height)) + compressor.flush()
    head = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
    pixels = chunk(b'IDAT', compressed)
    tail = chunk(b'IEND', b'')
    extra = b''
    if encoded_size is not None:
        # Valid private ancillary PNG chunk supplies exact encoded-byte boundary;
        # it does not increase decoded pixels. This is synthetic test data only.
        size = encoded_size - len(head + pixels + tail) - 12
        assert size >= 0
        extra = chunk(b'qaAA', bytes(size))
    return head + extra + pixels + tail


def glb(images):
    binary = bytearray()
    views = []
    for image in images:
        views.append({'buffer': 0, 'byteOffset': len(binary), 'byteLength': len(image)})
        binary += image
        binary += bytes(-len(binary) % 4)
    doc = {'asset': {'version': '2.0'}, 'buffers': [{'byteLength': len(binary)}],
           'bufferViews': views, 'images': [{'bufferView': i, 'mimeType': 'image/png'} for i in range(len(images))]}
    body = json.dumps(doc, separators=(',', ':')).encode()
    body += b' ' * (-len(body) % 4)
    return struct.pack('<5I', 0x46546c67, 2, 28 + len(body) + len(binary), len(body), 0x4e4f534a) + body + struct.pack('<II', len(binary), 0x004e4942) + binary


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = pure(BASE)
        cls.new = pure(SOURCE)
        cls.temp = tempfile.TemporaryDirectory(prefix='image16-synthetic-', dir=HERE)
        cls.root = Path(cls.temp.name).resolve()
        assert cls.root.is_relative_to(HERE.resolve())

    @classmethod
    def tearDownClass(cls):
        assert cls.root.is_relative_to(HERE.resolve())
        cls.temp.cleanup()

    def validate(self, name, images, namespace=None):
        path = self.root / (name + '.glb')
        path.write_bytes(glb(images))
        return (namespace or self.new)['validate_glb'](path)

    def test_exact_one_line_delta_and_unchanged_wire_contract(self):
        old, new = BASE.read_bytes(), SOURCE.read_bytes()
        self.assertEqual(sha(old), BASE_SHA)
        self.assertEqual(sha(new), SOURCE_SHA)
        self.assertEqual(new, old.replace(b"if view['byteLength'] > 8 * 1024 * 1024:",
                                         b"if view['byteLength'] > 16 * 1024 * 1024:"))
        self.assertEqual(self.new['PAYLOAD_REJECTION_CODES'], self.old['PAYLOAD_REJECTION_CODES'])
        self.assertEqual(self.new['PAYLOAD_REJECTION_CODES']['Embedded image size limit'], 'PAYLOAD_IMAGE_BYTES_LIMIT')

    def test_old_boundary_plus_one_now_passes(self):
        data = png(encoded_size=8 * MiB + 1)
        with self.assertRaisesRegex(ValueError, '^Embedded image size limit$'):
            self.validate('old-plus-one', [data], self.old)
        self.assertEqual(self.validate('new-plus-one', [data])['asset']['version'], '2.0')

    def test_exact_16MiB_passes(self):
        data = png(encoded_size=16 * MiB)
        self.assertEqual(len(data), 16 * MiB)
        self.assertEqual(self.validate('exact16', [data])['asset']['version'], '2.0')

    def test_above_16MiB_rejects_with_same_typed_mapping(self):
        with self.assertRaisesRegex(ValueError, '^Embedded image size limit$') as caught:
            self.validate('over16', [png(encoded_size=16 * MiB + 1)])
        self.assertEqual(self.new['PAYLOAD_REJECTION_CODES'][str(caught.exception)], 'PAYLOAD_IMAGE_BYTES_LIMIT')

    def test_axis_decoded_and_aggregate_guards_unchanged(self):
        one4k = png(4096, 4096)
        self.assertEqual(self.new['validate_image'](one4k), 64 * MiB)
        self.validate('one4k', [one4k])
        with self.assertRaisesRegex(ValueError, '^Image dimension/memory limit$'):
            self.validate('axis4097', [png(4097, 1)])
        with self.assertRaisesRegex(ValueError, '^Decoded image memory budget$'):
            self.validate('aggregate', [one4k, png()])

    def test_total_payload_and_chunk_guards_unchanged(self):
        self.assertEqual(self.new['LIMIT'], 32 * MiB)
        self.assertEqual(self.new['CHUNK'], 256 * 1024)
        # Exact one-line source equality above also covers unchanged upload,
        # offset, provenance, Clean/Raw and prequeue proof branches.
        self.assertIn(b"upload['size'] + len(data) > LIMIT", SOURCE.read_bytes())


def owner_file(path, output):
    expected = '53e18bea948e05c2eac130c0765dbf6a23a5dc5ebc168ba1233839c4a56f614d'
    before = path.read_bytes()
    assert sha(before) == expected
    base = pure(BASE)
    new = pure(SOURCE)
    try:
        base['validate_glb'](path)
        raise AssertionError('Expected previous byte-cap refusal')
    except ValueError as error:
        assert str(error) == 'Embedded image size limit'
    doc = new['validate_glb'](path)
    assert sha(path.read_bytes()) == expected
    report = {'status': 'PASS_EXISTING_OWNER_GLB_PURE_VALIDATION', 'sourceSHA256': SOURCE_SHA,
              'assetSHA256': expected, 'assetBytes': len(before), 'baseResult': 'PAYLOAD_IMAGE_BYTES_LIMIT',
              'candidateResult': 'VALIDATE_GLB_PASS', 'meshes': len(doc.get('meshes', [])),
              'images': len(doc.get('images', [])), 'originalUnchanged': True,
              'assetCopies': 0, 'modelPublished': False, 'ReceiverInstances': 0,
              'HTTP': 0, 'MayaCalls': 0, 'installedWrites': 0, 'modelImport': 'NOT_RUN'}
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--asset', type=Path)
    parser.add_argument('--asset-result', type=Path)
    args = parser.parse_args()
    assert bool(args.asset) == bool(args.asset_result)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
    public = {'status': 'PASS' if result.wasSuccessful() else 'FAIL', 'cases': result.testsRun,
              'failures': len(result.failures), 'errors': len(result.errors), 'sourceSHA256': SOURCE_SHA,
              'encodedImageMiB': 16, 'payloadMiB': 32, 'axisPixels': 4096,
              'decodedPerImageAndAggregateMiB': 64, 'typedRejectionPreserved': True,
              'ReceiverInstances': 0, 'HTTP': 0, 'MayaCalls': 0, 'installedWrites': 0}
    (HERE / 'qa-results.json').write_text(json.dumps(public, indent=2) + '\n', encoding='utf-8')
    if not result.wasSuccessful():
        raise SystemExit(1)
    if args.asset:
        owner_file(args.asset, args.asset_result)

"""Owned GLB fixtures exercise byte ranges and source identity without a DCC."""

import copy
import hashlib
import json
import math
import struct
import unittest
from unittest.mock import patch

from p05 import geometry_input as reader


def glb(doc, data, *, json_bytes=None):
    header = json.dumps(doc, separators=(',', ':')).encode('utf-8') if json_bytes is None else json_bytes
    header += b' ' * (-len(header) % 4)
    data += b'\0' * (-len(data) % 4)
    return (struct.pack('<4sIII4s', b'glTF', 2, 28 + len(header) + len(data), len(header), b'JSON')
            + header + struct.pack('<I4s', len(data), b'BIN\0') + data)


def fixture():
    diagonal = 1 / math.sqrt(2)
    points = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]
    uvs = [(0, 0), (1, 0), (0, 1)]
    # Interleaved POSITION, NORMAL, UV0 with an independently located uint16 index view.
    data = b''.join(struct.pack('<8f', *point, diagonal, diagonal, 0, *uv) for point, uv in zip(points, uvs))
    data += struct.pack('<3H', 2, 0, 1)
    doc = dict(asset={'version': '2.0'}, scenes=[{'nodes': [0]}], nodes=[{'mesh': 0}],
               meshes=[{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2},
                                        'indices': 3, 'material': 1}]}], materials=[{}, {}],
               buffers=[{'byteLength': len(data)}], bufferViews=[
                   {'buffer': 0, 'byteLength': 96, 'byteStride': 32, 'target': 34962},
                   {'buffer': 0, 'byteOffset': 96, 'byteLength': 6, 'target': 34963}],
               accessors=[dict(bufferView=0, byteOffset=offset, componentType=5126, count=3, type=kind)
                          for offset, kind in ((0, 'VEC3'), (12, 'VEC3'), (24, 'VEC2'))]
               + [dict(bufferView=1, componentType=5123, count=3, type='SCALAR')])
    return doc, data


class GeometryInputTests(unittest.TestCase):
    def assertVector(self, actual, expected):
        self.assertEqual(len(actual), len(expected))
        for component, oracle in zip(actual, expected):
            self.assertAlmostEqual(component, oracle, places=6)

    def test_active_hierarchy_source_order_and_reflected_normal(self):
        doc, data = fixture()
        mesh = doc['meshes'][0]
        mesh['name'] = 'Source Hand'
        doc['meshes'].extend([{'primitives': [{'mode': 1}]}, copy.deepcopy(mesh)])
        mesh['primitives'].append({'attributes': {'POSITION': 0}})
        s = math.sqrt(.5)
        doc['nodes'] = [dict(children=[1], translation=[2, 3, 4]),
                        dict(mesh=0, name='L Hand', rotation=[0, 0, s, s], scale=[-2, 1, 2], translation=[1, 2, 0]),
                        dict(mesh=1, skin=0),
                        dict(mesh=2, matrix=[0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1, 0, 2, 7, 11, 1])]
        doc['scenes'] = [{'nodes': [2]}, {'nodes': [3, 0]}]
        doc['scene'] = 1
        raw = glb(doc, data)
        digest = hashlib.sha256(raw).digest()
        parts = reader.read_parts(raw)
        self.assertEqual(digest, hashlib.sha256(raw).digest())
        self.assertEqual([p['id'] for p in parts], ['n3:m2:p0', 'n1:m0:p0', 'n1:m0:p1'])
        self.assertEqual([(p['node_index'], p['mesh_index'], p['primitive_index']) for p in parts],
                         [(3, 2, 0), (1, 0, 0), (1, 0, 1)])
        self.assertEqual(parts[0]['positions'], [(2, 8, 11), (1, 7, 11), (2, 7, 12)])
        self.assertFalse(parts[0]['is_reflected'])
        child, plain = parts[1:]
        self.assertTrue(child['is_reflected'])
        self.assertEqual(child['name_hint'], 'L Hand Source Hand')
        for point, expected in zip(child['positions'], [(3, 3, 4), (2, 5, 4), (3, 5, 6)]):
            self.assertVector(point, expected)
        self.assertVector(child['normals'][2], [-2 / math.sqrt(5), -1 / math.sqrt(5), 0])
        self.assertEqual(child['triangles'], [(2, 0, 1)])
        self.assertEqual(child['uvs'], [(0, 0), (1, 0), (0, 1)])
        self.assertEqual(child['material'], 1)
        self.assertEqual(plain['triangles'], [(0, 1, 2)])
        for field in ('uvs', 'normals', 'material'):
            self.assertIsNone(plain[field])

    def test_mesh_instances_keep_individual_world_frames_and_vertex_identity(self):
        doc, data = fixture()
        doc['scenes'][0]['nodes'] = [1, 0]
        doc['nodes'].append({'mesh': 0, 'translation': [3, 0, 0]})
        parts = reader.read_parts(glb(doc, data))
        self.assertEqual([p['id'] for p in parts], ['n1:m0:p0', 'n0:m0:p0'])
        self.assertEqual(parts[0]['positions'][parts[0]['triangles'][0][0]], (3, 0, 1))
        self.assertEqual(parts[1]['positions'][parts[1]['triangles'][0][0]], (0, 0, 1))

    def test_utf8_extras_are_inert_and_normalized_uv_is_numeric(self):
        doc, data = fixture()
        doc['extras'] = {'source': 'https://example.invalid/source', 'metadata': {'uri': '../inert'}}
        doc['nodes'][0]['name'] = 'кисть' * 90
        data += b'\0' * 2 + bytes([0, 128, 0, 0, 255, 0, 0, 0, 64, 128, 0, 0])
        doc['buffers'][0]['byteLength'] = len(data)
        doc['bufferViews'].append({'buffer': 0, 'byteOffset': 104, 'byteLength': 12, 'byteStride': 4})
        doc['accessors'][2] = dict(bufferView=2, componentType=5121, count=3, type='VEC2', normalized=True)
        part, = reader.read_parts(glb(doc, data))
        self.assertEqual(len(part['name_hint']), 80)
        self.assertVector(part['uvs'][0], [0, 128 / 255])
        self.assertVector(part['uvs'][1], [1, 0])

    def test_malformed_and_ambiguous_graphs_hold(self):
        changes = [({'scene': True}, 'SCENE'), ({'scenes': [{'nodes': [0]}, {'nodes': [0]}]}, 'SCENE'),
                   ({'scenes': [{'nodes': [0, 0]}]}, 'SCENE_GRAPH'),
                   ({'nodes': [{'children': [1, 2]}, {'children': [2]}, {'mesh': 0}]}, 'SCENE_GRAPH'),
                   ({'nodes': [{'mesh': 0}, {'children': [0]}]}, 'SCENE_GRAPH'),
                   ({'nodes': [{'children': [1]}, {'mesh': 0}, {'children': [1]}]}, 'SCENE_GRAPH'),
                   ({'nodes': [{'children': [1]}, {'children': [0]}]}, 'SCENE_GRAPH'),
                   ({'nodes': [{'children': [True]}]}, 'SCENE_GRAPH'),
                   ({'nodes': [{}]}, 'EMPTY_SCENE'), ({'nodes': [{'mesh': -1}]}, 'MESH')]
        for change, code in changes:
            with self.subTest(change=change):
                doc, data = fixture()
                doc.update(change)
                with self.assertRaisesRegex(ValueError, '^HOLD_GLB_' + code + '$'):
                    reader.read_parts(glb(doc, data))

    def test_unsafe_or_unsupported_semantics_never_reach_geometry(self):
        cases = [(['buffers', 0], 'uri', '../payload.bin', 'URI'), ([], 'images', [{'uri': 'file:///x'}], 'URI'),
                 ([], 'extensionsUsed', ['DRACO'], 'EXTENSION'),
                 (['bufferViews', 0], 'extensions', {'EXT_meshopt_compression': {}}, 'EXTENSION'),
                 ([], 'animations', [{}], 'ANIMATION'), (['nodes', 0], 'skin', 0, 'DEFORMATION'),
                 (['nodes', 0], 'weights', [1], 'DEFORMATION'), (['meshes', 0], 'weights', [], 'DEFORMATION'),
                 (['meshes', 0, 'primitives', 0], 'targets', [{}], 'DEFORMATION'),
                 (['meshes', 0, 'primitives', 0], 'mode', 5, 'TOPOLOGY'),
                 (['meshes', 0, 'primitives', 0, 'attributes'], 'JOINTS_0', 0, 'ATTRIBUTE'),
                 (['meshes', 0, 'primitives', 0, 'attributes'], 'indices', 3, 'ATTRIBUTE'),
                 (['meshes', 0, 'primitives', 0], 'material', True, 'MATERIAL'),
                 (['nodes', 0], 'scale', [1, 0, 1], 'SINGULAR_TRANSFORM'),
                 (['nodes', 0], 'rotation', [1, 1, 1, 1], 'TRANSFORM'),
                 (['nodes', 0], 'matrix', [1] * 16, 'TRANSFORM'),
                 (['accessors', 0], 'sparse', {}, 'ACCESSOR'), (['bufferViews', 0], 'buffer', False, 'VIEW'),
                 (['bufferViews', 0], 'byteLength', 5_000_000, 'VIEW'),
                 (['bufferViews', 0], 'byteStride', 255, 'ACCESSOR_RANGE'),
                 (['accessors', 0], 'byteOffset', 4 + 96, 'ACCESSOR_RANGE'),
                 (['accessors', 0], 'count', True, 'LIMIT'),
                 (['accessors', 0], 'count', 100_001, 'LIMIT'),
                 (['accessors', 1], 'count', 2, 'ATTRIBUTE_COUNT'),
                 (['accessors', 3], 'count', 2, 'TOPOLOGY')]
        for path, key, value, code in cases:
            with self.subTest(path=path, key=key, code=code):
                doc, data = fixture()
                target = doc
                for item in path:
                    target = target[item]
                target[key] = value
                with self.assertRaisesRegex(ValueError, '^HOLD_GLB_' + code + '$'):
                    reader.read_parts(glb(doc, data))

    def test_binary_nonfinite_alignment_and_range(self):
        for offset, value, code in ((0, math.nan, 'POSITION'), (12, math.inf, 'NORMAL'), (24, math.nan, 'UV')):
            with self.subTest(code=code):
                doc, data = fixture()
                raw = glb(doc, data[:offset] + struct.pack('<f', value) + data[offset+4:])
                with self.assertRaisesRegex(ValueError, '^HOLD_GLB_' + code + '$'):
                    reader.read_parts(raw)
        doc, data = fixture()
        with self.assertRaisesRegex(ValueError, 'HOLD_GLB_INDICES'):
            reader.read_parts(glb(doc, data[:96] + struct.pack('<3H', 2, 12, 1)))
        doc['accessors'][0]['byteOffset'] = 1
        with self.assertRaisesRegex(ValueError, 'HOLD_GLB_ACCESSOR_RANGE'):
            reader.read_parts(glb(doc, data))

    def test_header_types_padding_and_strict_json(self):
        doc, data = fixture()
        encoded = json.dumps(doc).encode()
        for malformed in (encoded.replace(b'"asset":', b'"asset":{},"asset":', 1),
                          encoded.replace(b'"asset":', b'"extras":1e999,"asset":', 1), b'\xff'):
            with self.subTest(malformed=malformed[:35]), self.assertRaisesRegex(ValueError, 'HOLD_GLB_JSON'):
                reader.read_parts(glb(doc, data, json_bytes=malformed))
        raw = glb(doc, data)
        for payload, code in ((bytearray(raw), 'SIZE'), (raw[:-1], 'HEADER'), (raw[:-1] + b'x', 'BUFFER')):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, 'HOLD_GLB_' + code):
                reader.read_parts(payload)
        doc['nodes'][0].update(matrix=[1, 0, 0, 0] * 4, translation=[0, 0, 0])
        with self.assertRaisesRegex(ValueError, 'HOLD_GLB_TRANSFORM'):
            reader.read_parts(glb(doc, data))

    def test_expanded_budgets_count_mesh_instances(self):
        doc, data = fixture()
        doc['nodes'].append({'mesh': 0})
        doc['scenes'][0]['nodes'].append(1)
        raw = glb(doc, data)
        for key, cap in (('MAX_PARTS', 1), ('MAX_VERTICES', 5), ('MAX_TRIANGLES', 1)):
            with self.subTest(limit=key), patch.object(reader, key, cap), self.assertRaisesRegex(ValueError, 'HOLD_GLB_LIMIT'):
                reader.read_parts(raw)

    def test_deep_graph_is_iterative_and_binary_scan_is_interruptible(self):
        doc, data = fixture()
        doc['nodes'] = [{'children': [i + 1]} for i in range(1100)] + [{'mesh': 0}]
        self.assertEqual(reader.read_parts(glb(doc, data))[0]['id'], 'n1100:m0:p0')
        count = 9_000
        doc['nodes'] = [{'mesh': 0}]
        data = struct.pack('<3f', 0, 1, 2) * count
        doc['meshes'] = [{'primitives': [{'attributes': {'POSITION': 0}}]}]
        doc['accessors'] = [dict(bufferView=0, componentType=5126, count=count, type='VEC3')]
        doc['bufferViews'] = [dict(buffer=0, byteLength=len(data))]
        doc['buffers'] = [dict(byteLength=len(data))]
        calls = 0
        cancel = ValueError('HOLD_CANCELLED')

        def stop():
            nonlocal calls
            calls += 1
            if calls == 7:
                raise cancel

        raw = glb(doc, data)
        with self.assertRaises(ValueError) as result:
            reader.read_parts(raw, check=stop)
        self.assertIs(result.exception, cancel)
        self.assertEqual(calls, 7)


if __name__ == '__main__':
    unittest.main()

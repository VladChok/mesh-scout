import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / name) for name in ('tripo-p013', 'payload/maya')]
from capture_indices import index_audit
from local_seams import _accommodate_cross_groups, preview_local
from weld_routes import chain_groups, options


class HybridWeld(unittest.TestCase):
    def touching_strips(self):
        points = [(x, y, 0) for limits in ((-1, 0), (0, 1)) for y in range(5) for x in limits]
        faces = [tri for start in (0, 10) for a in range(start, start + 8, 2)
                 for tri in ([a, a + 1, a + 3], [a, a + 3, a + 2])]
        return {'points': points, 'faces': faces, 'materials': ['one'] * len(faces),
                'uvs': {'map1': {'ids': [i for f in faces for i in f], 'u': [p[0] for p in points],
                                 'v': [p[1] for p in points]}}, 'normals': [(0, 0, 1)] * (3 * len(faces))}

    def plan(self, state, route, ids=None):
        return preview_local(state['points'], state['faces'], state['materials'], None,
                             topology_witness=True, **options(route, state, ids))

    def test_geometry_and_corner_values_alone_are_insufficient(self):
        state = self.touching_strips()
        _, untrusted = self.plan(state, 'AB')
        self.assertEqual(untrusted['cross_component_paired_edges'], 4)
        for route in ('A', 'AB-id', 'AC-id'):
            with self.subTest(route=route), self.assertRaisesRegex(ValueError, 'LOCAL_NO_SAFE_PAIRS'):
                self.plan(state, route, list(range(len(state['points']))))

    def test_short_proven_seam_is_available_to_source_index_route_only(self):
        state = self.touching_strips()
        ids = list(range(20))
        ids[10], ids[12] = 1, 3
        with self.assertRaisesRegex(ValueError, 'LOCAL_NO_SAFE_PAIRS'):
            self.plan(state, 'AB-id', ids)
        mapping, report = self.plan(state, 'AC-id', ids)
        self.assertEqual(report['cross_component_paired_edges'], 1)
        self.assertEqual((mapping[10], mapping[12]), (1, 3))
        self.assertEqual(mapping[14], 14)

    def test_three_component_chain_is_ambiguous(self):
        points = [(i, 0, 0) for i in range(4)] * 3
        rows = [(0, 1, (i, i, i + 1), (i + 3, i + 5, i + 4)) for i in range(3)]
        self.assertEqual(len(list(chain_groups(rows, points))), 1)
        rows.append((0, 2, (7, 1, 2), (8, 10, 9)))
        self.assertEqual(list(chain_groups(rows, points)), [])

    def test_conflicts_keep_indexed_pairs_and_reject_entire_cross_group(self):
        indexed = [(0, 1, 1, 0)]
        overlap = [(1, 2, 2, 1)]
        bad = [(3, 4, 4, 3), (4, 5, 5, 4)]
        good = [(6, 7, 7, 6)]

        def audit(pairs, protected):
            self.assertEqual(pairs[0], indexed[0])
            self.assertNotIn(overlap[0], pairs)
            return pairs, {3} if bad[0] in pairs else set()

        plan, cross = _accommodate_cross_groups([overlap, bad, good], indexed, list(range(8)), set(), audit)
        self.assertEqual((plan, cross), ((indexed + good, set()), 1))

    def test_source_index_reused_at_different_positions_is_rejected(self):
        state = self.touching_strips()
        with self.assertRaisesRegex(ValueError, 'WELD_SOURCE_INDEX_POSITION_MISMATCH'):
            self.plan(state, 'AC-id', [0, 0, *range(2, 20)])


class GlbIndices(unittest.TestCase):
    def test_reused_accessor_within_a_mesh_has_index_overlap(self):
        positions = {'bufferView': 0, 'count': 4, 'type': 'VEC3', 'componentType': 5126}
        index = {'bufferView': 1, 'count': 3, 'type': 'SCALAR', 'componentType': 5123}
        p = {'attributes': {'POSITION': 0}, 'indices': 2}
        q = {'attributes': {'POSITION': 0}, 'indices': 3}
        data = bytes(48) + struct.pack('<6H', 0, 1, 2, 2, 1, 3)
        info = {'asset': {'version': '2.0'}, 'nodes': [{'mesh': 0}], 'meshes': [{'primitives': [p, q]}],
                'buffers': [{'byteLength': len(data)}], 'accessors': [positions, positions, index, index | {'bufferView': 2}],
                'bufferViews': [{'buffer': 0, 'byteLength': 48}, {'buffer': 0, 'byteOffset': 48, 'byteLength': 6},
                                {'buffer': 0, 'byteOffset': 54, 'byteLength': 6}]}
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / 'source.glb'

            def check(expected):
                payload = json.dumps(info).encode()
                payload += b' ' * (-len(payload) % 4)
                file.write_bytes(struct.pack('<5I', 0x46546C67, 2, 28 + len(payload) + len(data), len(payload), 0x4E4F534A)
                                 + payload + struct.pack('<2I', len(data), 0x004E4942) + data)
                self.assertEqual(index_audit(file)['shared_index_domains'], expected)

            check([{'mesh': 0, 'position_accessor': 0, 'primitives': [0, 1], 'reused_source_indices': 2}])
            q['attributes']['POSITION'] = 1
            check([])
            q['attributes']['POSITION'] = 0
            info['meshes'] = [{'primitives': [p]}, {'primitives': [q]}]
            info['nodes'].append({'mesh': 1})
            check([])


if __name__ == '__main__':
    unittest.main()

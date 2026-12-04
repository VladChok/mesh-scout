import importlib.util
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'payload/maya'))
from local_seams import _boundary_conflicts, preview_local, validate_corner_data


class LocalSeams(unittest.TestCase):
    def fixture(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 0, 0), (0, 0, 0), (0, -1, 0),
                  (5, 0, 0), (6, 0, 0), (5, 1, 0), (5, -1, 0), (5, 0, 1)]
        faces = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [7, 6, 9], [6, 7, 10]]
        return points, faces

    def test_weld_leaves_nonmanifold_edges_and_positions_intact(self):
        points, faces = self.fixture()
        mapping, row = preview_local(points, faces, ['one'] * len(faces), None)
        self.assertEqual(row['paired_edges'], 1)
        self.assertEqual(row['before']['boundary_edges'] - row['after']['boundary_edges'], 2)
        self.assertEqual(row['after']['nonmanifold_edges'], 1)
        self.assertEqual(mapping[6:], list(range(6, len(points))))
        self.assertEqual(points, [points[i] for i in mapping])

    def test_no_cross_material_or_nearby_point_weld(self):
        points, faces = self.fixture()
        with self.assertRaisesRegex(ValueError, 'LOCAL_NO_SAFE_PAIRS'):
            preview_local(points, faces, ['one', 'another', 'one', 'one', 'one'], None)
        points[3] = (1.000001, 0, 0)
        with self.assertRaisesRegex(ValueError, 'LOCAL_NO_SAFE_PAIRS'):
            preview_local(points, faces, ['one'] * len(faces), None)

    def test_only_localizes_known_defects(self):
        points, faces = self.fixture()
        with self.assertRaisesRegex(ValueError, 'LOCAL_EXISTING_DEFECT_REQUIRED'):
            preview_local(points[:6], faces[:2], ['one', 'one'], None)

    def test_duplicate_face_positions_are_not_joined(self):
        points, faces = self.fixture()
        size = len(points)
        points.extend(points[i] for i in faces[0])
        faces.append([size, size + 1, size + 2])
        with self.assertRaisesRegex(ValueError, 'LOCAL_NO_SAFE_PAIRS'):
            preview_local(points, faces, ['one'] * len(faces), None)

    def test_opposing_faces_are_protected_while_distant_seams_are_repaired(self):
        tetrahedron = [(3, 0, 0), (4, 0, 0), (3, 1, 0), (3, 0, 1)]
        opposite = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        points = opposite + opposite[::-1]
        faces = [[0, 1, 2], [3, 4, 5]]
        for corners in ((0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)):
            start = len(points)
            points.extend(tetrahedron[i] for i in corners)
            faces.append([start, start + 1, start + 2])
        mapping, report = preview_local(points, faces, ['one'] * len(faces), None, protect_opposing=True)
        self.assertEqual(report['protected_opposing_edges'], 3)
        self.assertEqual(mapping[:6], list(range(6)))
        self.assertEqual(report['paired_edges'], 6)
        self.assertEqual(report['after']['boundary_edges'], 6)

        faces.pop()
        with self.assertRaisesRegex(ValueError, 'LOCAL_UNMATCHED_OPEN_BOUNDARY'):
            preview_local(points, faces, ['one'] * len(faces), None, protect_opposing=True)

    def test_open_shell_weld_keeps_the_outer_border_across_materials(self):
        points = [(x, y, 0) for y in range(5) for x in range(5)]
        faces = []
        for y in range(4):
            for x in range(4):
                a = 5 * y + x
                faces.extend(([a, a + 1, a + 6], [a, a + 6, a + 5]))
        points.append(points[12])
        face = next(row for row in faces if row == [12, 13, 18])
        face[0] = 25
        materials = ['two' if row is face else 'one' for row in faces]
        mapping, report = preview_local(points, faces, materials, None, topology_witness=True)
        self.assertEqual(mapping[25], 12)
        self.assertEqual(report['protected_open_edges'], 16)
        self.assertEqual(report['after']['boundary_edges'], 16)

        face[0] = 12
        points[25] = points[10]
        boundary_face = next(row for row in faces if row == [10, 11, 16])
        boundary_face[0] = 25
        mapping, report = preview_local(points, faces, materials, None, topology_witness=True)
        self.assertEqual(mapping[25], 10)
        self.assertEqual(report['after']['boundary_edges'], 16)

    def test_corner_validation_accepts_differences_and_rejects_incomplete_uv(self):
        state = {'faces': [[0, 1, 2], [0, 2, 3]], 'normal_locks': [False] * 6,
                 'normals': [(0, 0, 1)] * 3 + [(0, 1, 0)] * 3,
                 'uvs': {'map1': {'counts': [3, 3], 'ids': list(range(6)),
                                 'u': [0, 1, 1, 4, 5, 4], 'v': [0, 0, 1, 0, 1, 1]}}}
        validate_corner_data(state)
        state['uvs']['map1']['ids'].pop()
        with self.assertRaisesRegex(ValueError, 'LOCAL_OPEN_COMPLETE_UV_REQUIRED'):
            validate_corner_data(state)

    def test_long_identical_boundary_cannot_join_separate_components(self):
        points = [(x, y, 0) for bounds in ((-1, 0), (0, 1)) for y in range(5) for x in bounds]
        faces = [row for start in (0, 10) for a in range(start, start + 8, 2)
                 for row in ([a, a + 1, a + 3], [a, a + 3, a + 2])]
        with self.assertRaisesRegex(ValueError, 'LOCAL_NO_SAFE_PAIRS'):
            preview_local(points, faces, ['one'] * len(faces), None, topology_witness=True)

    def test_boundary_audit_rejects_an_unselected_edge_closed_by_other_pairs(self):
        seam = ((0, 0, 0), (1, 0, 0))
        adjacent = ((1, 0, 0), (1, 1, 0))
        before = {seam: [(0, 0, 1), (1, 3, 2)], adjacent: [(2, 3, 4)]}
        candidate = {(0, 1): [(0, 0, 1), (1, 1, 0)], (1, 4): [(2, 1, 4)]}
        mapping = [0, 1, 0, 1, 4]
        self.assertEqual(_boundary_conflicts(before, candidate, mapping, {seam}), set())
        self.assertEqual(_boundary_conflicts(before, candidate, mapping, set()), set(seam))


class ReceiverIsolation(unittest.TestCase):
    def test_panel_does_not_publish_bundled_modules_to_maya(self):
        maya = ModuleType('maya')
        maya.cmds = ModuleType('maya.cmds')
        api = ModuleType('maya.api')
        api.OpenMaya = ModuleType('maya.api.OpenMaya')
        clean = ModuleType('mesh_scout_clean_maya')
        clean._fn, clean.mesh_snapshot = object(), object()
        spec = importlib.util.spec_from_file_location('import_job', Path(__file__).with_name('import_job.py'))
        module = importlib.util.module_from_spec(spec)
        with patch.object(sys, 'path', sys.path[:]), patch.dict(sys.modules, {
                'maya': maya, 'maya.api': api, 'mesh_scout_clean_maya': clean}):
            path_before = sys.path[:]
            spec.loader.exec_module(module)
            self.assertEqual(sys.path, path_before)
            self.assertIs(module.mesh_snapshot, clean.mesh_snapshot)


if __name__ == '__main__':
    unittest.main()

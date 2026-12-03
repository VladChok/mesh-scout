import importlib.util
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'payload/maya'))
from local_seams import preview_local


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

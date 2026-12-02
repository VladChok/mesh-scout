"""Safety regressions for bounded weld Apply and portable Smart Quads."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tests'))
from test_geometry_repair import uv_cube
from mesh_scout_geometry_repair import apply_repair, preview_repair
from smart_quads import pairs


class ToleranceTests(unittest.TestCase):
    def test_explicit_gap_can_close_without_uv_changes(self):
        points, faces, uv = uv_cube()
        points[0] = (-0.99996, -1, -1)
        self.assertIsNone(preview_repair(points, faces, corner_uvs=uv)[0])
        self.assertIsNone(preview_repair(points, faces, corner_uvs=uv, tolerance_percent=0.001)[0])
        mapping, report = preview_repair(points, faces, corner_uvs=uv, tolerance_percent=0.005)
        self.assertIsNotNone(mapping, report)
        self.assertEqual(report['after']['vertices'], 8)
        self.assertEqual(report['after']['boundary_edges'], 0)
        self.assertEqual(report['before']['uv_shells'], report['after']['uv_shells'])
        self.assertAlmostEqual(report['shape_deviation'], 4e-5)
        self.assertEqual(apply_repair(points, faces, corner_uvs=uv, preview_hash=report['preview_hash'],
                                     tolerance_percent=0.005)[0], mapping)
        self.assertIsNone(apply_repair(points, faces, corner_uvs=uv, preview_hash=report['preview_hash'],
                                      tolerance_percent=0.01)[0])

    def test_no_welding_open_contacts_and_unsupported_tolerance(self):
        points = [(0,0,0),(1,0,0),(0,1,0),(1,1e-5,0),(0,1e-5,0),(1,-1,0)]
        faces = [(0,1,2),(3,4,5)]
        mapping, report = preview_repair(points, faces, tolerance_percent=0.01)
        self.assertIsNone(mapping)
        self.assertIn('TOLERANCE_CROSS_COMPONENT', report['reason'])
        self.assertIsNone(preview_repair(points, faces, tolerance_percent=0.03)[0])


class QuadTests(unittest.TestCase):
    def setup_quad(self):
        return {'positions': [(0,0,0),(1,0,0),(1,1,0),(0,1,0)], 'triangles':[(0,1,2),(0,2,3)],
                'uvs':[(0,0),(1,0),(1,1),(0,1)], 'normals':[(0,0,1)]*4}

    def test_quad_retains_affine_attributes(self):
        polygons, count = pairs(self.setup_quad())
        self.assertEqual(count, 1)
        self.assertEqual(len(polygons[0]), 4)

    def test_distorted_interpolation_and_fold_hold(self):
        part = self.setup_quad()
        part['uvs'][3] = (.2, .8)
        self.assertEqual(pairs(part)[1], 0)
        part = self.setup_quad()
        part['positions'][3] = (0,1,.1)
        self.assertEqual(pairs(part)[1], 0)
        part = self.setup_quad()
        part['normals'][3] = (.2,0,math.sqrt(.96))
        self.assertEqual(pairs(part)[1], 0)


if __name__ == '__main__':
    unittest.main()

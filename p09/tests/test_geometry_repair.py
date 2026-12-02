"""Exact seam repair keeps source positions and ordered face corners intact."""

import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'payload' / 'maya'))
from mesh_scout_geometry_repair import apply_repair, preview_repair


def uv_cube(offset=(0, 0, 0)):
    corners = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
               (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
    sides = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    points, faces, uvs = [], [], []
    for side, indices in enumerate(sides):
        base = len(points)
        points.extend(tuple(a + b for a, b in zip(corners[index], offset)) for index in indices)
        x, y = (side % 3) / 3, (side // 3) / 2
        uv = [(x, y), (x + .2, y), (x + .2, y + .2), (x, y + .2)]
        for triangle in [(0, 1, 2), (0, 2, 3)]:
            faces.append([base + index for index in triangle])
            uvs.append([uv[index] for index in triangle])
    return points, faces, uvs


class ExactTopologyRepairTest(unittest.TestCase):
    def test_cube_preserves_all_corners_and_separates_uv_topology(self):
        points, faces, uvs = uv_cube()
        mapping, report = preview_repair(points, faces, corner_uvs=uvs)
        self.assertEqual(report['status'], 'PASS', report)
        self.assertEqual((report['before']['vertices'], report['after']['vertices']), (24, 8))
        self.assertEqual((report['before']['boundary_edges'], report['after']['boundary_edges']), (24, 0))
        self.assertEqual((report['before']['uv_shells'], report['after']['uv_shells']), (6, 6))
        self.assertEqual((report['before']['triangles'], report['after']['triangles']), (12, 12))
        self.assertEqual(report['shape_deviation'], 0)
        self.assertEqual(report['merges'], 16)
        self.assertNotEqual(report['input_geometry_sha256'], report['output_geometry_sha256'])
        self.assertTrue(all(points[index] == points[mapping[index]] for face in faces for index in face))
        applied, measured = apply_repair(points, faces, corner_uvs=uvs, preview_hash=report['preview_hash'])
        self.assertEqual(applied, mapping)
        self.assertEqual(measured, report)

    def test_preview_is_bound_to_corner_data_and_explicit_apply(self):
        points, faces, uvs = uv_cube()
        _, report = preview_repair(points, faces, corner_uvs=uvs)
        uvs[0][0] = (.01, .01)
        for preview_hash in (report['preview_hash'], None, ''):
            applied, result = apply_repair(points, faces, corner_uvs=uvs, preview_hash=preview_hash)
            self.assertIsNone(applied)
            self.assertIn('PREVIEW_CHANGED', result['reason'])
            self.assertEqual(result['merges'], 0)

    def test_unrelated_open_component_is_retained(self):
        points, faces, _ = uv_cube()
        start = len(points)
        points.extend([(10, 0, 0), (11, 0, 0), (10, 1, 0)])
        faces.append([start, start + 1, start + 2])
        mapping, report = preview_repair(points, faces)
        self.assertEqual(report['status'], 'PASS', report)
        self.assertEqual(mapping[start:], [start, start + 1, start + 2])
        self.assertEqual(report['after']['boundary_edges'], 3)
        self.assertEqual(report['after']['boundary_loops'], 1)

    def test_touching_parts_are_held_at_protected_face_group(self):
        points, faces, _ = uv_cube()
        groups = ['Torso'] * 10 + ['Hat'] * 2
        mapping, report = preview_repair(points, faces, face_groups=groups)
        self.assertIsNone(mapping)
        self.assertIn('PROTECTED_FACE_GROUP_BOUNDARY', report['reason'])
        self.assertTrue(report['samples'][0]['positions'])

    def test_six_parts_and_accessory_keep_their_mesh_boundaries(self):
        points, faces, groups = [], [], []
        names = ('Torso', 'Head', 'Left Arm', 'Right Arm', 'Left Leg', 'Right Leg', 'Hat')
        for index, name in enumerate(names):
            part_points, part_faces, _ = uv_cube((index * 4, 0, 0))
            faces.extend([[index + len(points) for index in face] for face in part_faces])
            groups.extend([name] * len(part_faces))
            points.extend(part_points)
        mapping, report = preview_repair(points, faces, face_groups=groups)
        self.assertEqual(report['status'], 'PASS', report)
        self.assertEqual(report['after']['connected_components'], 7)
        self.assertEqual(report['after']['vertices'], 56)
        for start in range(0, len(points), 24):
            self.assertTrue(all(start <= index < start + 24 for index in mapping[start:start + 24]))

    def test_open_surface_contact_without_provenance_is_held(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 0, 0), (0, 0, 0), (0, -1, 0)]
        mapping, report = preview_repair(points, [[0, 1, 2], [3, 4, 5]])
        self.assertIsNone(mapping)
        self.assertIn('OPEN_BOUNDARY_WITH_SEAM_CANDIDATES', report['reason'])
        self.assertEqual(report['before'], report['after'])

    def test_legitimate_hole_with_no_seam_candidates_is_left_open(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        mapping, report = preview_repair(points, [[0, 1, 2]])
        self.assertEqual(mapping, [0, 1, 2])
        self.assertEqual(report['after']['boundary_loops'], 1)
        self.assertEqual(report['before'], report['after'])

    def test_close_but_distinct_positions_are_never_welded(self):
        points, faces, _ = uv_cube()
        points[0] = (math.nextafter(-1.0, 0), -1, -1)
        mapping, report = preview_repair(points, faces)
        self.assertIsNone(mapping)
        self.assertIn('OPEN_BOUNDARY_WITH_SEAM_CANDIDATES', report['reason'])

    def test_touching_only_at_one_position_never_joins_two_shells(self):
        points, faces, _ = uv_cube()
        extra_points, extra_faces, _ = uv_cube((2, 2, 2))
        faces.extend([[index + len(points) for index in face] for face in extra_faces])
        points.extend(extra_points)
        mapping, report = preview_repair(points, faces)
        self.assertEqual(report['status'], 'PASS', report)
        self.assertEqual(report['after']['connected_components'], 2)
        self.assertEqual(report['after']['duplicate_positions'], 1)
        self.assertEqual(len(set(mapping)), 16)

    def test_opposing_coplanar_sheets_with_different_diagonals_are_held(self):
        points = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)] * 2
        faces = [[0, 1, 2], [0, 2, 3], [4, 7, 5], [5, 7, 6]]
        mapping, report = preview_repair(points, faces)
        self.assertIsNone(mapping)
        self.assertIn('OPPOSING_COINCIDENT_SURFACES', report['reason'])

    def test_ambiguous_seam_is_held_with_coordinates(self):
        points = [(0, 0, 0), (1, 0, 0), (1, 1, 0),
                  (0, 0, 0), (1, 0, 0), (1, -1, 0),
                  (0, 0, 0), (1, 0, 0), (1, 0, 1)]
        mapping, report = preview_repair(points, [[0, 1, 2], [4, 3, 5], [6, 7, 8]])
        self.assertIsNone(mapping)
        self.assertIn('AMBIGUOUS_BOUNDARY_EDGE', report['reason'])
        self.assertEqual(len(report['samples'][0]['faces']), 3)

    def test_malformed_indices_duplicate_faces_winding_and_nonmanifold_are_held(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (2, 0, 0)]
        cases = [([[0, 1, 9]], 'INVALID_FACE_INDEX', 'invalid_index_faces'),
                 ([[0, 1, 1]], 'INVALID_OR_DEGENERATE_FACE', 'repeated_index_faces'),
                 ([[0, 1, 5]], 'ZERO_AREA_OR_COLLAPSED_FACE', 'zero_area_faces'),
                 ([[0, 1, 2], [1, 2, 0]], 'REPEATED_GEOMETRIC_FACE', 'repeated_geometric_faces'),
                 ([[0, 1, 2], [0, 1, 3]], 'SOURCE_INCONSISTENT_WINDING', 'inconsistent_winding_edges'),
                 ([[0, 1, 2], [1, 0, 3], [0, 1, 4]], 'SOURCE_NONMANIFOLD_EDGE', 'nonmanifold_edges')]
        for faces, code, metric in cases:
            with self.subTest(code=code):
                mapping, report = preview_repair(points, faces)
                self.assertIsNone(mapping)
                self.assertIn(code, report['reason'])
                self.assertEqual(report['before'][metric], 1)


if __name__ == '__main__':
    unittest.main()

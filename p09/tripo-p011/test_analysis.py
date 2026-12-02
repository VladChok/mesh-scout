"""Regressions for the bounded tolerance estimate and authored polygon decoder."""
from copy import deepcopy
import unittest

from quad_tool import authored_polygons
from tolerance import estimate


class AnalysisCases(unittest.TestCase):
    def test_tolerance_requires_a_reciprocal_pair_within_current_bound(self):
        part = {'positions': [(0, 0, 0), (1, 0, 0), (0, 1, 0),
                              (1, 4e-5, 0), (0, 4e-5, 0), (1, -1, 0)],
                'triangles': [(0, 1, 2), (3, 4, 5)]}
        original = deepcopy(part)
        self.assertEqual(estimate([part], 0.001)['candidate_pairs'], 0)
        result = estimate([part], 0.005)
        self.assertEqual((result['status'], result['candidate_pairs']), ('PREVIEW_ONLY', 1))
        self.assertAlmostEqual(result['maximum_gap'], 4e-5)
        self.assertEqual(part, original)

    def test_faces_from_different_parts_do_not_pair(self):
        a = {'positions': [(0, 0, 0), (1, 0, 0), (0, 1, 0)], 'triangles': [(0, 1, 2)]}
        b = {'positions': [(1, 1e-5, 0), (0, 1e-5, 0), (1, -1, 0)], 'triangles': [(0, 1, 2)]}
        self.assertEqual(estimate([a,b], 0.01)['candidate_pairs'], 0)

    def test_valid_wound_fan_and_unverified_run(self):
        valid = [(0, 1, 2), (0, 2, 3), (4, 5, 6)]
        self.assertEqual(authored_polygons(valid), ([[0, 1, 2, 3], [4, 5, 6]], 0))
        invalid = [(0, 1, 2), (0, 4, 5), (6, 7, 8)]
        with self.assertRaises(ValueError):
            authored_polygons(invalid)
        self.assertEqual(authored_polygons(invalid, True), ([(0, 1, 2), (0, 4, 5), [6, 7, 8]], 2))


if __name__ == '__main__':
    unittest.main()

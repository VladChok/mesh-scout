"""Source-coordinate symmetry observations have no face or artist pair identities."""

import copy
import unittest
from unittest.mock import patch

from p05 import surface_symmetry as surface


def triangle(x, *, y=0, z=0):
    return [(x, y, z), (x, y + 1, z), (x, y, z + 1)]


def scene(triangles):
    parts = []
    maps = {}
    for index, points in enumerate(triangles):
        pid = f'n{index}:m{index}:p0'
        parts.append(dict(id=pid, positions=points, triangles=[(0, 1, 2)]))
        maps['region-' + str(index)] = dict(part=pid, face_indices=[0])
    return parts, maps


def at_offset(axis, offset):
    return next(c for c in axis['candidates'] if abs(c['offset_m'] - offset) < 1e-8)


class SurfaceSymmetryTests(unittest.TestCase):
    def test_split_indices_and_robust_offset_leave_accessory_unmatched(self):
        left, right = triangle(3), triangle(5)
        # The extra copy on the right has different source indices like a split seam.
        parts, maps = scene([left, right, right.copy(), triangle(15, y=4, z=5)])
        # Neither an unused index nor an excluded degenerate face influences the fit.
        parts[0]['positions'].append((-100, -200, 0))
        parts[0]['triangles'].append((3, 3, 3))
        original = copy.deepcopy(parts)
        rows = surface.surface_candidates(parts, maps)
        self.assertEqual(parts, original)
        self.assertEqual([r['axis'] for r in rows], ['X', 'Y', 'Z'])
        row = rows[0]
        self.assertEqual((row['source_vertex_occurrences'], row['unique_positions'], row['coincident_occurrences']),
                         (12, 9, 3))
        self.assertEqual(row['index_correspondence'], 'NOT_ESTABLISHED')
        self.assertEqual(row['unmatched_policy'], 'PRESERVE')
        fitted = at_offset(row, 4)
        self.assertEqual(fitted['methods'], ['TRANSVERSE_SLICE_VOTE'])
        self.assertGreaterEqual(fitted['slice_votes'], 3)
        self.assertEqual((fitted['matched_off_plane_positions'], fitted['reciprocal_pairs']), (6, 3))
        self.assertEqual((fitted['unmatched_positions'], fitted['ambiguous_positions'], fitted['dense_positions']),
                         (3, 0, 0))
        self.assertAlmostEqual(fitted['off_plane_coverage'], 2 / 3)
        self.assertEqual((fitted['rms_residual_m'], fitted['max_residual_m']), (0, 0))
        self.assertEqual(at_offset(row, 9)['off_plane_coverage'], 0)
        self.assertFalse(row['multiple_supported_offsets'])
        self.assertEqual(rows, surface.surface_candidates(list(reversed(parts)), dict(reversed(list(maps.items())))))

    def test_far_accessory_cannot_set_fit_grid_or_tolerance(self):
        for far in (1000, 1_000_000):
            with self.subTest(offset=far):
                parts, maps = scene([triangle(3), triangle(5), triangle(far, y=far, z=far)])
                row = surface.surface_candidates(parts, maps)[0]
                self.assertEqual((row['fit_positions'], row['unique_positions']), (6, 9))
                self.assertLess(row['tolerance_m'], .05)
                fitted = at_offset(row, 4)
                self.assertEqual((fitted['reciprocal_pairs'], fitted['unmatched_positions']), (3, 3))
                self.assertEqual(at_offset(row, (3 + far) / 2)['reciprocal_pairs'], 0)

    def test_center_only_and_competing_offsets_never_select_an_artist_pair(self):
        parts, maps = scene([triangle(17)])
        row = surface.surface_candidates(parts, maps)[0]
        candidate, = row['candidates']
        self.assertEqual((candidate['status'], candidate['center_positions'], candidate['off_plane_positions']),
                         ('IN_PLANE_ONLY', 3, 0))
        self.assertEqual((candidate['off_plane_coverage'], candidate['reciprocal_pairs']), (0, 0))
        self.assertIsNone(candidate['rms_residual_m'])
        parts, maps = scene([triangle(-4), triangle(-2), triangle(2, y=3, z=4), triangle(4, y=3, z=4)])
        row = surface.surface_candidates(parts, maps)[0]
        self.assertTrue(row['multiple_supported_offsets'])
        self.assertEqual(len(row['candidates']), 3)
        for offset in [-3, 3]:
            candidate = at_offset(row, offset)
            self.assertEqual((candidate['reciprocal_pairs'], candidate['off_plane_coverage']), (3, .5))
            self.assertNotIn('region_pairs', candidate)
            self.assertNotIn('confidence', candidate)

    def test_ambiguous_and_dense_destinations_supply_zero_positive_support(self):
        for layers, category in [(2, 'ambiguous_positions'), (70, 'dense_positions')]:
            with self.subTest(layers=layers):
                parts, maps = scene([triangle(-1)] + [triangle(1 + i*1e-7) for i in range(layers)])
                row = surface.surface_candidates(parts, maps)[0]
                candidate, = row['candidates']
                self.assertEqual(candidate['status'], 'NO_RECIPROCAL_SUPPORT')
                self.assertEqual((candidate['reciprocal_pairs'], candidate['off_plane_coverage']), (0, 0))
                self.assertEqual(candidate[category], row['unique_positions'])
                self.assertIsNone(candidate['max_residual_m'])

    def test_nonzero_residual_and_accounting_for_every_position(self):
        parts, maps = scene([triangle(-1), triangle(1)])
        parts[1]['positions'][2] = (1, 0, 1.0003)
        candidate = at_offset(surface.surface_candidates(parts, maps)[0], 0)
        self.assertEqual(candidate['reciprocal_pairs'], 3)
        self.assertAlmostEqual(candidate['max_residual_m'], .0003)
        self.assertAlmostEqual(candidate['rms_residual_m'], .0003 / 3**.5)
        self.assertEqual(candidate['off_plane_positions'], sum(candidate[key] for key in
                         ('matched_off_plane_positions', 'unmatched_positions', 'ambiguous_positions', 'dense_positions')))

    def test_budget_no_valid_faces_and_cooperative_cancellation(self):
        parts, maps = scene([triangle(-1), triangle(1)])
        with patch.object(surface, 'MAX_PROBED_POSITIONS', 5):
            row = surface.surface_candidates(parts, maps)[0]
        self.assertEqual(row['status'], 'NOT_MEASURED_POSITION_LIMIT')
        self.assertIsNone(row['candidates'][0]['off_plane_coverage'])
        no_faces = surface.surface_candidates(parts, {})
        self.assertTrue(all(r['status'] == 'NOT_MEASURED_NO_SURFACE' and not r['candidates'] for r in no_faces))
        calls = 0
        cancelled = ValueError('HOLD_CANCELLED')

        def stop():
            nonlocal calls
            calls += 1
            if calls == 3:
                raise cancelled

        with self.assertRaises(ValueError) as observed:
            surface.surface_candidates(parts, maps, check=stop)
        self.assertIs(observed.exception, cancelled)


if __name__ == '__main__':
    unittest.main()

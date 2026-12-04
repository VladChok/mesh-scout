from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from v2_lab import build_lab, normal_policy
from v2_lab.hybrid_pairing import hybrid_matching
from v2_lab.normal_policy import NormalPolicy
from v2_lab.quad_pairing import Candidate, clear_choices, global_matching


class Vec(tuple):
    def __sub__(self, other):
        return Vec(a - b for a, b in zip(self, other))

    def __mul__(self, other):
        return sum(a * b for a, b in zip(self, other))

    def length(self):
        return (self * self) ** .5

    def normal(self):
        scale = self.length()
        return Vec(axis / scale for axis in self)


class NormalPolicyTests(unittest.TestCase):
    def test_strict_checks_direction_and_does_not_add_locks(self):
        base = [((0., 0., 1.), False)]
        change = normal_policy.compare(base, [((0., 0., 1.), True)])
        self.assertEqual(change.newly_locked, 1)
        with self.assertRaisesRegex(ValueError, 'Strict Preserve'):
            normal_policy.check_policy(NormalPolicy.STRICT, change, 1)
        normal_policy.check_policy(NormalPolicy.LOCK, change, 1)
        with self.assertRaisesRegex(ValueError, 'Editable Smooth'):
            normal_policy.check_policy(NormalPolicy.EDITABLE, change, 1)

    def test_editable_reports_visible_changes_without_strict_success(self):
        base = [((0., 0., 1.), True), ((0., 1., 0.), False)]
        edited = [((0., 1., 0.), False), ((0., 1., 0.), False)]
        change = normal_policy.compare(base, edited)
        self.assertEqual((change.corners, change.different, change.newly_unlocked), (2, 1, 1))
        self.assertEqual(change.max_degrees, 90.)
        self.assertAlmostEqual(change.rms_degrees, 90. / (2 ** .5))
        normal_policy.check_policy(NormalPolicy.EDITABLE, change, 0)
        for mode in (NormalPolicy.STRICT, NormalPolicy.LOCK):
            with self.assertRaises(ValueError):
                normal_policy.check_policy(mode, change, 0)

    def test_lock_requires_persistent_lock_readback_and_valid_vectors(self):
        base = [((0., 0., 1.), False)]
        with self.assertRaisesRegex(ValueError, 'Lock & Preserve'):
            normal_policy.check_policy(NormalPolicy.LOCK, normal_policy.compare(base, base), 0)
        for bad in ([], [((0., 0., 0.), False)], [((float('nan'), 1., 0.), False)]):
            with self.assertRaises(ValueError):
                normal_policy.compare(base, bad)


class MatchingTests(unittest.TestCase):
    def test_estimated_v1_pairs_require_a_clear_alternative_margin(self):
        first, second, weak, strong = (0, 1), (1, 2), (2, 3), (3, 4)
        table = {first: Candidate((), (), (0, 1), .41), second: Candidate((), (), (1, 2), .39),
                 weak: Candidate((), (), (3, 4), .17), strong: Candidate((), (), (4, 5), .44)}
        self.assertEqual(clear_choices(table), {strong})

    def test_scope_and_manual_edge_removal(self):
        source = SimpleNamespace(
            points=list(map(Vec, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])),
            faces=[(0, 1, 2), (0, 2, 3)], edges={(0, 2): (True, (0, 1))})
        diagonal = (0, 2)
        eligible, loops = {diagonal: (0, 1)}, {diagonal: (0, 1, 2, 3)}
        self.assertEqual(hybrid_matching(source, eligible, loops).selected, {diagonal})
        kept = hybrid_matching(source, eligible, loops, keep_edges={diagonal})
        self.assertFalse(kept.selected)
        self.assertEqual(kept.rejected['keep_edge'], 1)
        with self.assertRaisesRegex(ValueError, 'Remove Diagonal'):
            hybrid_matching(source, eligible, loops, remove_diagonals={diagonal}, region_faces={1})

    def test_matching_can_leave_faces_unpaired_and_bounds_components(self):
        table = {(0, 1): Candidate((), (), (0, 1), .2), (1, 2): Candidate((), (), (1, 2), .51),
                 (2, 3): Candidate((), (), (2, 3), .2)}
        self.assertEqual(global_matching(table), ({(1, 2)}, []))
        self.assertEqual(global_matching(table, max_faces=3), (set(), [4]))


class PackagingTests(unittest.TestCase):
    def test_baseline_pin_uses_identical_windows_bytes_for_both_checkout_styles(self):
        self.assertEqual(build_lab.windows_baseline(b'first\nsecond\n'), b'first\r\nsecond\r\n')
        self.assertEqual(build_lab.windows_baseline(b'first\r\nsecond\r\n'), b'first\r\nsecond\r\n')

    def test_package_fails_before_writing_when_the_donor_hash_differs(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            wheel, output = folder / 'bad.whl', folder / 'artifact.zip'
            wheel.write_bytes(b'not the matching solver')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                build_lab.build(output, wheel)
            self.assertFalse(output.exists())

import math
import unittest

import numpy as np

from p06.colors import BaseColor
from p06.projection import Camera
from p06_guides.surface import RaySurface, basis_matrix, evaluate_periodic, fit_periodic, verify_periodic


def part(pid, xyz, triangles, *, reflected=False):
    return {"id": pid, "positions": xyz, "triangles": triangles, "material": None, "is_reflected": reflected}


def pixels(cam, world):
    return cam.project(np.asarray([world], np.float64))[0, :2]


def materials(double=True):
    return {None: BaseColor(double_sided=double)}


def annulus():
    n = 32
    xy = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
    points = [(r * x, r * y, 0.0) for r in (1.5, 0.55) for x, y in xy]
    faces = []
    for a in range(n):
        b = (a + 1) % n
        faces.extend([(a, b, b + n), (a, b + n, a + n)])
    return part("ring", points, faces)


class RayTests(unittest.TestCase):
    def test_plus_x_continuous_hit_has_true_depth_world_and_original_barycentric_indices(self):
        cam = Camera("+X", (-1, -1, 3, 3), 403, 211)
        model = part("tilted", [(4, 0, 0), (5, 2, 0), (7, 0, -2)], [(2, 0, 1)])
        ray = RaySurface([model], materials(), cam)
        world = (5.1, 0.4, -0.6)
        hit = ray.hit(pixels(cam, world), {("tilted", 0)})
        self.assertEqual(hit["status"], "HIT")
        self.assertEqual(hit["evidence"][0]["vertex_indices"], [2, 0, 1])
        np.testing.assert_allclose(hit["evidence"][0]["barycentric"], [.3, .5, .2], atol=1e-14)
        np.testing.assert_allclose(hit["world_m"], world, atol=1e-14)
        self.assertAlmostEqual(hit["depth_m"], 5.1)
        self.assertAlmostEqual(hit["ray_distance_m"], 1.9)
        self.assertEqual(ray.hit((404, 50), set())["status"], "OUTSIDE_VIEW")

    def test_exact_subpixel_coverage_and_view_directions(self):
        for name in ("+X", "-X", "+Z", "-Z"):
            cam = Camera(name, (0, 0, 100, 100), 100, 100)

            def world(u, v, depth):
                return {"+X": (depth, 100-v, -u), "-X": (-depth, 100-v, u),
                        "+Z": (u, 100-v, depth), "-Z": (-u, 100-v, -depth)}[name]

            pts = [world(12.01, 13.02, 2), world(12.02, 13.02, 2), world(12.01, 13.03, 2)]
            surface = RaySurface([part("small", pts, [(0, 1, 2)])], materials(), cam)
            allowed = {("small", 0)}
            hit = surface.hit((12.012, 13.022), allowed)
            self.assertEqual(hit["status"], "HIT")
            np.testing.assert_allclose(hit["world_m"], world(12.012, 13.022, 2), atol=1e-12)
            self.assertEqual(surface.hit((12.5, 13.5), allowed)["status"], "NO_HIT")

    def test_culling_obeys_source_order_and_node_transform_parity(self):
        cam = Camera("+Z", (-1, -1, 2, 2), 300, 300)
        pts = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        q = pixels(cam, (0.1, 0.2, 0))
        for tri, parity, double, expected in [
            ((0, 1, 2), False, False, "HIT"), ((0, 2, 1), False, False, "NO_HIT"),
            ((0, 2, 1), True, False, "HIT"), ((0, 1, 2), True, False, "NO_HIT"),
            ((0, 2, 1), False, True, "HIT"),
        ]:
            with self.subTest(tri=tri, parity=parity, double=double):
                s = RaySurface([part("p", pts, [tri], reflected=parity)], materials(double), cam)
                self.assertEqual(s.hit(q, {("p", 0)})["status"], expected)

    def test_shared_edge_needs_both_approved_competitors_and_opposite_interiors(self):
        camera = Camera("+Z", (-1, -1, 1, 1), 200, 200)
        left = part("left", [(-1, -1, 0), (1, -1, 0), (1, 1, 0)], [(0, 1, 2)])
        right = part("seam", [(1, 1, 0), (-1, 1, 0), (-1, -1, 0)], [(0, 1, 2)])
        s = RaySurface([right, left], materials(), camera)
        allowed = {("left", 0), ("seam", 0)}
        seen = s.hit((100, 100), allowed)
        self.assertTrue(seen["shared_edge"])
        self.assertEqual(seen["edge_evidence"]["kind"], "EXACT_COINCIDENT_EDGES")
        self.assertEqual(seen["contender_count"], 2)
        self.assertEqual([r["part"] for r in seen["evidence"]], ["left", "seam"])
        self.assertEqual(s.hit((100, 100), {("left", 0)})["status"], "UNAPPROVED")
        duplicate = part("duplicate", left["positions"], [(0, 1, 2)])
        overlapping = RaySurface([left, duplicate], materials(), camera)
        for uv in ((100, 100), (130, 110)):
            self.assertEqual(overlapping.hit(uv, {("left", 0), ("duplicate", 0)})["status"], "AMBIGUOUS_DEPTH")

    def test_vertex_only_contact_and_three_faces_on_an_edge_are_unresolved(self):
        cam = Camera("+Z", (-2, -2, 2, 2), 400, 400)
        a = part("a", [(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)])
        b = part("b", [(0, 0, 0), (-1, 0, 0), (0, -1, 0)], [(0, 1, 2)])
        refs = {("a", 0), ("b", 0)}
        self.assertEqual(RaySurface([a,b], materials(), cam).hit((200,200), refs)["status"], "AMBIGUOUS_DEPTH")
        near = part("c", [(0, -1, 0), (0, 0, 0), (1, 0, 0)], [(0, 1, 2)])
        more = part("d", [(0, 0, 0), (1, 0, 0), (1, 1, .1)], [(0, 1, 2)])
        s = RaySurface([a, near, more], materials(), cam)
        self.assertEqual(s.hit((250, 200), {("a",0),("c",0),("d",0)})["status"], "AMBIGUOUS_DEPTH")

    def test_unapproved_foreground_and_almost_coincident_layers_never_select_the_background(self):
        cam = Camera("+Z", (0, 0, 1, 1), 100, 100)
        def layer(pid, z):
            return part(pid, [(0, 0, z), (1, 0, z), (0, 1, z)], [(0, 1, 2)])
        back = layer("back", 0.)
        foreground = layer("front", .02)
        s = RaySurface([back, foreground], materials(), cam)
        h = s.hit((10, 80), {("back", 0)})
        self.assertEqual(h["status"], "UNAPPROVED")
        self.assertEqual(h["evidence"][0]["part"], "front")
        near = [back, layer("near", 9e-11), layer("middle", 7e-11)]
        refs = {(p["id"], 0) for p in near}
        for models in (near, near[::-1]):
            h = RaySurface(models, materials(), cam).hit((10, 80), refs)
            self.assertEqual(h["status"], "AMBIGUOUS_DEPTH")
            self.assertEqual(h["contender_count"], 3)

    def test_ambiguous_large_tie_retains_count_without_unbounded_evidence(self):
        cam = Camera("+Z", (0,0,1,1),100,100)
        points = [(0,0,0),(1,0,0),(0,1,0)]
        models = [part(str(i), points, [(0,1,2)]) for i in range(100)]
        s = RaySurface(models, materials(), cam)
        result = s.hit((10.3,82.7), {(str(i),0) for i in range(100)})
        self.assertEqual(result["status"], "AMBIGUOUS_DEPTH")
        self.assertEqual(result["contender_count"], 100)
        self.assertFalse(result["evidence_complete"])
        self.assertEqual(len(result["evidence"]), 16)


class CubicTests(unittest.TestCase):
    def test_maya_basis_integer_fraction_derivatives_and_periodicity(self):
        p = np.asarray([(0,0,1),(2,1,0),(1,4,0),(-2,2,.3),(-1,-1,.4)], dtype=float)
        np.testing.assert_allclose(evaluate_periodic(p, 0), (p[0]+4*p[1]+p[2])/6)
        np.testing.assert_allclose(evaluate_periodic(p, .5), (p[0]+23*p[1]+23*p[2]+p[3])/48)
        np.testing.assert_allclose(evaluate_periodic(p, 0, derivative=1), (p[2]-p[0])/2)
        np.testing.assert_allclose(evaluate_periodic(p, 0, derivative=2), p[0]-2*p[1]+p[2])
        params = np.arange(-.25, 8.5, .25)
        for derivative in (0, 1, 2):
            computed = evaluate_periodic(p, params, derivative=derivative)
            np.testing.assert_allclose(computed, basis_matrix(params, len(p), derivative=derivative) @ p, atol=2e-15)
            np.testing.assert_allclose(computed, evaluate_periodic(p, params + len(p), derivative=derivative), atol=2e-15)
        h = 1e-5
        d = (evaluate_periodic(p, 1.32+h)-evaluate_periodic(p, 1.32-h))/(2*h)
        np.testing.assert_allclose(d, evaluate_periodic(p, 1.32, derivative=1), atol=2e-10)

    def test_unregularized_fit_recovers_known_cvs_and_regularizer_reduces_bending(self):
        rng = np.random.default_rng(5)
        original = rng.uniform(-2, 2, size=(9, 3))
        params = np.arange(72) * (len(original)/72)
        target = evaluate_periodic(original, params)
        fitted = fit_periodic(target, len(original), regularization=0)
        np.testing.assert_allclose(fitted, original, atol=2e-14)
        smooth = fit_periodic(target, len(original), parameters=params, regularization=2)
        def bending(p):
            return np.linalg.norm(np.roll(p,1,axis=0)-2*p+np.roll(p,-1,axis=0))
        self.assertLess(bending(smooth), bending(fitted))
        translated = fit_periodic(target + 1000, len(original), regularization=0)
        np.testing.assert_allclose(translated - 1000, fitted, atol=5e-13)

    def test_evaluated_annulus_samples_and_positive_signed_lift(self):
        cam = Camera("+Z", (-2, -2, 2, 2), 400, 400)
        ring = annulus()
        s = RaySurface([ring], materials(), cam)
        refs = {("ring", f) for f in range(len(ring["triangles"]))}
        angles = np.arange(8) * (2*np.pi/8) + .03
        cv = np.column_stack((np.cos(angles), np.sin(angles), angles*0))
        self.assertEqual(s.hit((200, 200), refs)["status"], "NO_HIT")
        verified = verify_periodic(s, cv, refs, samples_per_span=12, max_distance_m=1e-7)
        self.assertEqual(verified["status"], "PASS")
        self.assertEqual(verified["sample_count"], 96)
        self.assertEqual(verified["max_observed_distance_m"], 0)
        self.assertEqual(verified["seam_second_derivative_gap_m_per_span2"], 0)
        self.assertTrue(all(r["hit"]["evidence"] for r in verified["samples"]))
        raised = verify_periodic(s, cv + [0., 0., .003], refs, samples_per_span=12, max_distance_m=.001)
        self.assertEqual(raised["status"], "HOLD")
        self.assertEqual(raised["failures"], {"DISTANCE_EXCEEDED": 96})
        self.assertAlmostEqual(raised["samples"][0]["signed_depth_error_m"], .003)

    def test_collapsed_curve_and_missing_support_cannot_pass(self):
        cam = Camera("+Z", (-2,-2,2,2), 400,400)
        ring = annulus()
        s = RaySurface([ring], materials(), cam)
        refs = {("ring", f) for f in range(len(ring["triangles"]))}
        p = np.repeat([[1.051, .03, 0]], 5, axis=0)
        got = verify_periodic(s, p, refs, samples_per_span=3, max_distance_m=0)
        self.assertEqual(got["status"], "HOLD")
        self.assertIn("DEGENERATE_SAMPLED_LOOP", got["failures"])
        hidden = verify_periodic(s, p, set(), samples_per_span=3, max_distance_m=0)
        self.assertEqual(hidden["failures"]["UNAPPROVED"], 15)

    def test_verification_rejects_unknown_or_boolean_source_face_refs_and_honors_cancellation(self):
        s = RaySurface([annulus()], materials(), Camera("+Z", (-2,-2,2,2), 400, 400))
        cv = np.array([(1,0,0),(0,1,0),(-1,0,0),(0,-1,0)])
        for bad in ({("ring", True)}, {("other", 0)}, {("ring", 2000)}):
            with self.assertRaisesRegex(ValueError, "HOLD_RAY_APPROVAL"):
                verify_periodic(s, cv, bad, max_distance_m=0)
        count = 0
        def cancel():
            nonlocal count
            count += 1
            if count >= 5:
                raise TimeoutError("fixture cancellation")
        with self.assertRaisesRegex(TimeoutError, "fixture cancellation"):
            verify_periodic(s, cv, {("ring", 0)}, max_distance_m=.1, check=cancel)


if __name__ == "__main__":
    unittest.main()

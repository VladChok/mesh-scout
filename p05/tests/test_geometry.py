import copy
import json
import math
import unittest

from p05.geometry import AMBIGUOUS_POSITION, MAX_PARTS, MAX_VERTICES, MISSING_POSITION, PositionLookup, analyze_geometry


def part(pid, positions, triangles, **attributes):
    return {"id": pid, "positions": positions, "triangles": triangles, **attributes}


def axis_row(summary, axis):
    return next(row for row in summary["symmetry"] if row["axis"] == axis)


def regions(summary):
    return {row["id"]: row for row in summary["regions"]}


def bilateral_triangles(jitter=0):
    left = [(-2, 0, 0), (-1, 0.7, 0), (-1, 0, 0.5)]
    right = [(-x, y, z) for x, y, z in left]
    right[1] = (1, 0.7 + jitter, 0)
    return [
        part("left", left, [(0, 1, 2)], material=2),
        part("right", right, [(2, 1, 0)], material=4),
    ]


def cube():
    # Face-center fans preserve all three reflection planes in the indexed tessellation.
    corners = [
        (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
    ]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (3, 7, 6, 2),
             (0, 4, 7, 3), (1, 2, 6, 5)]
    faces = []
    for quad in quads:
        center = tuple(sum(corners[i][axis] for i in quad) / 4 for axis in range(3))
        center_index = len(corners)
        corners.append(center)
        faces.extend((quad[i], quad[(i + 1) % 4], center_index) for i in range(4))
    return part("cube", corners, faces)


class GeometryTests(unittest.TestCase):
    def test_symmetric_cube_and_an_independently_reviewable_single_sided_detail(self):
        detail = part("pin", [(0.2, 0.1, 0.1), (0.3, 0.1, 0.1), (0.3, 0.2, 0.12)], [(0, 1, 2)])
        summary, maps = analyze_geometry([detail, cube()])
        self.assertEqual(set(regions(summary)), {"cube:c0", "pin:c0"})
        self.assertEqual(maps["regions"]["cube:c0"]["boundary_edges"], [])
        self.assertEqual(maps["regions"]["cube:c0"]["nonmanifold_vertices"], [])
        self.assertEqual(regions(summary)["pin:c0"]["semantic_label"], "UNKNOWN")
        for axis in "XYZ":
            with self.subTest(axis=axis):
                candidate = axis_row(summary, axis)
                self.assertEqual(candidate["region_pairs"], [["cube:c0", "cube:c0"]])
                self.assertEqual(candidate["classification"], "PARTIAL")
                self.assertEqual(candidate["plane_offset_m"], 0)
                observations = maps["symmetry"][axis]["regions"]
                self.assertEqual(len(observations["cube:c0"]["face_pairs"]), 24)
                self.assertEqual(len(observations["cube:c0"]["center_self_vertices"]), 4)
                self.assertEqual(observations["cube:c0"]["winding_disagreement_faces"], [])
                self.assertEqual(observations["pin:c0"]["unmatched_vertices"], [0, 1, 2])
                self.assertEqual(regions(summary)["pin:c0"]["symmetry"][axis]["classification"], "UNMATCHED")

    def test_asymmetric_residual_material_provenance_and_reciprocal_exact_faces(self):
        source = bilateral_triangles(jitter=1e-5)
        source[0].update(node_index=3, mesh_index=5, primitive_index=1)
        saved = copy.deepcopy(source)
        summary, maps = analyze_geometry(source)
        self.assertEqual(source, saved)
        self.assertEqual((summary, maps), analyze_geometry(source[::-1]))
        json.dumps([summary, maps], allow_nan=False)
        candidate = axis_row(summary, "X")
        self.assertEqual(candidate["region_pairs"], [["left:c0", "right:c0"]])
        self.assertEqual(candidate["residuals_m"]["count"], 6)
        self.assertAlmostEqual(candidate["residuals_m"]["max"], 1e-5, places=12)
        self.assertAlmostEqual(candidate["residuals_m"]["rms"], 1e-5 / math.sqrt(3), places=12)
        self.assertEqual((summary["parts"][0]["node_index"], summary["parts"][0]["mesh_index"],
                          summary["parts"][0]["primitive_index"]), (3, 5, 1))
        self.assertEqual(regions(summary)["left:c0"]["material"], 2)
        self.assertEqual(regions(summary)["right:c0"]["material"], 4)
        for which, opposite in (("left:c0", "right:c0"), ("right:c0", "left:c0")):
            view = maps["symmetry"]["X"]["regions"][which]
            self.assertEqual(view["face_pairs"], [[0, opposite, 0]])
            self.assertEqual(view["vertex_pairs"], [[i, opposite, i] for i in range(3)])
            self.assertEqual(view["material_difference_faces"], [0])
            self.assertEqual(view["winding_disagreement_faces"], [])

    def test_transform_parity_is_explicit_in_winding_diagnostics(self):
        left, right = bilateral_triangles()
        right["triangles"] = [(0, 1, 2)]
        _, raw_maps = analyze_geometry([left, right])
        self.assertEqual(raw_maps["symmetry"]["X"]["regions"]["left:c0"]["winding_disagreement_faces"], [0])
        right["is_reflected"] = True
        _, reflected_maps = analyze_geometry([left, right])
        self.assertEqual(reflected_maps["symmetry"]["X"]["regions"]["left:c0"]["winding_disagreement_faces"], [])

    def test_vertices_alone_do_not_certify_different_face_diagonals(self):
        left = [(-1, 0, 0), (-1, 1, 0), (-1, 1, 1), (-1, 0, 1)]
        right = [(1, y, z) for _, y, z in left]
        summary, maps = analyze_geometry([
            part("a", left, [(0, 1, 2), (0, 2, 3)]),
            part("b", right, [(0, 1, 3), (1, 2, 3)]),
        ])
        self.assertEqual(axis_row(summary, "X")["region_pairs"], [])
        for rid, row in regions(summary).items():
            self.assertEqual(row["symmetry"]["X"]["classification"], "TRIANGLE_MISMATCH")
            evidence = maps["symmetry"]["X"]["regions"][rid]
            self.assertEqual(len(evidence["vertex_pairs"]), 4)
            self.assertEqual(evidence["unverified_faces"], [0, 1])
            self.assertEqual(evidence["face_pairs"], [])

    def test_nonreciprocal_near_neighbors_remain_ambiguous(self):
        left, right = bilateral_triangles()
        nearby = part("third", [(1, 0.700005, 0), (0.4, 0.3, 0.13), (0.6, 0.2, 0.14)], [(0, 1, 2)])
        summary, maps = analyze_geometry([left, right, nearby])
        axis = maps["symmetry"]["X"]["regions"]
        self.assertEqual(axis["left:c0"]["ambiguous_vertices"], [1])
        self.assertEqual(axis["right:c0"]["ambiguous_vertices"], [1])
        self.assertEqual(axis["third:c0"]["ambiguous_vertices"], [0])
        self.assertEqual(axis_row(summary, "X")["region_pairs"], [])

    def test_single_region_cannot_confirm_a_strict_subset_of_its_partner(self):
        left, right = bilateral_triangles()
        right["positions"].append((1.4, 0.3, 0.3))
        right["triangles"].append((0, 1, 3))
        summary, maps = analyze_geometry([left, right])
        self.assertEqual(maps["symmetry"]["X"]["regions"]["left:c0"]["face_pairs"], [[0, "right:c0", 0]])
        self.assertEqual(regions(summary)["left:c0"]["symmetry"]["X"]["classification"], "PARTIAL")
        self.assertEqual(axis_row(summary, "X")["region_pairs"], [])

    def test_lookup_matches_a_brute_force_spherical_radius_at_cell_boundaries(self):
        points = [(-1.01, 0, 0), (-0.99, 0, 0), (0.08, 0.08, 0), (0.199, 0.02, 0), (1, 1, 1)]
        lookup = PositionLookup(points, 0.1)
        queries = [(-1, 0, 0), (-0.9, 0, 0), (0, 0, 0), (0.1, 0.02, 0), (1, 1, 1)] + points
        for query in queries:
            within = [(i, math.dist(query, point)) for i, point in enumerate(points)
                      if math.dist(query, point) <= lookup.tolerance_m]
            if len(within) == 1:
                expected = within[0]
            else:
                expected = (AMBIGUOUS_POSITION if within else MISSING_POSITION, None)
            self.assertEqual(lookup.probe(query), expected)

    def test_touching_coordinates_and_seam_candidates_do_not_weld_indices_or_parts(self):
        positions = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 0), (1, 0, 0), (0, -1, 0)]
        sheet = part("sheet", positions, [(0, 1, 2), (3, 5, 4)],
                     uvs=[(0, 0), (1, 0), (0, 1), (0.5, 0), (1, 0), (0, 1)],
                     normals=[(0, 0, 1)] * 3 + [(0, 0, -1)] * 3, material=3)
        touching = part("touching", positions[:3], [(0, 1, 2)], material=4)
        summary, maps = analyze_geometry([sheet, touching])
        self.assertEqual(list(regions(summary)), ["sheet:c0", "sheet:c1", "touching:c0"])
        self.assertEqual(maps["regions"]["sheet:c1"]["face_indices"], [1])
        self.assertEqual(maps["regions"]["sheet:c1"]["vertex_indices"], [3, 4, 5])
        self.assertEqual(maps["regions"]["sheet:c1"]["boundary_edges"], [[3, 4], [3, 5], [4, 5]])
        self.assertEqual(maps["parts"]["sheet"]["duplicate_position_groups"], [
            {"vertex_indices": [0, 3], "uv_split": True, "normal_split": True},
            {"vertex_indices": [1, 4], "uv_split": False, "normal_split": True},
        ])
        self.assertEqual(maps["parts"]["touching"]["duplicate_position_groups"], [])
        center = maps["symmetry"]["Z"]["regions"]["sheet:c0"]
        self.assertEqual(center["center_plane_vertices"], [0, 1, 2])
        self.assertEqual(center["ambiguous_vertices"], [0, 1, 2])
        self.assertEqual(center["center_self_vertices"], [])

    def test_center_plane_only_and_no_surface_have_no_bilateral_claim(self):
        sheet = part("flat", [(0, 0, 0), (0, 1, 0), (0, 0, 1)], [(0, 1, 2)])
        summary, maps = analyze_geometry([sheet])
        self.assertEqual(axis_row(summary, "X")["classification"], "CENTER_PLANE_ONLY")
        self.assertEqual(axis_row(summary, "X")["region_pairs"], [])
        self.assertEqual(axis_row(summary, "X")["residuals_m"], {"count": 0, "max": None, "rms": None})
        self.assertEqual(maps["symmetry"]["X"]["regions"]["flat:c0"]["center_self_vertices"], [0, 1, 2])
        summary, maps = analyze_geometry([part("line", [(0, 0, 0), (1, 0, 0), (2, 0, 0)], [(0, 1, 2)])])
        self.assertIsNone(summary["bounds_m"])
        self.assertEqual(summary["regions"], [])
        self.assertEqual(axis_row(summary, "X")["classification"], "NO_SURFACE")
        self.assertEqual(maps["parts"]["line"]["degenerate_face_indices"], [0])

    def test_cross_primitive_edge_records_aligned_endpoint_assignments_without_welding(self):
        a = part("a", [(0, 0, 0), (2, 0, 0), (0, 1, 0)], [(0, 1, 2)],
                 material=3, uvs=[(0, 0), (1, 0), (0, 1)], normals=[(0, 0, 1)] * 3)
        b = part("b", [(2, 0, 0), (0, 0, 0), (0, -1, 0)], [(0, 1, 2)],
                 material=4, uvs=[(1, 0), (0, 0.2), (0, 1)], normals=[(0, 0, 1)] * 3)
        near = part("near", [(0, 0, 0), (2, 0, 1e-10), (0, 0, 1)], [(0, 1, 2)])
        summary, maps = analyze_geometry([a, b, near])
        self.assertEqual(len(regions(summary)), 3)
        self.assertEqual(set(maps["cross_primitive_boundary_candidates"]), {"b0"})
        candidate = maps["cross_primitive_boundary_candidates"]["b0"]
        self.assertEqual(candidate["classification"], "CANDIDATE")
        self.assertEqual(candidate["members"], [
            {"part": "a", "region": "a:c0", "vertex_indices": [0, 1], "material": 3},
            {"part": "b", "region": "b:c0", "vertex_indices": [1, 0], "material": 4},
        ])
        self.assertTrue(candidate["material_difference"])
        self.assertTrue(candidate["uv_disagreement"])
        self.assertFalse(candidate["normal_disagreement"])
        self.assertEqual(maps["parts"]["near"]["cross_primitive_boundary_group_ids"], [])
        for key in ("a", "b"):
            self.assertEqual(maps["parts"][key]["cross_primitive_boundary_group_ids"], ["b0"])
            self.assertEqual(maps["regions"][key + ":c0"]["cross_primitive_boundary_group_ids"], ["b0"])
            self.assertEqual(len(maps["regions"][key + ":c0"]["boundary_edges"]), 3)
        b["uvs"][1] = (0, 0)
        b["normals"][1] = (0, 0, -1)
        _, changed = analyze_geometry([a, b])
        row = changed["cross_primitive_boundary_candidates"]["b0"]
        self.assertFalse(row["uv_disagreement"])
        self.assertTrue(row["normal_disagreement"])

    def test_coincident_instances_keep_one_ambiguous_linear_group_for_each_open_edge(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        models = [part(str(i), points, [(0, 1, 2)]) for i in range(80)]
        models[0]["uvs"] = [(0, 0), (0, 1), (1, 1)]
        summary, maps = analyze_geometry(models)
        self.assertEqual(summary["cross_primitive_boundary_candidates"]["ambiguous_groups"], 3)
        self.assertEqual(summary["position_counts"]["repeated_world_positions"], 3)
        self.assertEqual(len(maps["cross_primitive_boundary_candidates"]), 3)
        for group in maps["cross_primitive_boundary_candidates"].values():
            self.assertEqual(group["classification"], "AMBIGUOUS")
            self.assertEqual(len(group["members"]), 80)
            self.assertIsNone(group["uv_disagreement"])
            self.assertIsNone(group["normal_disagreement"])
        self.assertEqual(len(maps["regions"]), 80)

    def test_quarantines_degenerate_bridges_and_spare_shared_accessor_vertices(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (2, 0, 0), (3, 0, 0),
                  (2, 1, 0), (1e9, 1, 1), (99, 0, 0)]
        mesh = part("shape", points, [(0, 1, 2), (3, 4, 5), (0, 3, 3), (0, 1, 7)])
        summary, maps = analyze_geometry([mesh])
        self.assertEqual(list(regions(summary)), ["shape:c0", "shape:c1"])
        self.assertEqual(summary["bounds_m"]["max"], [3, 1, 0])
        self.assertEqual(maps["parts"]["shape"]["unreferenced_vertex_indices"], [6])
        self.assertEqual(maps["parts"]["shape"]["degenerate_only_vertex_indices"], [7])
        self.assertEqual(maps["parts"]["shape"]["degenerate_face_indices"], [2, 3])
        self.assertEqual(maps["regions"]["shape:c0"]["excluded_degenerate_face_indices"], [2, 3])
        self.assertEqual(maps["regions"]["shape:c1"]["excluded_degenerate_face_indices"], [2])

    def test_nonmanifold_edge_bowtie_link_and_duplicate_faces_are_visible(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (0, -1, 0)]
        inputs = [
            part("edge", points, [(0, 1, 2), (1, 0, 3), (0, 1, 4)]),
            part("bow", points, [(0, 1, 2), (0, 3, 4)]),
            part("dupe", points[:3], [(0, 1, 2), (2, 1, 0)]),
        ]
        summary, maps = analyze_geometry(inputs)
        edge = maps["regions"]["edge:c0"]
        self.assertEqual(edge["nonmanifold_edges"], [[0, 1]])
        self.assertEqual(edge["nonmanifold_vertices"], [0, 1])
        self.assertEqual(maps["regions"]["bow:c0"]["nonmanifold_edges"], [])
        self.assertEqual(maps["regions"]["bow:c0"]["nonmanifold_vertices"], [0])
        self.assertEqual(maps["regions"]["dupe:c0"]["duplicate_face_indices"], [0, 1])
        for axis in "XYZ":
            self.assertEqual(regions(summary)["dupe:c0"]["symmetry"][axis]["classification"], "AMBIGUOUS")
            self.assertEqual(maps["symmetry"][axis]["regions"]["dupe:c0"]["face_pairs"], [])

    def test_closed_disconnected_fans_are_nonmanifold_without_bad_edge_degrees(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1),
                  (-1, 0, 0), (0, -1, 0), (0, 0, -1)]
        faces = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3),
                 (0, 5, 4), (0, 4, 6), (0, 6, 5), (4, 5, 6)]
        _, maps = analyze_geometry([part("pinch", points, faces)])
        record = maps["regions"]["pinch:c0"]
        self.assertEqual(record["boundary_edges"], [])
        self.assertEqual(record["nonmanifold_edges"], [])
        self.assertEqual(record["nonmanifold_vertices"], [0])

    def test_dense_spatial_windows_are_bounded_and_coincident_positions_are_grouped(self):
        count = 1000
        models = []
        for pid, sign in (("l", -1), ("r", 1)):
            cloud = [(sign, i * 1e-10, 0) for i in range(count)]
            cloud.extend([(sign, 0, 0)] * count)
            cloud.extend([(0.5 * sign, 1, 0), (0.5 * sign, 0, 1)])
            faces = [(i, 2 * count, 2 * count + 1) for i in range(2 * count)]
            models.append(part(pid, cloud, faces))
        summary, maps = analyze_geometry(models)
        self.assertEqual(axis_row(summary, "X")["region_pairs"], [])
        for pid in ("l", "r"):
            groups = maps["parts"][pid]["duplicate_position_groups"]
            self.assertEqual(len(groups), 1)
            self.assertEqual(len(groups[0]["vertex_indices"]), count + 1)
            self.assertIsNone(groups[0]["normal_split"])
            self.assertIsNone(groups[0]["uv_split"])
            dense = maps["symmetry"]["X"]["regions"][pid + ":c0"]["dense_vertices"]
            self.assertEqual(dense, list(range(2 * count)))

    def test_small_scale_metrics_and_bad_input(self):
        source = bilateral_triangles(1e-5)
        full = axis_row(analyze_geometry(source)[0], "X")
        for mesh in source:
            mesh["positions"] = [tuple(v * 1e-12 for v in point) for point in mesh["positions"]]
        tiny = axis_row(analyze_geometry(source)[0], "X")
        self.assertEqual(tiny["region_pairs"], full["region_pairs"])
        self.assertAlmostEqual(tiny["tolerance_m"] / full["tolerance_m"], 1e-12, places=25)
        self.assertAlmostEqual(tiny["residuals_m"]["max"] / full["residuals_m"]["max"], 1e-12, places=22)
        for bad in (
            [part("x", [(0, 0, 0)], [(0, 0, -1)])],
            [part("x", [(math.nan, 0, 0)], [])],
            [part("x", [(10 ** 700, 0, 0)], [])],
            [part("x", [(0, 0, 0)], [], uvs=[])],
            [part("x", [], [])] * 2,
            [part("large", [(0, 0, 0)] * (MAX_VERTICES + 1), [])],
            [part(str(i), [], []) for i in range(MAX_PARTS + 1)],
        ):
            with self.assertRaises(ValueError):
                analyze_geometry(bad)

    def test_checks_can_interrupt_an_active_operation(self):
        calls = 0

        def check():
            nonlocal calls
            calls += 1
            if calls >= 6:
                raise TimeoutError("interrupted")

        mesh = part("interrupt", [(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)] * 8192)
        with self.assertRaisesRegex(TimeoutError, "interrupted"):
            analyze_geometry([mesh], check=check)
        self.assertEqual(calls, 6)


if __name__ == "__main__":
    unittest.main()

"""Independent P05 controls on owned inputs. No Maya, installed profile or network."""

import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from p05.geometry_input import read_parts
from p05.geometry import analyze_geometry
from p05.seal import sealed
from p05.semantics import annotate, artist_plan
from p05.surface_symmetry import surface_candidates


def digest(content):
    return hashlib.sha256(content).hexdigest()


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode("utf8")


def pack_glb(doc, binary, *, json_bytes=None):
    content = json.dumps(doc, separators=(",", ":")).encode() if json_bytes is None else json_bytes
    content += b" " * (-len(content) % 4)
    binary += b"\0" * (-len(binary) % 4)
    body = struct.pack("<I4s", len(content), b"JSON") + content
    body += struct.pack("<I4s", len(binary), b"BIN\0") + binary
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


def sample_document(positions=None, faces=None):
    """A tiny independently encoded GLB source with explicit accessors."""
    positions = positions or [(0, 0, 0), (0, 0, 1), (1, -1, 0)]
    faces = faces or [(0, 1, 2)]
    binary = bytearray()
    doc = {
        "asset": {"version": "2.0"},
        "scenes": [{"nodes": [0]}],
        "scene": 0,
        "nodes": [{"mesh": 0}],
        "meshes": [],
        "accessors": [],
        "bufferViews": [],
    }

    def accessor(rows, dim, dtype, fmt, extrema=False):
        binary.extend(b"\0" * (-len(binary) % 4))
        offset = len(binary)
        for row in rows:
            binary.extend(struct.pack("<" + fmt * dim, *row))
        n = len(doc["accessors"])
        doc["bufferViews"].append({"buffer": 0, "byteOffset": offset, "byteLength": len(binary) - offset})
        spec = {"bufferView": n, "componentType": dtype, "count": len(rows),
                "type": {1: "SCALAR", 2: "VEC2", 3: "VEC3"}[dim]}
        if extrema:
            spec.update(min=list(map(min, zip(*rows))), max=list(map(max, zip(*rows))))
        doc["accessors"].append(spec)
        return n

    args = {"POSITION": accessor(positions, 3, 5126, "f", True),
            "NORMAL": accessor([(math.sqrt(0.5), math.sqrt(0.5), 0)] * len(positions), 3, 5126, "f"),
            "TEXCOORD_0": accessor([(i % 2, (i // 2) % 2) for i in range(len(positions))], 2, 5126, "f")}
    primitive = {"attributes": args, "indices": accessor([(n,) for tri in faces for n in tri], 1, 5123, "H"),
                 "mode": 4}
    doc["meshes"].append({"primitives": [primitive]})
    doc["buffers"] = [{"byteLength": len(binary)}]
    return doc, bytes(binary)


class IndependentIntake(unittest.TestCase):
    def setUp(self):
        self.doc, self.bin = sample_document()

    def assert_hold(self, raw):
        with self.assertRaisesRegex(ValueError, r"^HOLD_[A-Z0-9_]+$"):
            read_parts(raw)

    def test_world_transform_and_normals(self):
        self.doc["nodes"] = [{"translation": [3, 4, 5], "children": [1]},
                             {"scale": [2, 3, 4], "mesh": 0}]
        part, = read_parts(pack_glb(self.doc, self.bin))
        self.assertEqual(part["id"], "n1:m0:p0")
        self.assertEqual([list(p) for p in part["positions"]], [[3, 4, 5], [3, 4, 9], [5, 1, 5]])
        self.assertEqual([list(f) for f in part["triangles"]], [[0, 1, 2]])
        for vec in part["normals"]:
            for actual, expected in zip(vec, (3/math.sqrt(13), 2/math.sqrt(13), 0)):
                self.assertAlmostEqual(actual, expected, places=6)

    def test_active_scene_and_distinct_instances(self):
        self.doc.update(scenes=[{"nodes": [0, 2]}, {"nodes": [1]}],
                        nodes=[{"mesh": 0}, {"mesh": 0, "translation": [500, 0, 0]},
                               {"mesh": 0, "translation": [9, 0, 0]}])
        parts = {part["id"]: part for part in read_parts(pack_glb(self.doc, self.bin))}
        self.assertEqual(set(parts), {"n0:m0:p0", "n2:m0:p0"})
        self.assertEqual(list(parts["n0:m0:p0"]["positions"][0]), [0, 0, 0])
        self.assertEqual(list(parts["n2:m0:p0"]["positions"][0]), [9, 0, 0])

    def test_buffer_escape_required_extension_and_sparse_hold(self):
        alterations = [
            lambda d: d["buffers"][0].update(uri="https://asset.invalid/private.bin"),
            lambda d: d.update(extensionsRequired=["VENDOR_unknown"]),
            lambda d: d["accessors"][0].update(sparse={"count": 1}),
        ]
        for alteration in alterations:
            with self.subTest(alteration=alteration):
                doc = copy.deepcopy(self.doc)
                alteration(doc)
                self.assert_hold(pack_glb(doc, self.bin))

    def test_index_range_bad_view_giant_count_and_scene_cycle(self):
        doc, binary = sample_document(faces=[(0, 1, 65535)])
        self.assert_hold(pack_glb(doc, binary))
        for changes in (
            lambda d: d["bufferViews"][0].update(byteLength=4),
            lambda d: d["accessors"][0].update(count=2**40),
            lambda d: d["nodes"][0].update(children=[0]),
        ):
            with self.subTest(changes=changes):
                doc = copy.deepcopy(self.doc)
                changes(doc)
                self.assert_hold(pack_glb(doc, self.bin))

    def test_nonfinite_binary_and_duplicate_json_key_hold(self):
        data = bytearray(self.bin)
        data[:4] = struct.pack("<f", float("nan"))
        self.assert_hold(pack_glb(self.doc, bytes(data)))
        raw = json.dumps(self.doc).encode().replace(b'"scene":', b'"scene": 0, "scene":', 1)
        self.assert_hold(pack_glb(self.doc, self.bin, json_bytes=raw))

    def test_truncated_or_overlong_container_hold(self):
        valid = pack_glb(self.doc, self.bin)
        self.assert_hold(valid[:-1])
        self.assert_hold(valid + b"\0\0\0\0")

    def test_intake_checks_cancellation(self):
        class Cancelled(RuntimeError):
            pass

        def stop():
            raise Cancelled()

        with self.assertRaises(Cancelled):
            read_parts(pack_glb(self.doc, self.bin), check=stop)


def part(pid, positions, faces, uvs=None, material=None):
    return {"id": pid, "positions": [list(p) for p in positions], "triangles": [list(f) for f in faces],
            "uvs": uvs, "normals": None, "material": material}


class IndependentGeometry(unittest.TestCase):
    def setUp(self):
        left = [(-2, 0, 0), (-2, 2, 0), (-2, 0, 1)]
        right = [(2, 2, 0), (2, 0, 1), (2, 0, 0)]
        accessory = [(0.25, 0.4, 0.1), (0.5, 0.4, 0.1), (0.25, 0.7, 0.1)]
        self.parts = [part("n0:m0:p0", left + right, [(0, 1, 2), (5, 4, 3)], material=0),
                      part("n0:m0:p1", accessory, [(0, 1, 2)], material=1)]

    def test_pair_map_matches_reflection_and_original_triangle_indices(self):
        summary, maps = analyze_geometry(self.parts)
        plane = next(row for row in summary["symmetry"] if row["axis"] == "X")
        self.assertAlmostEqual(plane["plane_offset_m"], 0)
        detail = maps["symmetry"]["X"]["regions"]
        positions = {p["id"]: p["positions"] for p in self.parts}
        part_of = {rid: row["part"] for rid, row in maps["regions"].items()}
        used = set()
        number = 0
        for src, row in detail.items():
            for i, dst, j in row["vertex_pairs"]:
                a = positions[part_of[src]][i]
                b = positions[part_of[dst]][j]
                reflected = [2 * plane["plane_offset_m"] - a[0], a[1], a[2]]
                self.assertLessEqual(math.dist(reflected, b), plane["tolerance_m"])
                self.assertNotIn((dst, j), used)
                used.add((dst, j))
                number += 1
            if part_of[src] == "n0:m0:p1":
                self.assertEqual(row["face_pairs"], [])
                self.assertEqual(sorted(row["unmatched_vertices"]), [0, 1, 2])
            else:
                self.assertEqual(len(row["face_pairs"]), 1)
                source_face, opposite, opposite_face = row["face_pairs"][0]
                self.assertEqual(source_face + opposite_face, 1)
                self.assertNotEqual(src, opposite)
        self.assertEqual(number, 6)
        self.assertEqual(len(summary["regions"]), 3)
        self.assertTrue(plane["region_pairs"])
        self.assertTrue(all(row["semantic_label"] == "UNKNOWN" for row in summary["regions"]))

    def test_vertex_symmetry_does_not_promote_different_diagonal(self):
        square = [(-2, 0, 0), (-2, 2, 0), (-2, 2, 1), (-2, 0, 1)]
        points = square + [(-x, y, z) for x, y, z in square]
        item = part("n0:m0:p0", points, [(0, 1, 2), (0, 2, 3), (5, 4, 7), (5, 7, 6)])
        summary, maps = analyze_geometry([item])
        plane = next(row for row in summary["symmetry"] if row["axis"] == "X")
        self.assertFalse(plane["region_pairs"])
        rows = maps["symmetry"]["X"]["regions"].values()
        self.assertEqual(sum(len(row["vertex_pairs"]) for row in rows), 8)
        self.assertFalse(any(row["face_pairs"] for row in rows))

    def test_uv_split_stays_separate_from_authored_topology(self):
        positions = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 0, 0), (1, 1, 0), (0, 1, 0)]
        uvs = [[0, 0], [1, 0], [1, 1], [0.25, 0.5], [1, 1], [0, 1]]
        item = part("n0:m0:p0", positions, [(0, 1, 2), (3, 4, 5)], uvs=uvs)
        summary, maps = analyze_geometry([item])
        self.assertEqual(len(summary["regions"]), 2)
        duplicates = {tuple(row["vertex_indices"]): row for row in
                      maps["parts"][item["id"]]["duplicate_position_groups"]}
        self.assertIs(duplicates[(0, 3)]["uv_split"], True)
        self.assertIs(duplicates[(2, 4)]["uv_split"], False)
        for region in maps["regions"].values():
            self.assertEqual(len(region["boundary_edges"]), 3)

    def test_nonmanifold_edge_source_indices(self):
        item = part("n0:m0:p0", [(0, 0, 0), (2, 0, 0), (0, 1, 0), (0, -1, 0), (1, 0, 1)],
                    [(0, 1, 2), (1, 0, 3), (0, 1, 4)])
        _, maps = analyze_geometry([item])
        findings = {tuple(sorted(e)) for r in maps["regions"].values() for e in r["nonmanifold_edges"]}
        self.assertEqual(findings, {(0, 1)})

    def test_repeated_geometry_call_is_deterministic_and_pure(self):
        frozen = copy.deepcopy(self.parts)
        first = analyze_geometry(self.parts)
        second = analyze_geometry(self.parts)
        self.assertEqual(first, second)
        self.assertEqual(self.parts, frozen)

    def test_nonzero_reflection_residuals_agree_with_euclidean_oracle(self):
        self.parts[0]["positions"][4][1] = 0.00001
        summary, _ = analyze_geometry(self.parts)
        plane = next(x for x in summary["symmetry"] if x["axis"] == "X")
        stats = plane["residuals_m"]
        self.assertEqual(stats["count"], 6)
        self.assertAlmostEqual(stats["max"], 0.00001, places=12)
        self.assertAlmostEqual(stats["rms"], math.sqrt(2/6) * 0.00001, places=12)

    def test_center_plane_without_off_plane_members_cannot_confirm_bilateral(self):
        flat = part("n0:m0:p0", [(0, 0, 0), (0, 1, 0), (0, 0, 2)], [(0, 1, 2)])
        summary, maps = analyze_geometry([flat])
        plane = next(x for x in summary["symmetry"] if x["axis"] == "X")
        self.assertFalse(plane["region_pairs"])
        self.assertEqual(plane["residuals_m"], {"count": 0, "max": None, "rms": None})
        self.assertEqual(plane["classification"], "CENTER_PLANE_ONLY")
        row, = maps["symmetry"]["X"]["regions"].values()
        self.assertCountEqual(row["center_self_vertices"], [0, 1, 2])

    def test_adjacent_material_uv_boundary_is_a_candidate_not_a_weld(self):
        pts = [[(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(1, 0, 0), (0, 0, 0), (0, -1, 0)]]
        parts = [part(f"n0:m0:p{i}", pos, [(0, 1, 2)], material=i,
                      uvs=[(0, 0), (1, 0), (0, 1)]) for i, pos in enumerate(pts)]
        summary, maps = analyze_geometry(parts)
        self.assertEqual(len(summary["regions"]), 2)
        candidates = maps["cross_primitive_boundary_candidates"]
        group, = candidates.values()
        self.assertEqual(group["classification"], "CANDIDATE")
        self.assertIs(group["material_difference"], True)
        self.assertIs(group["uv_disagreement"], True)
        self.assertIs(group["normal_disagreement"], None)
        self.assertEqual({member["part"] for member in group["members"]}, {p["id"] for p in parts})
        self.assertTrue(all(sorted(i["vertex_indices"]) == [0, 1] for i in group["members"]))
        third = part("n0:m0:p2", [(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 1, 2)], material=2)
        _, maps = analyze_geometry([*parts, third])
        ambiguous, = maps["cross_primitive_boundary_candidates"].values()
        self.assertEqual(ambiguous["classification"], "AMBIGUOUS")
        self.assertEqual(len(ambiguous["members"]), 3)

    def test_complete_sample_coverage_cannot_authorize_different_triangle_pair(self):
        square = [(-2, 0, 0), (-2, 2, 0), (-2, 2, 1), (-2, 0, 1)]
        item = part("n0:m0:p0", square + [(-x, y, z) for x, y, z in square],
                    [(0, 1, 2), (0, 2, 3), (5, 4, 7), (5, 7, 6)])
        summary, maps = analyze_geometry([item])
        observed = surface_candidates([item], maps["regions"])
        axis = next(x for x in observed if x["axis"] == "X")
        observation = next(x for x in axis["candidates"] if x["offset_m"] == 0)
        self.assertEqual(observation["reciprocal_pairs"], 4)
        self.assertEqual(observation["off_plane_coverage"], 1)
        self.assertEqual(axis["index_correspondence"], "NOT_ESTABLISHED")
        self.assertFalse(next(x for x in summary["symmetry"] if x["axis"] == "X")["region_pairs"])
        ids = sorted(maps["regions"])
        sig = digest(b"fixture")
        summary["surface_support"] = observed
        analysis = {"snapshot_sha256": sig, "snapshot": {}, "profile_sha256": sig, "maps_sha256": sig,
                    "module_sha256": sig, "structure": summary}
        doc = {"schema": "semantic-decisions/v1", "analysis_sha256": sig, "snapshot_sha256": sig,
               "regions": [{"region": rid, "faces": "all", "label": "UNKNOWN", "decision": "confirm",
                            "protect": False, "intentional_asymmetry": False, "loops": []} for rid in ids],
               "symmetry": [{"axis": "X", "regions": ids, "decision": "confirm"}]}
        profile = json.loads((Path(__file__).resolve().parents[1] / "contract.json").read_bytes())
        with self.assertRaisesRegex(ValueError, r"^HOLD_SYMMETRY_EVIDENCE$"):
            artist_plan(analysis, maps, doc, sig, profile)

    def test_surface_offset_vote_exposes_preserved_off_center_accessory(self):
        side = [(-2, 0, 0), (-2, 2, 0), (-2, 0, 1)]
        parts = [part("n0:m0:p0", side, [(0, 1, 2)]),
                 part("n0:m0:p1", [(-x, y, z) for x, y, z in side], [(0, 2, 1)]),
                 part("n0:m0:p2", [(9, 4, 0), (9, 5, 0), (9, 4, 1)], [(0, 1, 2)])]
        _, maps = analyze_geometry(parts)
        before = copy.deepcopy(maps)
        axis = next(x for x in surface_candidates(parts, maps["regions"]) if x["axis"] == "X")
        recovered = next(x for x in axis["candidates"] if "TRANSVERSE_SLICE_VOTE" in x["methods"]
                         and x["offset_m"] == 0)
        self.assertTrue(any(x["offset_m"] == 3.5 for x in axis["candidates"]))
        self.assertEqual(recovered["reciprocal_pairs"], 3)
        self.assertEqual(recovered["unmatched_positions"], 3)
        self.assertAlmostEqual(recovered["off_plane_coverage"], 6/9)
        self.assertEqual(axis["unmatched_policy"], "PRESERVE")
        self.assertEqual(maps, before)

    def test_unmeasured_surface_limit_is_unknown_not_zero(self):
        from p05.surface_symmetry import MAX_PROBED_POSITIONS

        triangles = [(i, i+1, i+2) for i in range(0, MAX_PROBED_POSITIONS+1, 3)]
        points = [(i+u, v, 0) for i in range(0, len(triangles)*2, 2) for u, v in ((0, 0), (1, 0), (0, 1))]
        item = part("n0:m0:p0", points, triangles)
        maps = {"r": {"part": item["id"], "face_indices": list(range(len(triangles)))}}
        axes = surface_candidates([item], maps)
        for axis in axes:
            self.assertEqual(axis["status"], "NOT_MEASURED_POSITION_LIMIT")
            for candidate in axis["candidates"]:
                self.assertIsNone(candidate["off_plane_coverage"])
                self.assertIsNone(candidate["reciprocal_pairs"])
                self.assertIsNone(candidate["unmatched_positions"])

    def test_remote_accessory_cannot_expand_fit_tolerance_over_the_body(self):
        left = [(13, 0, 0), (13, 2, 0), (13, 0, 1)]
        right = [(30-x, y, z) for x, y, z in left]
        far = [(10_000_000, 17_000_000, 21_000_000), (10_000_001, 17_000_000, 21_000_000),
               (10_000_000, 17_000_002, 21_000_000)]
        parts = [part("n0:m0:p0", left, [(0, 1, 2)]), part("n0:m0:p1", right, [(0, 2, 1)]),
                 part("n0:m0:p2", far, [(0, 1, 2)])]
        _, maps = analyze_geometry(parts)
        axis = next(x for x in surface_candidates(parts, maps["regions"]) if x["axis"] == "X")
        self.assertGreater(axis["tolerance_m"], 0)
        self.assertLess(axis["tolerance_m"], 0.1)
        center = next(c for c in axis["candidates"] if abs(c["offset_m"]-15) < 1e-9)
        self.assertEqual(center["matched_off_plane_positions"], 6)
        self.assertEqual(center["unmatched_positions"], 3)
        self.assertAlmostEqual(center["off_plane_coverage"], 6/9)


class SealedFixture:
    """Constructs actual bytes independently of the product's schema/fixture helpers."""
    def __init__(self, root, raw=False, *, degenerate=False):
        self.job = str(uuid4())
        self.forge = uuid4().hex
        self.run = root / "prior" / ("p04-" + uuid4().hex)
        self.original = root / "originals" / self.job
        self.reports = root / "prior" / "jobs" / self.forge / "inspection" / uuid4().hex
        self.jobs = root / "results"
        self.private = "reviewer-label-PRIVATE-7e5ce4"
        for directory in (self.run, self.original, self.reports / "agent", self.jobs):
            directory.mkdir(parents=True)
        positions = [(i, 0, 0) for i in range(6)] if degenerate else [
            (-2, 0, 0), (-2, 2, 0), (-2, 0, 1), (2, 2, 0), (2, 0, 1), (2, 0, 0)]
        doc, binary = sample_document(positions=positions, faces=[(0, 1, 2), (5, 4, 3)])
        doc["meshes"][0]["name"] = self.private
        self.glb = pack_glb(doc, binary)
        source = digest(self.glb)
        sid = str(uuid4())
        selected = {"schema": "mesh-scout-review/v1", "session_id": sid, "engine": "webglripper-1.3.2",
                    "selected_indices": [0], "selected_names": [self.private], "selected_count": 1,
                    "triangles": 2, "texture_count": 0}
        mode = "raw_preserve" if raw else "clean"
        status = "RAW_IMPORTED_WITH_WARNINGS" if raw else "CLEAN_PASS"
        receipt = {"job_id": self.job, "status": "done", "result": "PARTIAL", "maya_mode": mode,
                   "originals_dir": str(self.original), "model_path": str(self.original / "payload.glb"),
                   "files": [{"path": "payload.glb", "size": len(self.glb), "sha256": source}],
                   "review_provenance": selected, "rollback": {"status": "NOT_REQUIRED"}, "payload_sha256": source}
        if raw:
            receipt.update(raw_delivered=True, raw_status=status)
        else:
            receipt.update(clean_delivered=True, clean_maya=True, clean_status=status)
        receipt_bytes = json_bytes(receipt)
        (self.original / "payload.glb").write_bytes(self.glb)
        (self.original / "receipt.json").write_bytes(receipt_bytes)
        (self.run / "Receiver.json").write_bytes(receipt_bytes)
        material = digest(b"synthetic material geometry contract")
        manifest = digest(b"synthetic inspection-only FORGE manifest")
        inspection = {"status": "INSPECTION_ONLY", "inputs": {"project_source": source}, "material_seal": material,
                      "actions": [], "issues_before": [{"code": "RESOURCE_LIMIT"}]}
        inspect_bytes = json_bytes(inspection)
        (self.reports / "agent" / "Agent_Report.json").write_bytes(inspect_bytes)
        diagnostic = {"schema": "forge-project-diagnostic/1", "status": "DIAGNOSTIC_VERIFIED", "actions": [],
                      "eligible_repairs": [], "report_sha256": digest(inspect_bytes), "source_sha256": source,
                      "manifest_sha256": manifest, "material_seal": material, "asset_acceptance": "NOT_VERIFIED",
                      "source": {"unit": "m", "up": "y", "vertices": 6, "triangles": 2, "texture_count": 0}}
        diag_bytes = json_bytes(diagnostic)
        (self.reports / "Project_Diagnostic.json").write_bytes(diag_bytes)
        binding = {"job_uuid": self.job, "session_id": sid, "source_glb_sha256": source,
                   "receipt_sha256": digest(receipt_bytes), "selected": selected, "import_result": "PARTIAL",
                   "maya_mode": mode, "import_status": status, "topology_acceptance": "NOT_VERIFIED"}
        forge = {"status": "DIAGNOSTIC_VERIFIED", "job_id": self.forge, "source_sha256": source,
                 "manifest_sha256": manifest, "material_seal": material, "asset_acceptance": "NOT_VERIFIED",
                 "inspection": str(self.reports / "agent" / "Agent_Report.json"),
                 "diagnostic": str(self.reports / "Project_Diagnostic.json"),
                 "inspection_sha256": digest(inspect_bytes), "diagnostic_sha256": digest(diag_bytes),
                 "eligible_repairs": []}
        self.evidence = {"schema": "mesh-scout-forge-p04-evidence/v1", "binding": binding, "forge": forge,
                         "mutations": [], "repairs": [], "exports": [], "asset_acceptance": "NOT_VERIFIED"}
        self.pin = self.write_evidence()

    def write_evidence(self):
        data = json_bytes(self.evidence)
        (self.run / "evidence.json").write_bytes(data)
        return digest(data)

    def reseal_receipt(self, receipt):
        data = json_bytes(receipt)
        (self.original / "receipt.json").write_bytes(data)
        (self.run / "Receiver.json").write_bytes(data)
        self.evidence["binding"]["receipt_sha256"] = digest(data)
        self.pin = self.write_evidence()

    def resolve(self):
        return sealed(self.run, self.original, self.reports, self.pin)

    def protected(self):
        return {file: digest(file.read_bytes()) for entry in (self.run, self.original, self.reports)
                for file in entry.rglob("*") if file.is_file()}


class IndependentBinding(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.fixture = SealedFixture(self.root)

    def test_clean_raw_and_partial_scope(self):
        for fixture in (self.fixture, SealedFixture(self.root / "raw", raw=True)):
            before = fixture.protected()
            glb, snapshot, upstream = fixture.resolve()
            self.assertEqual(glb, fixture.glb)
            self.assertEqual(snapshot["source_glb_sha256"], digest(glb))
            self.assertEqual(snapshot["receipt_sha256"], digest((fixture.original / "receipt.json").read_bytes()))
            self.assertEqual(snapshot["import_result"], "PARTIAL")
            self.assertEqual(upstream["asset_acceptance"], "NOT_VERIFIED")
            self.assertEqual(upstream["overlap"], "NOT_VERIFIED")
            self.assertIn("RESOURCE_LIMIT", upstream["issue_codes"])
            self.assertNotIn(fixture.private, json.dumps([snapshot, upstream]))
            self.assertEqual(before, fixture.protected())

    def test_every_prior_byte_boundary_including_json_whitespace(self):
        f = self.fixture
        for path in (f.original / "receipt.json", f.run / "Receiver.json", f.original / "payload.glb",
                     f.reports / "agent" / "Agent_Report.json", f.reports / "Project_Diagnostic.json",
                     f.run / "evidence.json"):
            with self.subTest(file=path.name):
                previous = path.read_bytes()
                path.write_bytes(previous + b" ")
                try:
                    with self.assertRaisesRegex(ValueError, r"^HOLD_"):
                        f.resolve()
                finally:
                    path.write_bytes(previous)

    def test_other_valid_job_or_report_root_refused(self):
        f = self.fixture
        other = SealedFixture(self.root / "other")
        for original, reports, pin in ((other.original, f.reports, f.pin), (f.original, other.reports, f.pin),
                                       (f.original, f.reports, other.pin)):
            with self.subTest(original=original.name, reports=reports.name, pin=pin):
                with self.assertRaisesRegex(ValueError, r"^HOLD_"):
                    sealed(f.run, original, reports, pin)

    def test_web_control_fields_ignored_and_path_never_projected(self):
        # Pinning this synthetic evidence is an explicit local fixture operation.
        # The file paths under test are deliberately absent. Opening one would fail.
        f = self.fixture
        f.evidence["forge"].update(inspection="https://asset.invalid/fake.json",
                                   diagnostic=str(self.root / "absent-private-tool.py"))
        f.evidence["binding"].update(output_path=str(self.root / f.private))
        f.pin = f.write_evidence()
        _, snapshot, upstream = f.resolve()
        output = json.dumps([snapshot, upstream])
        for forbidden in (f.private, ".invalid", "absent-private-tool", str(self.root)):
            self.assertNotIn(forbidden, output)
        self.assertFalse((self.root / f.private).exists())

    def test_legacy_clean_and_raw_mode_contradiction(self):
        f = self.fixture
        receipt = json.loads((f.original / "receipt.json").read_bytes())
        del receipt["maya_mode"]
        f.reseal_receipt(receipt)
        self.assertEqual(f.resolve()[1]["mode"], "clean")
        receipt["maya_mode"] = "raw_preserve"
        f.reseal_receipt(receipt)
        with self.assertRaisesRegex(ValueError, r"^HOLD_"):
            f.resolve()

    def test_private_arbitrary_terminal_result_refused(self):
        f = self.fixture
        receipt = json.loads((f.original / "receipt.json").read_bytes())
        receipt["result"] = f.evidence["binding"]["import_result"] = str(self.root / f.private)
        f.reseal_receipt(receipt)
        with self.assertRaisesRegex(ValueError, r"^HOLD_"):
            f.resolve()

    def test_alias_to_exact_original_bytes_is_refused(self):
        f = self.fixture
        parent = self.root / "alias"
        parent.mkdir()
        alias = parent / f.job
        if os.name == "nt":
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                            "New-Item -ItemType Junction -Path $env:P05_REVIEW_LINK "
                            "-Target $env:P05_REVIEW_TARGET -ErrorAction Stop | Out-Null"],
                           env={**os.environ, "P05_REVIEW_LINK": str(alias), "P05_REVIEW_TARGET": str(f.original)},
                           check=True, capture_output=True, timeout=12)
        else:
            alias.symlink_to(f.original, target_is_directory=True)
        try:
            with self.assertRaisesRegex(ValueError, r"^HOLD_LOCAL_PATH$"):
                sealed(f.run, alias, f.reports, f.pin)
        finally:
            if os.name == "nt":
                alias.rmdir()
            else:
                alias.unlink()
        self.assertEqual((f.original / "payload.glb").read_bytes(), f.glb)


class IndependentDecisions(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads((Path(__file__).resolve().parents[1] / "contract.json").read_bytes())
        self.source_parts = [
            part("n0:m0:p0", [(-2, 0, 0), (-2, 2, 0), (-2, 0, 1)], [(0, 1, 2)]),
            part("n1:m1:p0", [(2, 0, 0), (2, 2, 0), (2, 0, 1)], [(0, 2, 1)]),
        ]
        self.source_parts[0]["name_hint"] = "eyeBagPrivateCanary"
        summary, self.maps = analyze_geometry(self.source_parts)
        summary = annotate(self.source_parts, summary, self.maps)
        self.pin = digest(b"independent analysis fixture")
        self.snapshot = digest(b"independent snapshot fixture")
        self.analysis = {"snapshot_sha256": self.snapshot, "snapshot": {},
                         "profile_sha256": digest(b"profile"), "maps_sha256": digest(b"maps"),
                         "module_sha256": digest(b"module"), "structure": summary}
        self.ids = sorted(self.maps["regions"])
        self.x = {"axis": "X", "regions": self.ids, "decision": "confirm"}

    def row(self, rid, label, decision="confirm", **extra):
        return {"region": rid, "faces": "all", "label": label, "decision": decision,
                "protect": False, "intentional_asymmetry": False, "loops": [], **extra}

    def review(self, regions, symmetry=None, **changes):
        doc = {"schema": "semantic-decisions/v1", "analysis_sha256": self.pin,
               "snapshot_sha256": self.snapshot, "regions": regions, "symmetry": symmetry or [], **changes}
        return artist_plan(self.analysis, self.maps, doc, self.pin, self.profile)

    def test_named_anatomy_is_hypothesis_and_scrubbed(self):
        rows = self.analysis["structure"]["regions"]
        first = next(r for r in rows if r["part"] == self.source_parts[0]["id"])
        self.assertEqual(first["anatomy"], "UNKNOWN")
        hint = next(x for x in first["hypotheses"] if x["method"] == "SOURCE_NAME_TOKENS")
        self.assertEqual(set(hint["candidate_labels"]), {"EYE", "ACCESSORY"})
        self.assertIn("UNKNOWN", hint["alternatives"])
        self.assertNotIn("PrivateCanary", json.dumps([self.analysis, self.maps]))

    def test_reject_one_alternative_and_confirm_another_in_either_order(self):
        a = self.row(self.ids[0], "EYE", "reject")
        b = self.row(self.ids[0], "CLOTHING")
        for order in ([a, b], [b, a]):
            with self.subTest(first=order[0]["decision"]):
                result = self.review(order)
                self.assertFalse(result["authorizes_execution"])
                self.assertEqual(result["geometry_mutations"], [])
                self.assertEqual({(x["label"], x["decision"]) for x in result["regions"]},
                                 {("EYE", "reject"), ("CLOTHING", "confirm")})

    def test_same_label_duplicate_or_conflict_refused(self):
        a = self.row(self.ids[0], "EYE")
        b = self.row(self.ids[0], "EYE", "reject")
        for order in ([a, b], [b, a], [a, a], [b, b]):
            with self.subTest(order=order):
                with self.assertRaisesRegex(ValueError, r"^HOLD_"):
                    self.review(order)

    def test_plan_records_author_loop_constraints_and_pair_without_execution(self):
        rows = [self.row(rid, "EYE", loops=["eye_loop"]) for rid in self.ids]
        result = self.review(rows, [self.x])
        self.assertEqual(result["regions"], rows)
        self.assertEqual(result["symmetry"], [self.x])
        self.assertIs(result["authorizes_execution"], False)
        self.assertEqual(result["geometry_mutations"], [])
        self.assertEqual(result["retopology"], "NOT_RUN")
        self.assertTrue(any("material" in x and "seam" in x for x in result["defaults"]))

    def test_each_requested_anatomical_loop_is_an_explicit_artist_constraint(self):
        for label, loop in (("EYE", "eye_loop"), ("MOUTH", "mouth_loop"),
                            ("HAND", "finger_loop"), ("JOINT", "joint_loop")):
            with self.subTest(label=label):
                result = self.review([self.row(self.ids[0], label, loops=[loop])])
                self.assertEqual(result["regions"][0]["loops"], [loop])
                self.assertFalse(result["authorizes_execution"])

    def test_unique_detail_or_missing_explicit_region_blocks_pair(self):
        lo, hi = self.ids
        rows = [self.row(lo, "ACCESSORY", protect=True, intentional_asymmetry=True), self.row(hi, "UNKNOWN")]
        for decision in (rows, [self.row(lo, "UNKNOWN")], []):
            with self.subTest(decision=decision):
                with self.assertRaisesRegex(ValueError, r"^HOLD_"):
                    self.review(decision, [self.x])
        self.assertTrue(self.review(rows)["regions"][0]["intentional_asymmetry"])

    def test_wrong_scope_pins_and_unsafe_fields_never_form_plan(self):
        safe = self.row(self.ids[0], "EYE")
        cases = [dict(analysis_sha256="0" * 64), dict(snapshot_sha256="f" * 64), dict(execute=True)]
        for replacement in cases:
            with self.subTest(replacement=replacement):
                with self.assertRaisesRegex(ValueError, r"^HOLD_"):
                    self.review([safe], **replacement)
        for malicious in (self.row("foreign", "EYE"), {**safe, "faces": [1]}, {**safe, "faces": [True]},
                          {**safe, "loops": ["finger_loop"]}, {**safe, "command": "https://asset.invalid/"}):
            with self.subTest(malicious=malicious):
                with self.assertRaisesRegex(ValueError, r"^HOLD_"):
                    self.review([malicious])


class IndependentCommands(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.fixture = SealedFixture(self.root)

    def cli(self, operation, f=None, out=None, **flags):
        f = f or self.fixture
        values = {"run": f.run, "original": f.original, "reports": f.reports,
                  "evidence-sha": f.pin, "out-root": out or f.jobs, **flags}
        args = [sys.executable, "-B", "-m", "p05", operation]
        for flag, value in values.items():
            args.extend(["--" + flag, str(value)])
        result = subprocess.run(args, cwd=Path(__file__).resolve().parents[2], capture_output=True,
                                text=True, timeout=20, check=False)
        output = result.stdout + result.stderr
        self.assertNotIn(str(self.root), output)
        self.assertNotIn(f.private, output)
        return result.returncode, json.loads(output)

    def analyzed(self):
        code, reply = self.cli("analyze")
        self.assertEqual(code, 0, reply)
        job = self.fixture.jobs / reply["job"]
        self.assertEqual(digest((job / "analysis.json").read_bytes()), reply["artifact_sha256"])
        return job, reply["artifact_sha256"]

    def decisions(self, job, pin):
        analysis = json.loads((job / "analysis.json").read_bytes())
        rid = analysis["structure"]["regions"][0]["id"]
        doc = {"schema": "semantic-decisions/v1", "analysis_sha256": pin,
               "snapshot_sha256": analysis["snapshot_sha256"], "symmetry": [],
               "regions": [{"region": rid, "faces": "all", "label": "EYE", "decision": "reject",
                            "protect": False, "intentional_asymmetry": False, "loops": []}]}
        dest = self.root / "local-decisions.json"
        dest.write_bytes(json_bytes(doc))
        return {"analysis": job, "analysis-sha": pin, "decisions": dest}

    def assert_command_hold(self, operation, f=None, **flags):
        f = f or self.fixture
        previous = set(f.jobs.iterdir())
        code, reply = self.cli(operation, f=f, **flags)
        self.assertEqual(code, 2, reply)
        self.assertEqual(reply["status"], "HOLD")
        self.assertRegex(reply["reason"], r"^HOLD_[A-Z0-9_]+$")
        self.assertEqual(set(f.jobs.iterdir()), previous)

    def test_deterministic_outputs_manifest_privacy_and_author_plan_cli(self):
        f = self.fixture
        before = f.protected()
        first, pin = self.analyzed()
        second, pin2 = self.analyzed()
        self.assertNotEqual(first, second)
        self.assertEqual(pin, pin2)
        one = {p.name: p.read_bytes() for p in first.iterdir()}
        self.assertEqual(one, {p.name: p.read_bytes() for p in second.iterdir()})
        manifest = json.loads(one["manifest.json"])
        self.assertEqual(set(one), {"manifest.json", "analysis.json", "maps.json", "atlas.html"})
        self.assertEqual(manifest["files"], {k: digest(v) for k, v in one.items() if k != "manifest.json"})
        for raw in one.values():
            self.assertNotIn(str(self.root).encode(), raw)
            self.assertNotIn(f.private.encode(), raw)
        flags = self.decisions(first, pin)
        code, reply = self.cli("review-plan", **flags)
        self.assertEqual(code, 0, reply)
        plan_dir = f.jobs / reply["job"]
        plan = json.loads((plan_dir / "plan.json").read_bytes())
        self.assertEqual(plan["analysis_sha256"], pin)
        self.assertEqual(plan["decisions_sha256"], digest(flags["decisions"].read_bytes()))
        self.assertIs(plan["authorizes_execution"], False)
        self.assertEqual(plan["geometry_mutations"], [])
        self.assertEqual(plan["regions"][0]["decision"], "reject")
        self.assertEqual(digest((plan_dir / "plan.json").read_bytes()), reply["artifact_sha256"])
        self.assertEqual(before, f.protected())
        self.assertEqual(one, {p.name: p.read_bytes() for p in first.iterdir()})

    def test_atlas_drawn_corners_csp_and_embedded_privacy(self):
        class Page(HTMLParser):
            section = None
            def __init__(self):
                super().__init__()
                self.parts = {"data": [], "js": []}
                self.resources = []
                self.policy = ""

            def handle_starttag(self, tag, attrs):
                fields = dict(attrs)
                self.resources.extend(fields[k] for k in ("src", "href") if k in fields)
                if tag == "meta" and fields.get("http-equiv") == "Content-Security-Policy":
                    self.policy = fields["content"]
                elif tag == "template" and fields.get("id") == "data":
                    self.section = "data"
                elif tag == "script":
                    self.section = "js"

            def handle_data(self, value):
                if self.section:
                    self.parts[self.section].append(value)

            def handle_endtag(self, tag):
                if tag in ("template", "script"):
                    self.section = None

        job, pin = self.analyzed()
        page = Page()
        page.feed((job / "atlas.html").read_text(encoding="utf8"))
        signed = hashlib.sha256("".join(page.parts["js"]).encode()).digest()
        self.assertIn("sha256-" + base64.b64encode(signed).decode(), page.policy)
        self.assertIn("connect-src 'none'", page.policy)
        self.assertIn("default-src 'none'", page.policy)
        self.assertEqual(page.resources, [])
        raw = base64.b64decode("".join(page.parts["data"]), validate=True)
        self.assertNotIn(self.fixture.private.encode(), raw)
        self.assertNotIn(self.root.name.encode(), raw)
        drawing = json.loads(raw)
        self.assertEqual(drawing["analysis_sha256"], pin)
        self.assertEqual(drawing["snapshot_sha256"], json.loads((job / "analysis.json").read_bytes())["snapshot_sha256"])
        left = [(-2, 0, 0), (-2, 2, 0), (-2, 0, 1)]
        right = [(2, 0, 0), (2, 0, 1), (2, 2, 0)]
        expected = [[[x/4, (y-1)/4, (z-0.5)/4] for x, y, z in tri] for tri in [left, right]]
        draw = {row[1]: row for row in drawing["draw"]}
        self.assertEqual({i: t[2:] for i,t in draw.items()}, dict(enumerate(expected)))
        analysis = json.loads((job / "analysis.json").read_bytes())
        maps = json.loads((job / "maps.json").read_bytes())
        for index, tri in draw.items():
            region = drawing["regions"][tri[0]]["id"]
            self.assertIn(index, maps["regions"][region]["face_indices"])
            self.assertIn(region, [r["id"] for r in analysis["structure"]["regions"]])

    def test_tampered_visual_even_with_forged_manifest_never_confirms_artist(self):
        job, pin = self.analyzed()
        flags = self.decisions(job, pin)
        visual = job / "atlas.html"
        visual.write_bytes(b"<html>show a different source or different region IDs</html>")
        self.assert_command_hold("review-plan", **flags)
        manifest = job / "manifest.json"
        forged = json.loads(manifest.read_bytes())
        forged["files"]["atlas.html"] = digest(visual.read_bytes())
        manifest.write_bytes(json_bytes(forged))
        self.assert_command_hold("review-plan", **flags)

    def test_forged_geometry_even_with_matching_self_reported_pins(self):
        job, _ = self.analyzed()
        file = job / "analysis.json"
        value = json.loads(file.read_bytes())
        value["structure"]["regions"][0]["anatomy"] = "FACE"
        forged = json_bytes(value)
        file.write_bytes(forged)
        updated = digest(forged)
        manifest = job / "manifest.json"
        listing = json.loads(manifest.read_bytes())
        listing["files"]["analysis.json"] = updated
        manifest.write_bytes(json_bytes(listing))
        self.assert_command_hold("review-plan", **self.decisions(job, updated))

        job, previous = self.analyzed()
        flags = self.decisions(job, previous)
        map_file, source_file, index_file = (job / n for n in ("maps.json", "analysis.json", "manifest.json"))
        maps = json.loads(map_file.read_bytes())
        next(iter(maps["regions"].values()))["face_indices"].append(321)
        map_file.write_bytes(json_bytes(maps))
        self.assert_command_hold("review-plan", **flags)
        source = json.loads(source_file.read_bytes())
        source["maps_sha256"] = digest(map_file.read_bytes())
        source_file.write_bytes(json_bytes(source))
        index = json.loads(index_file.read_bytes())
        index["files"].update({"maps.json": source["maps_sha256"], "analysis.json": digest(source_file.read_bytes())})
        index_file.write_bytes(json_bytes(index))
        self.assert_command_hold("review-plan", **self.decisions(job, index["files"]["analysis.json"]))

    def test_wrong_snapshot_same_glb_and_stale_decisions(self):
        job, pin = self.analyzed()
        flags = self.decisions(job, pin)
        other = SealedFixture(self.root / "other")
        self.assertEqual(other.glb, self.fixture.glb)
        self.assert_command_hold("review-plan", f=other, **flags)
        self.assert_command_hold("review-plan", **{**flags, "analysis-sha": "0" * 64})
        doc = json.loads(flags["decisions"].read_bytes())
        doc["snapshot_sha256"] = "0" * 64
        flags["decisions"].write_bytes(json_bytes(doc))
        self.assert_command_hold("review-plan", **flags)

    def test_output_inside_original_rejected_before_writes(self):
        f = self.fixture
        baseline = f.protected()
        self.assert_command_hold("analyze", out=f.original)
        self.assertEqual(set(f.original.iterdir()), {f.original / "payload.glb", f.original / "receipt.json"})
        self.assertEqual(f.protected(), baseline)

    def test_cancel_during_generated_job_creation_rolls_back(self):
        from p05.pipeline import analyze

        f = self.fixture
        before = f.protected()
        class Cancelled(RuntimeError):
            pass

        def cancel_after_first_write():
            if any(child.is_file() for child in f.jobs.rglob("analysis.json")):
                raise Cancelled()

        with self.assertRaises(Cancelled):
            analyze(f.run, f.original, f.reports, f.pin, f.jobs, check=cancel_after_first_write)
        self.assertEqual(f.protected(), before)
        self.assertEqual(list(f.jobs.iterdir()), [])

    def test_concurrent_repeat_gives_two_sealed_jobs(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = list(pool.map(lambda _: self.analyzed(), range(2)))
        self.assertNotEqual(jobs[0][0], jobs[1][0])
        self.assertEqual(jobs[0][1], jobs[1][1])
        for folder, _ in jobs:
            self.assertEqual(set(json.loads((folder / "manifest.json").read_bytes())["files"]),
                             {"analysis.json", "maps.json", "atlas.html"})

    def test_expired_deadline_publishes_nothing(self):
        from p05.pipeline import analyze

        f = self.fixture
        with patch("p05.pipeline.time.monotonic", side_effect=[1.0, 100000.0]):
            with self.assertRaisesRegex(ValueError, r"^HOLD_TIMEOUT$"):
                analyze(f.run, f.original, f.reports, f.pin, f.jobs)
        self.assertEqual(list(f.jobs.iterdir()), [])

    def test_degenerate_only_asset_never_offers_artist_regions(self):
        self.assert_command_hold("analyze", f=SealedFixture(self.root / "bad", degenerate=True))

    def test_detached_operator_uses_only_pinned_roots_and_a_fixed_local_report(self):
        f = self.fixture
        operator = self.root / "operator" / "host.json"
        operator.parent.mkdir()
        protected = self.root / "profile"
        protected.mkdir()
        spec = {"schema": "mesh-scout-forge-operator-host/v1", "output_root": str(f.run.parent),
                "import_root": str(f.original.parent), "jobs_root": str(f.reports.parents[2]),
                "profile_root": str(protected)}
        operator.write_bytes(json_bytes(spec))
        # The evidence field contributes only its bounded inspection ID. The URI is never requested.
        f.evidence["forge"]["diagnostic"] = "https://asset.invalid/" + f.reports.name + "/escape.py"
        f.pin = f.write_evidence()
        _, expected = self.analyzed()
        base = {"operator": operator, "operator-sha": digest(operator.read_bytes()), "run-name": f.run.name,
                "evidence-sha": f.pin, "out-root": f.jobs}
        for changes, expected_code in (({}, 0), ({"operator-sha": "f"*64}, 2),
                                       ({"evidence-sha": "0"*64}, 2),
                                       ({"run-name": "../" + f.run.name}, 2), ({"out-root": protected}, 2)):
            with self.subTest(changes=changes):
                before = set(f.jobs.iterdir())
                args = [sys.executable, "-B", "-m", "p05", "analyze-forge-job"]
                for name, value in {**base, **changes}.items():
                    args.extend(["--" + name, str(value)])
                run = subprocess.run(args, cwd=Path(__file__).resolve().parents[2], capture_output=True,
                                     text=True, timeout=20, check=False)
                self.assertEqual(run.returncode, expected_code, run.stdout + run.stderr)
                output = run.stdout + run.stderr
                self.assertNotIn(self.root.name, output)
                self.assertNotIn(".invalid", output)
                receipt = json.loads(output)
                if expected_code:
                    self.assertEqual(receipt["status"], "HOLD")
                    self.assertEqual(set(f.jobs.iterdir()), before)
                else:
                    self.assertEqual(receipt["artifact_sha256"], expected)
                self.assertEqual(list(protected.iterdir()), [])

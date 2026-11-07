import struct
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from p05.geometry import analyze_geometry
from p05.pipeline import analyze, review_plan
from p05.seal import decode, encode, sha
from p05.tests.fixture import fixture
from p05.tests.test_geometry_input import glb
from p06.proposal import _proposal_content, propose


def annulus_glb():
    # This is a flat square ring with two closed contours. Its analytic area is 16 - 4.
    points = [(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0),
              (-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]
    faces = []
    for a in range(4):
        b = (a + 1) % 4
        faces.extend([(a, b, b + 4), (a, b + 4, a + 4)])
    data = b"".join(struct.pack("<8f", x, y, z, 0, 0, 1, 0.5 + x / 4, 0.5 + y / 4) for x, y, z in points)
    data += b"".join(struct.pack("<3H", *face) for face in faces)
    doc = {
        "asset": {"version": "2.0"}, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "Eye guide"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                                    "indices": 3, "material": 0}]}], "materials": [{}],
        "buffers": [{"byteLength": len(data)}], "bufferViews": [
            {"buffer": 0, "byteLength": 256, "byteStride": 32, "target": 34962},
            {"buffer": 0, "byteOffset": 256, "byteLength": 48, "target": 34963},
        ],
        "accessors": [{"bufferView": 0, "byteOffset": offset, "componentType": 5126, "count": 8, "type": kind}
                      for offset, kind in ((0, "VEC3"), (12, "VEC3"), (24, "VEC2"))]
        + [{"bufferView": 1, "componentType": 5123, "count": 24, "type": "SCALAR"}],
    }
    return glb(doc, data)


def confirm(rid, faces="all", *, protect=False, asymmetric=False, loops=("eye_loop",)):
    return {"region": rid, "faces": faces, "label": "EYE", "decision": "confirm", "protect": protect,
            "intentional_asymmetry": asymmetric, "loops": list(loops)}


def make_part(pid, points, tris, **attrs):
    return {"id": pid, "positions": points, "triangles": tris, "material": None, "uvs": None, "normals": None,
            "node_index": 0, "mesh_index": 0, "primitive_index": 0, **attrs}


def geometry_proposal(parts, decisions):
    structure, maps = analyze_geometry(parts)
    analysis = {"structure": structure, "snapshot": {}}
    plan = {"regions": decisions, "symmetry": [], "defaults": []}
    return _proposal_content(parts, analysis, maps, plan, {}, lambda: None)


class SealedProposalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="p06-owned-propose-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def prepare(self, ring=True, symmetry=False):
        if ring:
            with patch("p05.tests.fixture.model", annulus_glb):
                base = fixture(self.root)
        else:
            base = fixture(self.root)
        analysis = analyze(*base)
        analysis_bytes = (analysis / "analysis.json").read_bytes()
        parsed = decode(analysis_bytes)
        rids = [r["id"] for r in parsed["structure"]["regions"]]
        decision_file = self.root / "decisions.json"
        decision_file.write_bytes(encode({
            "schema": "semantic-decisions/v1", "analysis_sha256": sha(analysis_bytes),
            "snapshot_sha256": parsed["snapshot_sha256"], "regions": [confirm(r) for r in rids],
            "symmetry": [{"axis": "X", "regions": rids, "decision": "confirm"}] if symmetry else [],
        }))
        plan = review_plan(*base, analysis, sha(analysis_bytes), decision_file)
        plan_sha = sha((plan / "plan.json").read_bytes())
        return (*base, analysis, sha(analysis_bytes), decision_file, plan, plan_sha)

    def test_annulus_complete_artifact_uses_real_seal_and_all_source_contours(self):
        args = self.prepare()
        prior = [args[0] / "evidence.json", args[1] / "payload.glb", args[1] / "receipt.json",
                 args[5] / "analysis.json", args[5] / "maps.json", args[8] / "plan.json", args[7]]
        original = {p: p.read_bytes() for p in prior}
        folder = propose(*args)
        raw = (folder / "proposal.json").read_bytes()
        result = decode(raw)
        self.assertEqual(set(p.name for p in folder.iterdir()), {"proposal.json", "manifest.json"})
        self.assertEqual(decode((folder / "manifest.json").read_bytes())["files"], {"proposal.json": sha(raw)})
        self.assertEqual(result["schema"], "retopo-plan/v1")
        self.assertFalse(result["authorizes_execution"])
        self.assertEqual(result["geometry_mutations"], [])
        self.assertEqual(result["exports"], [])
        self.assertEqual(result["input_pins"]["source_glb_sha256"], sha(original[args[1] / "payload.glb"]))
        self.assertEqual(result["input_pins"]["semantic_plan_sha256"], args[-1])
        self.assertEqual(result["input_pins"]["decisions_sha256"], sha(original[args[7]]))
        region, = result["regions"]
        self.assertAlmostEqual(region["surface_area_m2"], 12)
        self.assertEqual(region["face_indices"], list(range(8)))
        self.assertEqual(region["unconfirmed_face_indices"], [])
        area, = region["confirmed_areas"]
        self.assertEqual(area["requested_loops"], ["eye_loop"])
        self.assertEqual(area["guide_status"], "ARTIST_GUIDE_REQUIRED")
        self.assertEqual(area["boundary"]["classification"], "MULTIPLE_CLOSED_LOOPS")
        self.assertEqual([c["chains"] for c in area["boundary"]["components"]],
                         [[[0, 1, 2, 3, 0]], [[4, 5, 6, 7, 4]]])
        self.assertEqual(area["boundary"]["mask_interface_edges"], [])
        self.assertEqual(result["symmetry"]["confirmed_pairs"], [])
        self.assertEqual(result["parts"][0]["material"], 0)
        self.assertEqual(result["parts"][0]["texcoord_0"], "RETAIN_SOURCE_CORNERS")
        self.assertEqual(result["parts"][0]["normals"], "RETAIN_SOURCE_DIRECTIONS")
        second = propose(*args)
        self.assertNotEqual(second, folder)
        self.assertEqual((second / "proposal.json").read_bytes(), raw)
        self.assertEqual({p: p.read_bytes() for p in prior}, original)

    def test_selected_pair_requires_artist_confirmation_and_carries_actual_source_face_map(self):
        args = self.prepare(ring=False, symmetry=True)
        result = decode((propose(*args) / "proposal.json").read_bytes())
        entry, = result["symmetry"]["confirmed_pairs"]
        self.assertEqual(entry["axis"], "X")
        self.assertEqual(entry["face_pairs"], [[0, 0]])
        self.assertEqual(entry["regions"], ["n0:m0:p0:c0", "n1:m1:p0:c0"])
        self.assertFalse(result["symmetry"]["mirroring_executed"])
        decision = decode(args[7].read_bytes())
        decision["symmetry"] = []
        args[7].write_bytes(encode(decision))
        second_plan = review_plan(*args[:8])
        second = propose(*args[:8], second_plan, sha((second_plan / "plan.json").read_bytes()))
        self.assertEqual(decode((second / "proposal.json").read_bytes())["symmetry"]["confirmed_pairs"], [])

    def test_cli_returns_the_digest_of_its_new_reviewable_file(self):
        from p06.__main__ import main

        names = ("run", "original", "reports", "evidence-sha", "out-root", "analysis", "analysis-sha",
                 "decisions", "plan", "plan-sha")
        args = self.prepare()
        argv = ["propose"]
        for name, value in zip(names, args):
            argv.extend(["--" + name, str(value)])
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(argv), 0)
        received = decode(output.getvalue())
        self.assertEqual(received["status"], "SAVED")
        self.assertEqual(received["file"], "proposal.json")
        artifact = args[4] / received["job"] / received["file"]
        self.assertEqual(received["sha256"], sha(artifact.read_bytes()))

    def test_rehashed_forged_plan_and_substituted_decisions_both_hold(self):
        args = self.prepare()
        plan, manifest = args[8] / "plan.json", args[8] / "manifest.json"
        original_plan, original_manifest = plan.read_bytes(), manifest.read_bytes()
        altered = decode(original_plan)
        altered["authorizes_execution"] = True
        changed = encode(altered)
        plan.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, "HOLD_SEMANTIC_PLAN_PIN"):
            propose(*args)
        manifest.write_bytes(encode({"schema": "semantic-artifacts/v1", "files": {"plan.json": sha(changed)}}))
        with self.assertRaisesRegex(ValueError, "HOLD_SEMANTIC_PLAN_REPRODUCTION"):
            propose(*args[:-1], sha(changed))
        plan.write_bytes(original_plan)
        manifest.write_bytes(original_manifest)
        decision = decode(args[7].read_bytes())
        decision["regions"][0]["protect"] = True
        args[7].write_bytes(encode(decision))
        with self.assertRaisesRegex(ValueError, "HOLD_SEMANTIC_PLAN_REPRODUCTION"):
            propose(*args)
        self.assertEqual(list(args[4].glob("retopo-proposal-*")), [])

    def test_invalid_output_root_and_staged_cancellation_leave_inputs_and_previous_jobs_intact(self):
        args = self.prepare()
        with self.assertRaisesRegex(ValueError, "HOLD_OUTPUT_OVERLAPS_INPUT"):
            propose(*args[:4], args[8], *args[5:])
        first = propose(*args)
        first_bytes = (first / "proposal.json").read_bytes()

        def cancel_at_commit():
            for job in args[4].glob("retopo-proposal-*"):
                if job != first and (job / "proposal.json").is_file():
                    raise TimeoutError("cancel-stage")

        with self.assertRaisesRegex(TimeoutError, "cancel-stage"):
            propose(*args, check=cancel_at_commit)
        self.assertEqual(list(args[4].glob("retopo-proposal-*")), [first])
        self.assertEqual((first / "proposal.json").read_bytes(), first_bytes)

    def test_input_changed_after_staging_prevents_terminal_manifest(self):
        args = self.prepare()
        changed = False

        def change_decisions():
            nonlocal changed
            if not changed and any((p / "proposal.json").is_file() for p in args[4].glob("retopo-proposal-*")):
                changed = True
                args[7].write_bytes(args[7].read_bytes() + b" ")

        with self.assertRaisesRegex(ValueError, "HOLD_CHANGED_INPUT"):
            propose(*args, check=change_decisions)
        self.assertTrue(changed)
        self.assertEqual(list(args[4].glob("retopo-proposal-*")), [])

    def test_changed_staged_proposal_cannot_receive_a_completion_manifest(self):
        args = self.prepare()
        changed = False

        def tamper():
            nonlocal changed
            for job in args[4].glob("retopo-proposal-*"):
                artifact = job / "proposal.json"
                if not changed and artifact.is_file():
                    changed = True
                    artifact.write_bytes(b"{}")

        with self.assertRaisesRegex(ValueError, "HOLD_CHANGED_PROPOSAL"):
            propose(*args, check=tamper)
        self.assertTrue(changed)
        self.assertEqual(list(args[4].glob("retopo-proposal-*")), [])


class ProposalTopologyTests(unittest.TestCase):
    def test_partial_mask_protection_asymmetry_rejection_and_distinct_cut_edges(self):
        p = make_part("sheet", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2), (0, 2, 3)])
        reject = {**confirm("sheet:c0", [1], loops=()), "label": "MOUTH", "decision": "reject"}
        result = geometry_proposal([p], [confirm("sheet:c0", [0], protect=True, asymmetric=True), reject])
        region, = result["regions"]
        self.assertEqual(region["protected_face_indices"], [0])
        self.assertEqual(region["intentional_asymmetry_face_indices"], [0])
        self.assertEqual(region["unconfirmed_face_indices"], [1])
        self.assertEqual(region["rejected_labels"][0]["face_indices"], [1])
        area, = region["confirmed_areas"]
        self.assertEqual(area["guide_status"], "PROTECTED_REFERENCE_ONLY")
        self.assertEqual(area["surface_area_m2"], 0.5)
        self.assertEqual(area["boundary"]["source_open_edges"], [[0, 1], [1, 2]])
        self.assertEqual(area["boundary"]["mask_interface_edges"], [[0, 2]])
        self.assertEqual(area["boundary"]["components"][0]["chains"], [[0, 1, 2, 0]])

    def test_nonmanifold_edge_is_quarantined_and_remaining_chain_is_open(self):
        p = make_part("fan", [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (0, -1, 0)],
                      [(0, 1, 2), (1, 0, 3), (0, 1, 4)])
        region, = geometry_proposal([p], [confirm("fan:c0", [0])])["regions"]
        area, = region["confirmed_areas"]
        self.assertEqual(area["guide_status"], "HOLD_TOPOLOGY")
        boundary = area["boundary"]
        self.assertEqual(boundary["nonmanifold_edges"], [[0, 1]])
        self.assertEqual(boundary["classification"], "OPEN_CHAIN")
        self.assertEqual(boundary["components"][0]["chains"], [[0, 2, 1]])

    def test_branched_boundaries_stop_at_pinched_vertex_without_pairing_branches(self):
        p = make_part("pinch", [(0, 0, 0), (-1, 0, 0), (0, 1, 0), (1, 0, 0), (0, -1, 0)],
                      [(0, 1, 2), (0, 3, 4)])
        region, = geometry_proposal([p], [confirm("pinch:c0")])["regions"]
        self.assertEqual(region["boundary"]["classification"], "BRANCHED")
        component, = region["boundary"]["components"]
        self.assertEqual(component["branch_vertices"], [0])
        self.assertEqual(component["chains"], [[0, 1, 2, 0], [0, 3, 4, 0]])
        self.assertEqual(region["confirmed_areas"][0]["guide_status"], "HOLD_TOPOLOGY")

    def test_uv_normal_and_material_contacts_keep_both_primitive_indices(self):
        a = make_part("a", [(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)], material=0,
                      uvs=[(0, 0), (1, 0), (0, 1)], normals=[(0, 0, 1)] * 3)
        b = make_part("b", [(1, 0, 0), (0, 0, 0), (0, -1, 0)], [(0, 1, 2)], material=2,
                      uvs=[(1, 0), (0.25, 0), (0, 1)], normals=[(0, 0, -1)] * 3)
        result = geometry_proposal([a, b], [confirm("a:c0")])
        group, = result["cross_primitive_boundary_candidates"].values()
        self.assertTrue(group["material_difference"])
        self.assertEqual([m["vertex_indices"] for m in group["members"]], [[0, 1], [1, 0]])
        for region in result["regions"]:
            self.assertEqual(region["boundary"]["uv_split_contact_edges"], [[0, 1]])
            self.assertEqual(region["boundary"]["normal_split_contact_edges"], [[0, 1]])
            self.assertEqual(region["boundary"]["cross_primitive_boundary_group_ids"], ["b0"])


if __name__ == "__main__":
    unittest.main()

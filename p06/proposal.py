"""Build a source-indexed, non-executing retopology proposal from a reproduced P05 plan."""

import math
import os
from collections import Counter, defaultdict
from pathlib import Path
from uuid import uuid4

from p05.atlas import render
from p05.pipeline import checked, compute, output_directory, profile
from p05.seal import decode, encode, local, pin, read, require, sealed, sha
from p05.semantics import artist_plan
from . import accepted_p05_pin


PROFILE = {
    "id": "indexed-mask-boundary-proposal/v1",
    "coordinates": "glTF world / meters / Y up",
    "connectivity": "Source node, mesh, primitive and indexed triangle vertices",
    "guides": "Undirected mask boundary components and maximal degree-two chains",
    "density": "ARTIST_TARGET_REQUIRED",
    "retopology_backend": "UNSELECTED",
    "operation": "PROPOSE_ONLY",
}
PROPOSAL_LIMIT = 192 << 20
MAX_DEGENERATE_CONTACT_VISITS = 1_500_000


class _Work:
    def __init__(self, check):
        self.check = check
        self.remaining = 512
        self.degenerate_contacts = 0

    def step(self):
        self.remaining -= 1
        if self.remaining <= 0:
            self.check()
            self.remaining = 512


def _edge(a, b):
    return (a, b) if a < b else (b, a)


def _edges(tri):
    a, b, c = tri
    return _edge(a, b), _edge(b, c), _edge(c, a)


def _area(points, tri):
    a, b, c = (points[i] for i in tri)
    x, y, z = (b[i] - a[i] for i in range(3))
    u, v, w = (c[i] - a[i] for i in range(3))
    return 0.5 * math.hypot(y * w - z * v, z * u - x * w, x * v - y * u)


def _trace(start, neighbor, adjacency, used, work):
    chain = [start]
    previous, current = start, neighbor
    while _edge(previous, current) not in used:
        work.step()
        used.add(_edge(previous, current))
        chain.append(current)
        neighbors = adjacency[current]
        if current == start or len(neighbors) != 2:
            break
        previous, current = current, neighbors[1] if neighbors[0] == previous else neighbors[0]
    return chain


def _boundary_components(edges, work):
    adjacency = defaultdict(list)
    for a, b in edges:
        work.step()
        adjacency[a].append(b)
        adjacency[b].append(a)
    for neighbors in adjacency.values():
        work.step()
        neighbors.sort()
    seen, used = set(), set()
    components = []
    for start in sorted(adjacency):
        work.step()
        if start in seen:
            continue
        stack, vertices = [start], []
        seen.add(start)
        while stack:
            work.step()
            vertex = stack.pop()
            vertices.append(vertex)
            for neighbor in adjacency[vertex]:
                work.step()
                if neighbor not in seen:
                    seen.add(neighbor)
                    stack.append(neighbor)
        ends = sorted(v for v in vertices if len(adjacency[v]) == 1)
        branches = sorted(v for v in vertices if len(adjacency[v]) > 2)
        chains = []
        if not ends and not branches:
            kind = "CLOSED_LOOP"
            chains.append(_trace(start, adjacency[start][0], adjacency, used, work))
        else:
            kind = "BRANCHED" if branches else "OPEN_CHAIN"
            for terminal in sorted(ends + branches):
                for neighbor in adjacency[terminal]:
                    work.step()
                    if _edge(terminal, neighbor) not in used:
                        chains.append(_trace(terminal, neighbor, adjacency, used, work))
        components.append({"kind": kind, "chains": chains, "end_vertices": ends, "branch_vertices": branches})
    require(len(used) == len(edges), "BOUNDARY_COVERAGE")
    kinds = {c["kind"] for c in components}
    if not kinds:
        state = "NONE"
    elif "BRANCHED" in kinds:
        state = "BRANCHED"
    elif len(kinds) > 1:
        state = "MIXED"
    elif len(components) == 1:
        state = components[0]["kind"]
    else:
        state = "MULTIPLE_CLOSED_LOOPS" if "CLOSED_LOOP" in kinds else "MULTIPLE_OPEN_CHAINS"
    return state, components


def _attribute_context(parts, maps, work):
    contexts = {}
    for part in parts:
        pid = part["id"]
        record = maps["parts"][pid]
        context = {"uv": set(), "normal": set(), "cross": {}, "degenerates": defaultdict(list)}
        for group in record["duplicate_position_groups"]:
            for v in group["vertex_indices"]:
                work.step()
                if group["uv_split"]:
                    context["uv"].add(v)
                if group["normal_split"]:
                    context["normal"].add(v)
        for face in record["degenerate_face_indices"]:
            work.step()
            for v in set(part["triangles"][face]):
                context["degenerates"][v].append(face)
        contexts[pid] = context
    for gid, group in maps["cross_primitive_boundary_candidates"].items():
        for member in group["members"]:
            work.step()
            edge = _edge(*member["vertex_indices"])
            contexts[member["part"]]["cross"][edge] = (gid, group)
    return contexts


class _Mask:
    def __init__(self, part, source_region, attributes, work):
        self.part = part
        self.region = source_region
        self.attributes = attributes
        self.incidence = Counter()
        self.areas = {}
        for face in source_region["face_indices"]:
            work.step()
            tri = part["triangles"][face]
            self.incidence.update(_edges(tri))
            self.areas[face] = _area(part["positions"], tri)
        self.bad_vertices = set(source_region["nonmanifold_vertices"])
        self.bad_winding = set(map(tuple, source_region["winding_conflict_edges"]))
        self.duplicate_faces = set(source_region["duplicate_face_indices"])

    def measure(self, faces, work):
        selected_edges = Counter()
        vertices = set()
        surface_areas = []
        for face in faces:
            work.step()
            tri = self.part["triangles"][face]
            selected_edges.update(_edges(tri))
            vertices.update(tri)
            surface_areas.append(self.areas[face])
        opens, cuts, nonmanifold, winding = [], [], [], []
        uv_contacts, normal_contacts, coincident = [], [], set()
        ambiguous_coincidence = False
        for edge, n in sorted(selected_edges.items()):
            work.step()
            incident = self.incidence[edge]
            if edge in self.bad_winding:
                winding.append(list(edge))
            if incident > 2:
                nonmanifold.append(list(edge))
                continue
            if n != 1:
                continue
            a, b = edge
            (opens if incident == 1 else cuts).append(edge)
            uv = a in self.attributes["uv"] or b in self.attributes["uv"]
            normal = a in self.attributes["normal"] or b in self.attributes["normal"]
            cross = self.attributes["cross"].get(edge)
            if cross is not None:
                gid, group = cross
                coincident.add(gid)
                ambiguous_coincidence |= group["classification"] == "AMBIGUOUS"
                uv |= group["uv_disagreement"] is True
                normal |= group["normal_disagreement"] is True
            if uv:
                uv_contacts.append(list(edge))
            if normal:
                normal_contacts.append(list(edge))
        state, components = _boundary_components(opens + cuts, work)
        degenerates = set()
        for vertex in vertices:
            work.step()
            contacts = self.attributes["degenerates"].get(vertex, ())
            work.degenerate_contacts += len(contacts)
            require(work.degenerate_contacts <= MAX_DEGENERATE_CONTACT_VISITS, "DEGENERATE_CONTACT_LIMIT")
            degenerates.update(contacts)
        bad_vertices = sorted(self.bad_vertices.intersection(vertices))
        duplicate_faces = sorted(self.duplicate_faces.intersection(faces))
        uncertain = bool(nonmanifold or winding or bad_vertices or duplicate_faces or degenerates or ambiguous_coincidence)
        boundary = {
            "classification": state, "components": components,
            "source_open_edges": [list(e) for e in opens], "mask_interface_edges": [list(e) for e in cuts],
            "nonmanifold_edges": nonmanifold, "nonmanifold_vertices": bad_vertices,
            "winding_conflict_edges": winding, "duplicate_face_indices": duplicate_faces,
            "excluded_degenerate_contacts": sorted(degenerates),
            "uv_split_contact_edges": uv_contacts, "normal_split_contact_edges": normal_contacts,
            "cross_primitive_boundary_group_ids": sorted(coincident),
            "uncertain_topology_or_ownership": uncertain,
        }
        return math.fsum(surface_areas), boundary


def _guide(loops, protected, boundary):
    if not loops:
        return "NO_LOOP_REQUEST", "The artist recorded no loop requirement for this mask."
    if protected:
        return "PROTECTED_REFERENCE_ONLY", "The artist protected these faces. Keep their indexed boundary as reference."
    if boundary["uncertain_topology_or_ownership"]:
        return "HOLD_TOPOLOGY", "Review the listed source topology or coincident-boundary ambiguities before choosing a guide."
    state = boundary["classification"]
    if state == "NONE":
        return "ARTIST_GUIDE_REQUIRED", "This face mask has no boundary chain. Mark the desired feature path on its surface."
    if state == "CLOSED_LOOP":
        return "BOUNDARY_CANDIDATE", "One closed mask boundary is available. The artist must identify its anatomical role and desired flow."
    if state == "MULTIPLE_CLOSED_LOOPS":
        return "ARTIST_GUIDE_REQUIRED", "The mask has multiple closed contours. Mark which contour and surrounding rows should guide this feature."
    if state == "BRANCHED":
        return "ARTIST_GUIDE_REQUIRED", "The mask boundary branches. Choose the intended branches and endpoints."
    return "ARTIST_GUIDE_REQUIRED", "The mask includes open boundary chains. Identify endpoints and the desired continuation."


def _region_proposal(part, rid, source_region, attributes, decisions, work):
    mask = _Mask(part, source_region, attributes, work)
    faces = source_region["face_indices"]
    full_area, full_boundary = mask.measure(faces, work)
    confirmed, protected, asymmetric = set(), set(), set()
    areas, rejected = [], []
    for ordinal, decision in decisions:
        work.check()
        selected = faces if decision["faces"] == "all" else decision["faces"]
        scope = {"decision_index": ordinal, "label": decision["label"], "face_indices": selected}
        if decision["decision"] == "reject":
            rejected.append(scope)
            continue
        confirmed.update(selected)
        if decision["protect"]:
            protected.update(selected)
        if decision["intentional_asymmetry"]:
            asymmetric.update(selected)
        area, boundary = (full_area, full_boundary) if selected == faces else mask.measure(selected, work)
        status, reason = _guide(decision["loops"], decision["protect"], boundary)
        areas.append({**scope, "surface_area_m2": area, "protect": decision["protect"],
                      "intentional_asymmetry": decision["intentional_asymmetry"],
                      "requested_loops": decision["loops"], "guide_status": status, "reason": reason,
                      "boundary": boundary})
    return {
        "id": rid, "part": part["id"], "material": part["material"], "face_indices": faces,
        "source_attributes": {"texcoord_0_present": part["uvs"] is not None,
                              "normals_present": part["normals"] is not None},
        "surface_area_m2": full_area, "boundary": full_boundary,
        "confirmed_areas": areas, "rejected_labels": rejected,
        "unconfirmed_face_indices": [f for f in faces if f not in confirmed],
        "protected_face_indices": sorted(protected), "intentional_asymmetry_face_indices": sorted(asymmetric),
        "default": "PRESERVE_SOURCE",
    }


def _symmetry(semantic_plan, maps, analysis, work):
    approved, rejected = [], []
    axes = {a["axis"]: a for a in analysis["structure"]["symmetry"]}
    for entry in semantic_plan["symmetry"]:
        work.check()
        axis = entry["axis"]
        left, right = sorted(entry["regions"])
        row = {"axis": axis, "regions": [left, right]}
        if entry["decision"] == "reject":
            rejected.append(row)
            continue
        # P05 already admitted a unique, full, bidirectionally supported pair. Keep one
        # representative for each self-pair orbit and all left-to-right rows for distinct regions.
        pairs = []
        for source, destination, target in maps["symmetry"][axis]["regions"][left]["face_pairs"]:
            work.step()
            require(destination == right, "PAIR_SCOPE")
            if left != right or source <= target:
                pairs.append([source, target])
        approved.append({**row, "plane_offset_m": axes[axis]["plane_offset_m"],
                         "tolerance_m": axes[axis]["tolerance_m"], "face_pairs": pairs})
    return {"confirmed_pairs": approved, "rejected_pairs": rejected,
            "default": "PRESERVE_BOTH_SIDES", "mirroring_executed": False,
            "scope": "Source face pairs identify artist-reviewed correspondence. Each side retains its attributes."}


def _proposal_content(parts, analysis, maps, semantic_plan, pins, check):
    work = _Work(check)
    grouped = defaultdict(list)
    for ordinal, decision in enumerate(semantic_plan["regions"]):
        grouped[decision["region"]].append((ordinal, decision))
    attributes = _attribute_context(parts, maps, work)
    by_id = {part["id"]: part for part in parts}
    regions = []
    for rid, record in maps["regions"].items():
        check()
        pid = record["part"]
        regions.append(_region_proposal(by_id[pid], rid, record, attributes[pid], grouped[rid], work))
    source_parts = []
    for part in parts:
        check()
        pid = part["id"]
        diagnostics = maps["parts"][pid]
        source_parts.append({
            "id": pid, "node_index": part["node_index"], "mesh_index": part["mesh_index"],
            "primitive_index": part["primitive_index"], "material": part["material"],
            "material_source": "GLTF_DEFAULT" if part["material"] is None else "PRIMITIVE_ASSIGNMENT",
            "texcoord_0": "RETAIN_SOURCE_CORNERS" if part["uvs"] is not None else "ABSENT",
            "normals": "RETAIN_SOURCE_DIRECTIONS" if part["normals"] is not None else "ABSENT",
            "duplicate_position_groups": diagnostics["duplicate_position_groups"],
            "degenerate_face_indices": diagnostics["degenerate_face_indices"],
            "unreferenced_vertex_indices": diagnostics["unreferenced_vertex_indices"],
            "degenerate_only_vertex_indices": diagnostics["degenerate_only_vertex_indices"],
        })
    return {
        "schema": "retopo-plan/v1", "status": "PROPOSAL_REVIEW_REQUIRED", "profile": dict(PROFILE),
        "input_pins": pins, "snapshot": analysis["snapshot"], "defaults": semantic_plan["defaults"],
        "decision_origin": semantic_plan.get("decision_origin", "UNKNOWN"),
        "regions": regions, "parts": source_parts, "symmetry": _symmetry(semantic_plan, maps, analysis, work),
        "cross_primitive_boundary_candidates": maps["cross_primitive_boundary_candidates"],
        "measurement_scope": {
            "indices": "Faces and vertices are local to the stated source node, mesh and primitive instance.",
            "masks": "Area sums source triangle areas in world square metres. Overlapping faces can contribute separately.",
            "chains": "Each listed consecutive vertex pair is an indexed edge. A closed chain repeats its starting vertex. "
                      "Chains stop at endpoints and branches. Nonmanifold edges are recorded outside the chain graph.",
            "seams": "A split-contact edge touches a duplicated position with differing source attributes or an exact "
                     "coincident primitive boundary with differing endpoints. Separate indices and parts retain their identity.",
            "flow": "Contours describe the selected source triangles. Final eye, mouth, hand or joint flow requires artist guides.",
        },
        "execution_preconditions": ["Select a retopology backend, target density and verification tolerances.",
                                    "Resolve or explicitly protect uncertain mask boundaries and artist guides.",
                                    "Bind a separate owner approval to exact input and proposal digests before operating on a copy."],
        "authorizes_execution": False, "geometry_mutations": [], "exports": [], "retopology": "NOT_RUN",
        "deformation": "NOT_VERIFIED", "quality": "NOT_VERIFIED",
    }


def _manifest(directory, names):
    data = read(directory / "manifest.json", 32768)
    manifest = decode(data)
    require(isinstance(manifest, dict) and set(manifest) == {"schema", "files"}
            and manifest["schema"] == "semantic-artifacts/v1" and isinstance(manifest["files"], dict)
            and set(manifest["files"]) == set(names), "P05_MANIFEST")
    for digest in manifest["files"].values():
        pin(digest)
    return manifest["files"], sha(data)


def _publish(root, proposal, pins, recheck, check):
    raw = encode(proposal)
    require(len(raw) <= PROPOSAL_LIMIT, "PROPOSAL_LIMIT")
    manifest = encode({"schema": "retopo-proposal-artifacts/v1", "files": {"proposal.json": sha(raw)},
                       "snapshot_sha256": pins["snapshot_sha256"], "semantic_plan_sha256": pins["semantic_plan_sha256"]})
    check()
    target = local(root) / ("retopo-proposal-" + uuid4().hex)
    target.mkdir(mode=0o700)
    identity = target.stat()
    created = []
    try:
        for name, data in (("proposal.json", raw), ("manifest.json", manifest)):
            if name == "manifest.json":
                recheck()
            check()
            directory = local(target)
            require(os.path.samestat(identity, directory.stat()), "CHANGED_PROPOSAL_DIRECTORY")
            if name == "manifest.json":
                require(read(directory / "proposal.json", len(raw)) == raw, "CHANGED_PROPOSAL")
            path = directory / name
            with path.open("xb") as stream:
                created.append((path, os.fstat(stream.fileno())))
                stream.write(data)
            require(read(path, len(data)) == data, "PROPOSAL_WRITE")
        return target
    except (Exception, KeyboardInterrupt):
        for path, original in reversed(created):
            if path.exists() and os.path.samestat(original, local(path).stat()):
                path.unlink()
        if target.exists() and os.path.samestat(identity, local(target).stat()) and not any(target.iterdir()):
            target.rmdir()
        raise


def propose(run, original, reports, evidence_sha, out_root, analysis, analysis_sha, decisions, plan, plan_sha, *, check=None):
    """Reproduce both completed P05 artifacts and publish one new immutable proposal job."""
    p05_module = accepted_p05_pin()
    prof, profile_sha = profile()
    ck = checked(check, prof["limits"]["seconds"])
    ck()
    adir, pdir, decision_file = map(local, (analysis, plan, decisions))
    own_file = Path(__file__).resolve()
    out = output_directory(out_root, run, original, reports, (adir, pdir, decision_file, own_file.parent))
    afiles, amanifest = _manifest(adir, ("analysis.json", "maps.json", "atlas.html"))
    pfiles, pmanifest = _manifest(pdir, ("plan.json",))
    require(pin(analysis_sha) == afiles["analysis.json"] and pin(plan_sha) == pfiles["plan.json"], "P05_INPUT_PIN")
    original_plan = read(pdir / "plan.json", 8 << 20)
    require(sha(original_plan) == plan_sha, "SEMANTIC_PLAN_PIN")
    decisions_raw = read(decision_file, 4 << 20)
    proposal_module = sha(read(own_file, 1 << 20))
    data, snapshot, upstream = sealed(run, original, reports, evidence_sha)
    parts, actual, maps, ab, mb = compute(data, snapshot, upstream, prof, profile_sha, p05_module, ck)
    require(sha(ab) == analysis_sha and read(adir / "analysis.json", 64 << 20) == ab, "ANALYSIS_REPRODUCTION")
    require(sha(mb) == afiles["maps.json"] and read(adir / "maps.json", 192 << 20) == mb, "MAP_REPRODUCTION")
    del ab, mb
    atlas = render(parts, actual, maps, analysis_sha, prof, ck)
    require(sha(atlas) == afiles["atlas.html"] and read(adir / "atlas.html", 192 << 20) == atlas, "ATLAS_REPRODUCTION")
    del atlas
    expected = artist_plan(actual, maps, decode(decisions_raw), analysis_sha, prof, check=ck)
    expected["decisions_sha256"] = sha(decisions_raw)
    require(encode(expected) == original_plan, "SEMANTIC_PLAN_REPRODUCTION")
    pins = {"evidence_sha256": evidence_sha, "source_glb_sha256": snapshot["source_glb_sha256"],
            "receipt_sha256": snapshot["receipt_sha256"], "inspection_sha256": snapshot["inspection_sha256"],
            "diagnostic_sha256": snapshot["diagnostic_sha256"], "material_contract_sha256": snapshot["material_contract_sha256"],
            "snapshot_sha256": actual["snapshot_sha256"], "analysis_sha256": analysis_sha,
            "semantic_plan_sha256": plan_sha, "decisions_sha256": sha(decisions_raw), "maps_sha256": afiles["maps.json"],
            "atlas_sha256": afiles["atlas.html"], "analysis_manifest_sha256": amanifest,
            "semantic_plan_manifest_sha256": pmanifest, "p05_module_sha256": p05_module,
            "p05_profile_sha256": profile_sha, "proposal_module_sha256": proposal_module,
            "proposal_profile_sha256": sha(encode(PROFILE))}
    proposal = _proposal_content(parts, actual, maps, expected, pins, ck)

    def recheck():
        ck()
        require(sealed(run, original, reports, evidence_sha)[1] == snapshot and accepted_p05_pin() == p05_module
                and sha(read(own_file, 1 << 20)) == proposal_module
                and sha(read(decision_file, 4 << 20)) == pins["decisions_sha256"], "CHANGED_INPUT")
        for directory, digests, manifest_sha in ((adir, afiles, amanifest), (pdir, pfiles, pmanifest)):
            require(_manifest(directory, digests) == (digests, manifest_sha), "CHANGED_MANIFEST")
            for name, digest in digests.items():
                ck()
                limit = {"plan.json": 8 << 20, "analysis.json": 64 << 20}.get(name, 192 << 20)
                require(sha(read(directory / name, limit)) == digest, "CHANGED_INPUT")
    return _publish(out, proposal, pins, recheck, ck)

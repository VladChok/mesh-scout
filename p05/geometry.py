"""Deterministic, read-only measurements of indexed world-space triangle instances."""

import math
from collections import defaultdict
from dataclasses import dataclass
from itertools import product
from typing import Optional


MAX_PARTS = 512
MAX_VERTICES = 100_000
MAX_FACES = 150_000
MAX_REGIONS = 8192
MAX_PART_ID_LENGTH = 256
MAX_QUERY_POSITIONS = 64
RELATIVE_TOLERANCE = 1e-5
RELATIVE_DOUBLED_AREA_FLOOR = 1e-12
AXES = "XYZ"
NEIGHBORS = tuple(product((-1, 0, 1), repeat=3))


class _Work:
    """Poll across nested loops, including a single high-valence vertex or dense group."""

    def __init__(self, check):
        self.check = check
        self.left = 1024

    def step(self, amount=1):
        self.left -= amount
        if self.left <= 0:
            self.check()
            self.left = 1024


def _vectors(rows, width, name, work):
    result = []
    for row in rows:
        work.step()
        if not isinstance(row, (list, tuple)) or len(row) != width:
            raise ValueError(f"invalid {name} vector")
        if any(type(item) not in (int, float) for item in row):
            raise ValueError(f"non-numeric {name}")
        try:
            vector = tuple(map(float, row))
        except OverflowError as error:
            raise ValueError(f"out-of-range {name}") from error
        if not all(map(math.isfinite, vector)):
            raise ValueError(f"non-finite {name}")
        result.append(vector)
    return result


def _nondegenerate(a, b, c):
    ab = tuple(y - x for x, y in zip(a, b))
    ac = tuple(y - x for x, y in zip(a, c))
    bc = tuple(y - x for x, y in zip(b, c))
    scale = max(map(abs, ab + ac + bc))
    if not math.isfinite(scale):
        raise ValueError("world-coordinate range exceeds finite geometry arithmetic")
    if scale == 0:
        return False
    x, y, z = (value / scale for value in ab)
    u, v, w = (value / scale for value in ac)
    return math.hypot(y * w - z * v, z * u - x * w, x * v - y * u) > RELATIVE_DOUBLED_AREA_FLOOR


def _root(parents, vertex):
    while parents[vertex] != vertex:
        parents[vertex] = parents[parents[vertex]]
        vertex = parents[vertex]
    return vertex


def _connected_link(vertex, faces, triangles, work):
    """A manifold vertex has one connected fan, even when its incident edges are regular."""
    link = defaultdict(list)
    for face in faces:
        work.step()
        a, b, c = triangles[face]
        if vertex == a:
            u, v = b, c
        elif vertex == b:
            u, v = c, a
        else:
            u, v = a, b
        link[u].append(v)
        link[v].append(u)
    stack = [next(iter(link))]
    visited = set(stack)
    while stack:
        work.step()
        for neighbor in link[stack.pop()]:
            if neighbor not in visited:
                visited.add(neighbor)
                stack.append(neighbor)
    return len(visited) == len(link)


def _bounds(points, work):
    low = [math.inf] * 3
    high = [-math.inf] * 3
    for point in points:
        work.step()
        for axis in range(3):
            if point[axis] < low[axis]:
                low[axis] = point[axis]
            if point[axis] > high[axis]:
                high[axis] = point[axis]
    return {"min": low, "max": high} if low[0] != math.inf else None


def _split(values, indices, work):
    if values is None:
        return None
    first = values[indices[0]]
    for vertex in indices:
        work.step()
        if values[vertex] != first:
            return True
    return False


@dataclass
class _Part:
    id: str
    positions: list
    triangles: list
    uvs: Optional[list]
    normals: Optional[list]
    reflected: bool
    vertex_regions: list
    global_indices: list
    face_lookup: dict
    summary: dict
    maps: dict
    regions: dict
    region_maps: dict


def _region_map(part_id):
    return {
        "part": part_id,
        "vertex_indices": [],
        "face_indices": [],
        "boundary_edges": [],
        "nonmanifold_edges": [],
        "nonmanifold_vertices": [],
        "winding_conflict_edges": [],
        "duplicate_face_indices": [],
        "excluded_degenerate_face_indices": [],
        "cross_primitive_boundary_group_ids": [],
    }


def _analyze_part(raw, region_budget, work):
    pid = raw["id"]
    positions = _vectors(raw["positions"], 3, "POSITION", work)
    n = len(positions)
    attributes = {}
    for key, size in (("uvs", 2), ("normals", 3)):
        values = raw.get(key)
        if values is not None and (not isinstance(values, (list, tuple)) or len(values) != n):
            raise ValueError(f"{key} count differs from POSITION")
        attributes[key] = None if values is None else _vectors(values, size, key, work)
    uvs, normals = attributes["uvs"], attributes["normals"]
    material = raw.get("material")
    if material is not None and (type(material) is not int or material < 0):
        raise ValueError("material must be an index or None")
    reflected = raw.get("is_reflected", False)
    if type(reflected) is not bool:
        raise ValueError("invalid transform parity")

    # All graphs below use source indices, including when multiple indices have equal coordinates.
    parents = list(range(n))
    ranks = bytearray(n)
    referenced = bytearray(n)
    incidents = defaultdict(list)
    edges = {}
    lookup = {}
    duplicates = set()
    degenerate = []
    valid = []
    triangles = []
    for face, row in enumerate(raw["triangles"]):
        work.step()
        if (not isinstance(row, (list, tuple)) or len(row) != 3
                or any(type(i) is not int or not 0 <= i < n for i in row)):
            raise ValueError("invalid triangle source index")
        tri = tuple(row)
        triangles.append(tri)
        a, b, c = tri
        referenced[a] = referenced[b] = referenced[c] = 1
        if len(set(tri)) < 3 or not _nondegenerate(positions[a], positions[b], positions[c]):
            degenerate.append(face)
            continue
        valid.append(face)
        key = tuple(sorted(tri))
        previous = lookup.get(key)
        if previous is None:
            lookup[key] = face
        else:
            if previous >= 0:
                duplicates.add(previous)
            duplicates.add(face)
            lookup[key] = -1
        for u, v in ((a, b), (b, c), (c, a)):
            incidents[u].append(face)
            ru, rv = _root(parents, u), _root(parents, v)
            if ru != rv:
                if ranks[ru] < ranks[rv]:
                    ru, rv = rv, ru
                parents[rv] = ru
                if ranks[ru] == ranks[rv]:
                    ranks[ru] += 1
            edge_key = (u, v) if u < v else (v, u)
            edge = edges.setdefault(edge_key, [0, 0])
            edge[0] += 1
            edge[1] += 1 if u < v else -1

    by_root = {}
    vertex_regions = [None] * n
    region_maps = {}
    unused = []
    invalid_only = []
    nonunit_normals = []
    positions_in_part = defaultdict(list)
    for vertex, point in enumerate(positions):
        work.step()
        if vertex not in incidents:
            (invalid_only if referenced[vertex] else unused).append(vertex)
            continue
        root = _root(parents, vertex)
        if root not in by_root:
            if len(by_root) >= region_budget:
                raise ValueError("geometry exceeds the indexed region budget")
            rid = f"{pid}:c{len(by_root)}"
            by_root[root] = rid
            region_maps[rid] = _region_map(pid)
        rid = by_root[root]
        vertex_regions[vertex] = rid
        region_maps[rid]["vertex_indices"].append(vertex)
        positions_in_part[point].append(vertex)
        if normals is not None and abs(math.hypot(*normals[vertex]) - 1.0) > 1e-4:
            nonunit_normals.append(vertex)

    for face in valid:
        work.step()
        region = region_maps[vertex_regions[triangles[face][0]]]
        region["face_indices"].append(face)
        if face in duplicates:
            region["duplicate_face_indices"].append(face)
    for face in degenerate:
        work.step()
        for rid in {vertex_regions[v] for v in triangles[face]}:
            if rid is not None:
                region_maps[rid]["excluded_degenerate_face_indices"].append(face)

    boundary_degree = defaultdict(int)
    bad_vertices = set()
    for (u, v), (count, orientation) in sorted(edges.items()):
        work.step()
        region = region_maps[vertex_regions[u]]
        if count == 1:
            region["boundary_edges"].append([u, v])
            boundary_degree[u] += 1
            boundary_degree[v] += 1
        elif count > 2:
            region["nonmanifold_edges"].append([u, v])
            bad_vertices.update((u, v))
        elif orientation != 0:
            region["winding_conflict_edges"].append([u, v])
    for vertex, rid in enumerate(vertex_regions):
        work.step()
        if rid is None:
            continue
        bad = vertex in bad_vertices or boundary_degree[vertex] not in (0, 2)
        if not bad and len(incidents[vertex]) > 1:
            bad = not _connected_link(vertex, incidents[vertex], triangles, work)
        if bad:
            region_maps[rid]["nonmanifold_vertices"].append(vertex)

    split_groups = []
    for vertices in positions_in_part.values():
        work.step()
        if len(vertices) > 1:
            split_groups.append({
                "vertex_indices": vertices,
                "uv_split": _split(uvs, vertices, work),
                "normal_split": _split(normals, vertices, work),
            })
    regions = {}
    for rid, members in region_maps.items():
        work.step()
        topology = {k: len(members[k]) for k in (
            "boundary_edges", "nonmanifold_edges", "nonmanifold_vertices", "winding_conflict_edges",
            "duplicate_face_indices", "excluded_degenerate_face_indices",
        )}
        regions[rid] = {
            "id": rid, "part": pid, "material": material,
            "method": "INDEXED_VERTEX_CONNECTED_COMPONENT",
            "semantic_label": "UNKNOWN",
            "semantic_confidence": "UNCALIBRATED_NO_ANATOMICAL_EVIDENCE",
            "vertex_count": len(members["vertex_indices"]),
            "face_count": len(members["face_indices"]),
            "bounds_m": _bounds((positions[i] for i in members["vertex_indices"]), work),
            "topology": topology, "symmetry": {},
        }
    source_indices = {}
    for field in ("node_index", "mesh_index", "primitive_index"):
        if field in raw:
            value = raw[field]
            if type(value) is not int or value < 0:
                raise ValueError(f"invalid source {field}")
            source_indices[field] = value
    part_summary = {
        "id": pid, **source_indices, "material": material,
        "material_source": "GLTF_DEFAULT" if material is None else "GLTF_PRIMITIVE_MATERIAL_INDEX",
        "source_vertex_count": n, "source_face_count": len(triangles),
        "surface_vertex_count": len(incidents), "surface_face_count": len(valid),
        "unreferenced_vertex_count": len(unused), "degenerate_face_count": len(degenerate),
        "duplicate_position_group_count": len(split_groups),
        "uv_split_candidate_groups": sum(row["uv_split"] is True for row in split_groups),
        "normal_split_candidate_groups": sum(row["normal_split"] is True for row in split_groups),
        "texcoord_0": "PRESENT" if uvs is not None else "ABSENT",
        "normal": "PRESENT" if normals is not None else "ABSENT",
        "region_ids": list(regions), "symmetry": {},
    }
    part_map = {
        "degenerate_face_indices": degenerate, "degenerate_only_vertex_indices": invalid_only,
        "unreferenced_vertex_indices": unused, "nonunit_normal_vertices": nonunit_normals,
        "duplicate_position_groups": split_groups,
        "cross_primitive_boundary_group_ids": [],
    }
    return _Part(pid, positions, triangles, uvs, normals, reflected, vertex_regions, [-1] * n, lookup,
                 part_summary, part_map, regions, region_maps)


def _boundary_attributes(occurrences, field, work):
    """Compare oriented endpoint values when at least two distinct parts supply an attribute."""
    first = None
    available_parts = set()
    disagreement = False
    for part, _, u, v in occurrences:
        work.step()
        values = getattr(part, field)
        if values is not None:
            available_parts.add(part.id)
            signature = (values[u], values[v])
            if first is None:
                first = signature
            elif signature != first:
                disagreement = True
    return (disagreement if len(available_parts) >= 2 else None), len(available_parts)


def _boundary_candidates(parts, work):
    # Keep one list per exact edge. Coincident instances do not create pairwise comparisons
    # or a shared topological edge, even when hundreds of instances overlap.
    by_edge = defaultdict(list)
    if len(parts) > 1:
        for part in parts:
            for rid, region in part.region_maps.items():
                for u, v in region["boundary_edges"]:
                    work.step()
                    if part.positions[u] > part.positions[v]:
                        u, v = v, u
                    by_edge[part.positions[u], part.positions[v]].append((part, rid, u, v))
    candidates = {}
    counts = {"groups": 0, "ambiguous_groups": 0, "material_difference_groups": 0,
              "uv_disagreement_groups": 0, "normal_disagreement_groups": 0}
    for occurrences in by_edge.values():
        work.step()
        if len(occurrences) < 2:
            continue
        member_parts = {}
        member_regions = {}
        materials = set()
        for part, rid, _, _ in occurrences:
            work.step()
            member_parts[part.id] = part
            member_regions[rid] = part.region_maps[rid]
            materials.add(part.summary["material"])
        if len(member_parts) < 2:
            continue
        group_id = f"b{len(candidates)}"
        for part in member_parts.values():
            part.maps["cross_primitive_boundary_group_ids"].append(group_id)
        for region in member_regions.values():
            work.step()
            region["cross_primitive_boundary_group_ids"].append(group_id)
        members = []
        for part, rid, u, v in occurrences:
            work.step()
            members.append({"part": part.id, "region": rid, "vertex_indices": [u, v],
                            "material": part.summary["material"]})
        uv_difference, uv_parts = _boundary_attributes(occurrences, "uvs", work)
        normal_difference, normal_parts = _boundary_attributes(occurrences, "normals", work)
        ambiguous = len(members) > 2
        candidates[group_id] = {
            "classification": "AMBIGUOUS" if ambiguous else "CANDIDATE",
            "members": members, "material_difference": len(materials) > 1,
            "uv_disagreement": uv_difference, "normal_disagreement": normal_difference,
            "parts_with_uv": uv_parts, "parts_with_normals": normal_parts,
        }
        counts["groups"] += 1
        counts["ambiguous_groups"] += ambiguous
        counts["material_difference_groups"] += len(materials) > 1
        counts["uv_disagreement_groups"] += uv_difference is True
        counts["normal_disagreement_groups"] += normal_difference is True
    return counts, candidates


MISSING_POSITION = -1
AMBIGUOUS_POSITION = -2
DENSE_WINDOW = -3


class PositionLookup:
    """Bounded lookup over distinct bbox-local xyz positions in stable row order."""

    def __init__(self, points, tolerance_m, tick=lambda amount=1: None):
        if not math.isfinite(tolerance_m) or tolerance_m <= 0:
            raise ValueError("invalid position lookup tolerance")
        self.points = points
        self.tolerance_m = tolerance_m
        self.tick = tick
        self.bins = defaultdict(list)
        for index, point in enumerate(points):
            tick(1)
            self.bins[self._cell(point)].append(index)

    def _cell(self, point):
        return tuple(math.floor(x / self.tolerance_m) for x in point)

    def probe(self, target):
        """Return (unique row, residual) or (negative diagnostic constant, None)."""
        self.tick(1)
        x, y, z = self._cell(target)
        candidates = []
        size = 0
        for dx, dy, dz in NEIGHBORS:
            bucket = self.bins.get((x + dx, y + dy, z + dz))
            if bucket:
                size += len(bucket)
                if size > MAX_QUERY_POSITIONS:
                    return DENSE_WINDOW, None
                candidates.append(bucket)
        if size:
            self.tick(size)
        found = MISSING_POSITION
        residual = None
        for bucket in candidates:
            for group in bucket:
                distance = math.dist(target, self.points[group])
                if distance <= self.tolerance_m:
                    if found >= 0:
                        return AMBIGUOUS_POSITION, None
                    found, residual = group, distance
        return found, residual


class _Grid:
    def __init__(self, parts, work):
        self.locations = []
        self.vertex_groups = []
        self.counts = []
        self.first_vertices = []
        group_index = {}
        world_positions = []
        for part in parts:
            for index, rid in enumerate(part.vertex_regions):
                work.step()
                if rid is None:
                    continue
                gid = len(self.locations)
                self.locations.append((part, index, rid))
                part.global_indices[index] = gid
                point = part.positions[index]
                group = group_index.get(point)
                if group is None:
                    group = len(self.counts)
                    group_index[point] = group
                    self.counts.append(0)
                    self.first_vertices.append(gid)
                    world_positions.append(point)
                self.counts[group] += 1
                self.vertex_groups.append(group)
        self.bounds = _bounds(world_positions, work)
        self.local = []
        self.lookup = None
        self.tol = None
        self.extents = None
        if self.bounds is None:
            return
        low, high = self.bounds["min"], self.bounds["max"]
        self.extents = [high[i] - low[i] for i in range(3)]
        self.tol = math.hypot(*self.extents) * RELATIVE_TOLERANCE
        if not math.isfinite(self.tol) or self.tol <= 0:
            raise ValueError("surface bounds exceed finite symmetry arithmetic")
        for point in world_positions:
            work.step()
            local = tuple(value - lo for value, lo in zip(point, low))
            self.local.append(local)
        self.lookup = PositionLookup(self.local, self.tol, work.step)

    def reflect(self, axis, work):
        """Only single occurrences with a unique reciprocal target get a vertex mapping."""
        proposed, residuals, sides = [], [], []
        for point in self.local:
            work.step()
            target = list(point)
            target[axis] = self.extents[axis] - point[axis]
            displacement = point[axis] - target[axis]
            sides.append(0 if abs(displacement) <= self.tol else (1 if displacement > 0 else -1))
            candidate, residual = self.lookup.probe(target)
            proposed.append(candidate)
            residuals.append(residual)
        mapping = []
        for source, candidate in enumerate(proposed):
            work.step()
            if candidate >= 0:
                if (self.counts[source] != 1 or self.counts[candidate] != 1
                        or proposed[candidate] != source):
                    candidate = DENSE_WINDOW if proposed[candidate] == DENSE_WINDOW else AMBIGUOUS_POSITION
                elif source != candidate and (sides[source] == 0 or sides[source] != -sides[candidate]):
                    candidate = AMBIGUOUS_POSITION
            mapping.append(self.first_vertices[candidate] if candidate >= 0 else candidate)
        return mapping, residuals, sides


def _face_partner(part, face, grid, mapping):
    tri = part.triangles[face]
    if part.face_lookup[tuple(sorted(tri))] < 0:
        return None
    targets = []
    for index in tri:
        target = mapping[grid.vertex_groups[part.global_indices[index]]]
        if target < 0:
            return None
        targets.append(grid.locations[target])
    target_part, _, target_rid = targets[0]
    if any(t[2] != target_rid for t in targets[1:]):
        return None
    ordered = tuple(t[1] for t in targets)
    target_face = target_part.face_lookup.get(tuple(sorted(ordered)), -1)
    if target_face < 0:
        return None
    actual = target_part.triangles[target_face]
    same_order = ordered in (actual, (actual[1], actual[2], actual[0]), (actual[2], actual[0], actual[1]))
    winding_disagrees = same_order != (part.reflected != target_part.reflected)
    return target_part, target_rid, target_face, winding_disagrees


def _axis_region(part, rid, grid, mapping, residuals, sides, work):
    members = part.region_maps[rid]
    detail = {k: [] for k in (
        "vertex_pairs", "vertex_pair_residuals_m", "center_plane_vertices", "center_self_vertices",
        "ambiguous_vertices", "unmatched_vertices", "dense_vertices", "face_pairs",
        "unverified_faces", "winding_disagreement_faces", "material_difference_faces",
    )}
    face_partners = set()
    for index in members["vertex_indices"]:
        work.step()
        gid = part.global_indices[index]
        group = grid.vertex_groups[gid]
        target = mapping[group]
        if sides[group] == 0:
            detail["center_plane_vertices"].append(index)
        if target == MISSING_POSITION:
            detail["unmatched_vertices"].append(index)
        elif target in (AMBIGUOUS_POSITION, DENSE_WINDOW):
            detail["ambiguous_vertices"].append(index)
            if target == DENSE_WINDOW:
                detail["dense_vertices"].append(index)
        elif target == gid:
            detail["center_self_vertices"].append(index)
        else:
            _, other_index, other_rid = grid.locations[target]
            detail["vertex_pairs"].append([index, other_rid, other_index])
            detail["vertex_pair_residuals_m"].append(residuals[group])
    for face in members["face_indices"]:
        work.step()
        pair = _face_partner(part, face, grid, mapping)
        if pair is None:
            detail["unverified_faces"].append(face)
            continue
        target_part, target_rid, target_face, disputed = pair
        face_partners.add(target_rid)
        detail["face_pairs"].append([face, target_rid, target_face])
        if disputed and any(sides[grid.vertex_groups[part.global_indices[v]]] for v in part.triangles[face]):
            detail["winding_disagreement_faces"].append(face)
        if target_part.summary["material"] != part.summary["material"]:
            detail["material_difference_faces"].append(face)

    topology = part.regions[rid]["topology"]
    risky = any(topology[key] for key in (
        "nonmanifold_vertices", "duplicate_face_indices", "excluded_degenerate_face_indices",
        "winding_conflict_edges",
    ))
    if risky or detail["ambiguous_vertices"] or len(face_partners) > 1:
        state = "AMBIGUOUS"
    elif len(detail["center_self_vertices"]) == len(members["vertex_indices"]):
        state = "CENTER_PLANE_ONLY"
    elif not detail["vertex_pairs"]:
        state = "UNMATCHED"
    elif detail["unmatched_vertices"]:
        state = "PARTIAL"
    elif detail["unverified_faces"]:
        state = "TRIANGLE_MISMATCH"
    else:
        state = "PAIRED_TRIANGLE_CANDIDATE"
    row = {
        "classification": state, "partner_regions": sorted(face_partners),
        "paired_vertices": len(detail["vertex_pairs"]), "paired_faces": len(detail["face_pairs"]),
        "unmatched_vertices": len(detail["unmatched_vertices"]),
        "ambiguous_vertices": len(detail["ambiguous_vertices"]),
        "center_plane_vertices": len(detail["center_plane_vertices"]),
        "center_self_vertices": len(detail["center_self_vertices"]),
        "dense_vertices": len(detail["dense_vertices"]),
        "unverified_faces": len(detail["unverified_faces"]),
        "winding_disagreement_faces": len(detail["winding_disagreement_faces"]),
        "material_difference_faces": len(detail["material_difference_faces"]),
    }
    return row, detail


def _scope_state(states, has_excluded):
    kinds = set(states)
    if not kinds:
        return "NO_SURFACE"
    if len(kinds) == 1 and not has_excluded:
        return next(iter(kinds))
    if "AMBIGUOUS" in kinds or has_excluded:
        return "AMBIGUOUS"
    return "PARTIAL"


def _axis_analysis(parts, grid, axis_index, work):
    axis = AXES[axis_index]
    mapping, residuals, sides = grid.reflect(axis_index, work)
    region_rows, details = {}, {}
    sums = dict.fromkeys((
        "paired_vertices", "paired_faces", "unmatched_vertices", "ambiguous_vertices",
        "center_plane_vertices", "center_self_vertices", "dense_vertices", "unverified_faces",
        "winding_disagreement_faces", "material_difference_faces",
    ), 0)
    max_residual, normalized_squares = 0.0, 0.0
    for part in parts:
        for rid, region in part.regions.items():
            row, detail = _axis_region(part, rid, grid, mapping, residuals, sides, work)
            region["symmetry"][axis] = region_rows[rid] = row
            details[rid] = detail
            for key, value in row.items():
                if type(value) is int:
                    sums[key] += value
            for distance in detail["vertex_pair_residuals_m"]:
                work.step()
                max_residual = max(max_residual, distance)
                normalized_squares += (distance / grid.tol) ** 2

    pairs = []
    for rid, row in region_rows.items():
        work.step()
        if row["classification"] != "PAIRED_TRIANGLE_CANDIDATE":
            continue
        partner = row["partner_regions"][0]
        other = region_rows[partner]
        if other["classification"] != "PAIRED_TRIANGLE_CANDIDATE" or other["partner_regions"] != [rid]:
            row["classification"] = "PARTIAL"
        elif rid <= partner:
            pairs.append([rid, partner])
    for part in parts:
        work.step()
        states = {rid: region_rows[rid]["classification"] for rid in part.regions}
        part.summary["symmetry"][axis] = {
            "classification": _scope_state(states.values(), bool(part.maps["degenerate_face_indices"])),
            "unmatched_regions": [rid for rid, state in states.items() if state in ("UNMATCHED", "PARTIAL")],
            "uncertain_regions": [rid for rid, state in states.items() if state in ("AMBIGUOUS", "TRIANGLE_MISMATCH")],
        }
    count = sums["paired_vertices"]
    plane = None if grid.bounds is None else grid.bounds["min"][axis_index] + grid.extents[axis_index] * 0.5
    return {
        "axis": axis, "plane_offset_m": plane, "tolerance_m": grid.tol,
        "classification": _scope_state((r["classification"] for r in region_rows.values()),
                                       any(p.maps["degenerate_face_indices"] for p in parts)),
        "region_pairs": sorted(pairs), "counts": dict(sums),
        "residuals_m": {"count": count, "max": max_residual if count else None,
                        "rms": grid.tol * math.sqrt(normalized_squares / count) if count else None},
    }, {"regions": details}


def analyze_geometry(parts, *, check=lambda: None):
    """Return JSON-compatible summary and source-index maps for one sealed geometry snapshot.

    Coordinates are in glTF world metres. The first occurrence index is the source face/vertex
    index within the indicated primitive. The callback may raise to cancel or enforce a deadline.
    """
    check()
    if not isinstance(parts, (list, tuple)) or len(parts) > MAX_PARTS:
        raise ValueError("geometry exceeds the part budget or has invalid parts")
    ids = set()
    vertex_count = face_count = 0
    for raw in parts:
        if (not isinstance(raw, dict) or not isinstance(raw.get("id"), str)
                or not 0 < len(raw["id"]) <= MAX_PART_ID_LENGTH or raw["id"] in ids):
            raise ValueError("invalid or duplicate part id")
        ids.add(raw["id"])
        if any(not isinstance(raw.get(k), (list, tuple)) for k in ("positions", "triangles")):
            raise ValueError("invalid indexed triangle geometry")
        vertex_count += len(raw["positions"])
        face_count += len(raw["triangles"])
    if vertex_count > MAX_VERTICES or face_count > MAX_FACES:
        raise ValueError("geometry exceeds the expanded vertex or triangle budget")
    work = _Work(check)
    prepared = []
    region_budget = MAX_REGIONS
    for raw in sorted(parts, key=lambda value: value["id"]):
        check()
        part = _analyze_part(raw, region_budget, work)
        prepared.append(part)
        region_budget -= len(part.regions)
    boundary_counts, boundary_candidates = _boundary_candidates(prepared, work)
    grid = _Grid(prepared, work)
    symmetry, symmetry_maps = [], {}
    for index, axis in enumerate(AXES):
        check()
        row, detail = _axis_analysis(prepared, grid, index, work)
        symmetry.append(row)
        symmetry_maps[axis] = detail
    summary = {
        "coordinate_space": "GLTF_WORLD_METRES", "bounds_m": grid.bounds,
        "position_counts": {"surface_vertex_occurrences": len(grid.locations),
                            "distinct_world_positions": len(grid.counts),
                            "repeated_world_positions": sum(n > 1 for n in grid.counts)},
        "parts": [part.summary for part in prepared],
        "regions": [row for part in prepared for row in part.regions.values()],
        "symmetry": symmetry,
        "cross_primitive_boundary_candidates": boundary_counts,
        "limits": {
            "max_parts": MAX_PARTS, "max_expanded_vertices": MAX_VERTICES, "max_triangles": MAX_FACES,
            "max_regions": MAX_REGIONS, "max_part_id_length": MAX_PART_ID_LENGTH,
            "max_query_positions": MAX_QUERY_POSITIONS,
            "reflection_tolerance_fraction_of_bbox_diagonal": RELATIVE_TOLERANCE,
            "relative_doubled_area_floor": RELATIVE_DOUBLED_AREA_FLOOR,
        },
        "measurement_scope": {
            "topology": "Components use shared source vertex indices of valid triangles within an instance. "
                        "Degeneracy is measured against the square of the largest edge component. "
                        "Self-intersection is unverified. Degenerate and unused data are listed separately.",
            "regions": "Component IDs follow lowest source vertex index. Anatomical labels and artist intent are UNKNOWN.",
            "symmetry": "Only world X/Y/Z planes at the surface-bounds midpoint are tested. Off-axis planes, pose, "
                        "different triangulations and asymmetric extents can hide symmetry. Center-only data "
                        "supply no bilateral evidence. Distinct part occurrences compete for matches.",
            "correspondence": "Region pairs require complete reciprocal vertex and indexed-triangle support. "
                              "Residuals cover directed off-plane vertex pairs. Center slab half-width is "
                              "half the reflection tolerance. Dense or nonunique candidates remain uncertain.",
            "attributes": "A geometric pair can differ in UVs, materials, normals or winding. UV/normal split "
                          "candidates compare exact attributes at equal positions within one part. Overlap "
                          "or a detached touching piece can give the same observation.",
            "materials": "Material assignments are primitive-local. Exact coincident open edges across instances "
                         "are boundary candidates only. Members retain source indices and material IDs. "
                         "Disagreements compare aligned supplied endpoint values. Physical adjacency, material "
                         "appearance and texture contents are unverified.",
            "normals": "Normal measurements use supplied world-space vertex normals. Smoothing and tangent "
                       "space are unverified.",
            "skin": "Skin, weights, rig behavior and deformation are NOT_VERIFIED.",
        },
    }
    maps = {
        "parts": {part.id: part.maps for part in prepared},
        "regions": {rid: row for part in prepared for rid, row in part.region_maps.items()},
        "symmetry": symmetry_maps,
        "cross_primitive_boundary_candidates": boundary_candidates,
    }
    check()
    return summary, maps

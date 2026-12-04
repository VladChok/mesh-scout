"""Reconstruct exact seam pairs outside an existing defect on one Maya mesh."""
from collections import defaultdict
import math

from mesh_scout_clean_topology import MAX_CORNERS, MAX_VERTICES, edges, metrics
from mesh_scout_geometry_repair import _direction, _finite_vector


def _bad_edge(rows):
    return len(rows) > 2 or (len(rows) == 2 and rows[0][1:] != rows[1][1:][::-1])


def _union_map(size, pairs, points, protected):
    parent = list(range(size))

    def find(v):
        while v != parent[v]:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    count = 0
    for a, b, c, d in pairs:
        if points[a] in protected or points[b] in protected:
            continue
        for v, w in ((a, d), (b, c)):
            left, right = find(v), find(w)
            parent[max(left, right)] = min(left, right)
        count += 1
    return [find(i) for i in range(size)], count


def _invalid_positions(faces, final_edges, old_defects, merged, points):
    adjacency = defaultdict(lambda: defaultdict(set))
    incident = defaultdict(set)
    invalid = set()
    for face, vertices in enumerate(faces):
        for v in set(vertices).intersection(merged):
            incident[v].add(face)

    for edge, rows in final_edges.items():
        touched = merged.intersection(edge)
        if _bad_edge(rows):
            if tuple(sorted((face, points[a], points[b]) for face, a, b in rows)) not in old_defects:
                if not touched:
                    raise ValueError('LOCAL_EDGE_UNATTRIBUTED_DEFECT')
                invalid.update(points[v] for v in touched)
        elif len(rows) == 2:
            a, b = rows[0][0], rows[1][0]
            for v in touched:
                adjacency[v][a].add(b)
                adjacency[v][b].add(a)

    for v, fan in incident.items():
        queue = [next(iter(fan))]
        seen = set(queue)
        for face in queue:
            additions = adjacency[v][face] - seen
            seen.update(additions)
            queue.extend(additions)
        if seen != fan:
            invalid.add(points[v])
    return invalid


def validate_corner_data(state):
    """Require complete, finite face-corner data before building a Maya copy."""
    widths = list(map(len, state['faces']))
    count = sum(widths)
    if len(state['normals']) != count or len(state['normal_locks']) != count:
        raise ValueError('LOCAL_OPEN_CORNER_DATA_REQUIRED')
    for table in state['uvs'].values():
        u, v, ids = table['u'], table['v'], table['ids']
        if not u and not v and not ids and table['counts'] == [0] * len(widths):
            continue
        if (table['counts'] != widths or len(ids) != count or len(u) != len(v)
                or any(type(i) is not int or not 0 <= i < len(u) for i in ids)
                or any(not _finite_vector(value, 2) for value in zip(u, v))):
            raise ValueError('LOCAL_OPEN_COMPLETE_UV_REQUIRED')
    for normal in state['normals']:
        if not _finite_vector(normal, 3) or not math.hypot(*normal):
            raise ValueError('LOCAL_OPEN_CORNER_NORMAL_REQUIRED')


def _face_components(edge_map, face_count):
    parent = list(range(face_count))

    def find(face):
        while face != parent[face]:
            parent[face] = parent[parent[face]]
            face = parent[face]
        return face

    for uses in edge_map.values():
        if len(uses) == 2 and not _bad_edge(uses):
            a, b = (find(row[0]) for row in uses)
            parent[max(a, b)] = min(a, b)
    return [find(face) for face in range(face_count)]


def _boundary_conflicts(before, after, mapping, joined):
    """Verify that each boundary has exactly its planned incident faces."""
    conflicts = set()
    for positions, uses in before.items():
        mapped = [(face, mapping[a], mapping[b]) for face, a, b in uses]
        groups = (mapped,) if positions in joined else ([row] for row in mapped)
        for group in groups:
            _, a, b = group[0]
            if after.get(tuple(sorted((a, b)))) != group:
                conflicts.update(positions)
    return conflicts


def _audit_plan(points, faces, pairs, protected, old_defects, boundary):
    mapping, count = _union_map(len(points), pairs, points, protected)
    repaired = [[mapping[v] for v in face] for face in faces]
    final = edges(repaired)
    merged = {v for i, v in enumerate(mapping) if v != i}
    invalid = _invalid_positions(repaired, final, old_defects, merged, points)
    if boundary is not None:
        joined = {tuple(sorted((points[a], points[b]))) for a, b, _, _ in pairs
                  if points[a] not in protected and points[b] not in protected}
        invalid.update(_boundary_conflicts(boundary, final, mapping, joined))
    return mapping, final, repaired, count, invalid


def _accommodate_cross_groups(groups, indexed, points, protected, audit):
    """Keep verified indexed welds fixed and reject competing groups atomically."""
    indexed_positions = {points[v] for pair in indexed for v in pair}
    unavailable = protected | indexed_positions
    candidates = []
    for group in groups:
        touched = {points[v] for pair in group for v in pair}
        if not touched.intersection(unavailable):
            candidates.append((touched, group))
    for _ in range(20):
        if not candidates:
            break
        cross = [pair for _, group in candidates for pair in group]
        proposed = audit(indexed + cross, protected)
        invalid = proposed[-1]
        if not invalid:
            return proposed, len(cross)
        remaining = [(touched, group) for touched, group in candidates if not touched.intersection(invalid)]
        if len(remaining) == len(candidates):
            break
        candidates = remaining
    return None, 0


def preview_local(points, faces, materials, uv, *, protect_opposing=False, topology_witness=False,
                  cross_plan=None, include_indexed=True):
    """Exact matches only. Retain original face coverage and every known defect."""
    if (not points or not faces or len(points) > MAX_VERTICES or len(faces) * 3 > MAX_CORNERS or
            len(materials) != len(faces) or any(not material for material in materials)):
        raise ValueError('LOCAL_MESH_PROFILE_HOLD')
    points = [tuple(point) for point in points]
    if any(not _finite_vector(point, 3) for point in points):
        raise ValueError('LOCAL_NONFINITE_POSITION')
    seen = set()
    duplicate_positions = set()
    directions = []
    for face in faces:
        if len(face) != 3 or any(type(v) is not int or not 0 <= v < len(points) for v in face):
            raise ValueError('LOCAL_TRIANGULAR_PROFILE_HOLD')
        coordinates = tuple(sorted(points[v] for v in face))
        direction = _direction(points, face)
        if direction is None or len(set(coordinates)) != 3:
            raise ValueError('LOCAL_DEGENERATE_FACE')
        if coordinates in seen:
            duplicate_positions.update(coordinates)
        seen.add(coordinates)
        directions.append(direction)

    original = edges(faces)
    boundary = defaultdict(list)
    old_defects = set()
    protected = duplicate_positions.copy()
    for (a, b), rows in original.items():
        if _bad_edge(rows):
            old_defects.add(tuple(sorted((face, points[v], points[w]) for face, v, w in rows)))
            for face, _, _ in rows:
                protected.update(points[v] for v in faces[face])
        elif len(rows) == 1:
            boundary[tuple(sorted((points[a], points[b])))].append(rows[0])
    unmatched = [rows[0] for rows in boundary.values() if len(rows) == 1]
    if not old_defects and not duplicate_positions and not protect_opposing and not topology_witness:
        raise ValueError('LOCAL_EXISTING_DEFECT_REQUIRED')
    if protect_opposing and unmatched:
        raise ValueError('LOCAL_UNMATCHED_OPEN_BOUNDARY')
    if topology_witness:
        # Use the original indexed graph. A proposed weld cannot supply evidence for another weld.
        groups = _face_components(original, len(faces))
    else:
        vertex_groups = defaultdict(set)
        for face, material in zip(faces, materials):
            for v in face:
                vertex_groups[v].add(material)
    pairs = []
    cross_rows = []
    opposing_edges = 0
    held_disconnected = 0
    for coordinates, rows in boundary.items():
        if len(rows) == 1:
            continue
        if len(rows) == 2:
            (i, a, b), (j, c, d) = rows
            if i != j and points[a] == points[d] and points[b] == points[c]:
                compatible = (groups[i] == groups[j] if topology_witness else
                              materials[i] == materials[j] and vertex_groups[a] == vertex_groups[d]
                              and vertex_groups[b] == vertex_groups[c])
                if not compatible:
                    if topology_witness:
                        held_disconnected += 1
                        if cross_plan is not None and sum(x * y for x, y in zip(directions[i], directions[j])) > -.999999:
                            cross_rows.append((groups[i], groups[j], rows[0], rows[1]))
                    else:
                        protected.update(coordinates)
                    continue
                if sum(x * y for x, y in zip(directions[i], directions[j])) > -.999999:
                    pairs.append((a, b, c, d))
                    continue
                if protect_opposing:
                    protected.update(points[v] for face in (faces[i], faces[j]) for v in face)
                    opposing_edges += 1
        protected.update(coordinates)
    if protect_opposing and not opposing_edges:
        raise ValueError('LOCAL_OPPOSING_EDGE_EVIDENCE_REQUIRED')

    def audit(selected, excluded):
        return _audit_plan(points, faces, selected, excluded, old_defects, boundary if topology_witness else None)

    if topology_witness and not include_indexed:
        pairs.clear()
    if not pairs and not cross_rows:
        raise ValueError('LOCAL_NO_SAFE_PAIRS')
    for _ in range(20):
        mapping, final, repaired, count, invalid = audit(pairs, protected)
        if not invalid:
            accepted_cross = 0
            if cross_rows:
                indexed = [p for p in pairs if points[p[0]] not in protected and points[p[1]] not in protected]
                cross = cross_plan(cross_rows, points)
                proposed, accepted_cross = _accommodate_cross_groups(cross, indexed, points, protected, audit)
                if proposed is not None:
                    mapping, final, repaired, count, _ = proposed
            if not count:
                raise ValueError('LOCAL_NO_SAFE_PAIRS')
            resulting_defects = {tuple(sorted((face, points[a], points[b]) for face, a, b in rows))
                                 for rows in final.values() if _bad_edge(rows)}
            if resulting_defects != old_defects or any(points[i] != points[v] for i, v in enumerate(mapping)):
                raise ValueError('LOCAL_MUTATED_DEFECT_OR_POSITION')
            reps = sorted(set(mapping))
            indices = {v: i for i, v in enumerate(reps)}
            after = metrics([points[v] for v in reps], [[indices[v] for v in face] for face in repaired], uv)
            before = metrics(points, faces, uv)
            if after['boundary_edges'] != before['boundary_edges'] - 2 * count:
                raise ValueError('LOCAL_UNVERIFIED_BOUNDARY_CHANGE')
            algorithm = 'topology_witnessed_exact_seams' if topology_witness else 'protected_exact_seams'
            return mapping, {'algorithm': algorithm, 'paired_edges': count,
                             'protected_positions': len(protected), 'protected_defects': len(old_defects),
                             'duplicate_face_positions': len(duplicate_positions),
                             'protected_opposing_edges': opposing_edges,
                             'protected_open_edges': len(unmatched) if topology_witness else 0,
                             'disconnected_candidates': held_disconnected,
                             'cross_component_paired_edges': accepted_cross,
                             'shape_deviation': 0.0, 'before': before, 'after': after}
        if not invalid - protected:
            break
        protected.update(invalid)
    raise ValueError('LOCAL_SEAM_PLAN_DID_NOT_CONVERGE')

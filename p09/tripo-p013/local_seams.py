"""Reconstruct exact seam pairs outside an existing defect on one Maya mesh."""
from collections import defaultdict
import math

from mesh_scout_clean_topology import MAX_CORNERS, MAX_VERTICES, edges, metrics
from mesh_scout_geometry_repair import _direction, _finite_vector

OPEN_NORMAL_COSINE = math.cos(math.radians(15))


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


def open_corner_witness(state):
    """Collect exact UV coordinates in all sets and unit normals in face order."""
    widths = list(map(len, state['faces']))
    count = sum(widths)
    if not state['uvs'] or len(state['normals']) != count:
        raise ValueError('LOCAL_OPEN_CORNER_DATA_REQUIRED')
    uv_sets = []
    for table in state['uvs'].values():
        u, v, ids = table['u'], table['v'], table['ids']
        if (table['counts'] != widths or len(ids) != count or len(u) != len(v)
                or any(type(i) is not int or not 0 <= i < len(u) for i in ids)):
            raise ValueError('LOCAL_OPEN_COMPLETE_UV_REQUIRED')
        values = [(u[i], v[i]) for i in ids]
        if any(not _finite_vector(value, 2) for value in values):
            raise ValueError('LOCAL_OPEN_COMPLETE_UV_REQUIRED')
        uv_sets.append(values)
    normals = []
    for normal in state['normals']:
        if not _finite_vector(normal, 3):
            raise ValueError('LOCAL_OPEN_CORNER_NORMAL_REQUIRED')
        length = math.hypot(*normal)
        if not length:
            raise ValueError('LOCAL_OPEN_CORNER_NORMAL_REQUIRED')
        normals.append(tuple(v / length for v in normal))
    corners = list(zip(zip(*uv_sets), normals))
    start = 0
    result = []
    for width in widths:
        result.append(corners[start:start + width])
        start += width
    return result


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


def _witnessed_pair(first, second, faces, corners, components, *, same_component=True):
    i, a, b = first
    j, c, d = second
    if same_component and components[i] != components[j]:
        return False
    for u, v in ((a, d), (b, c)):
        left_uv, left_normal = corners[i][faces[i].index(u)]
        right_uv, right_normal = corners[j][faces[j].index(v)]
        close = (sum(x * y for x, y in zip(left_normal, right_normal)) >= OPEN_NORMAL_COSINE
                 if same_component else math.dist(left_normal, right_normal) <= 1e-5)
        if left_uv != right_uv or not close:
            return False
    return True


def _witnessed_chains(candidates, points):
    """Require a continuous exact-attribute seam between the same two components."""
    neighbors = defaultdict(lambda: defaultdict(list))
    touches = defaultdict(set)
    for group, a, b, c, d in candidates:
        for u, v in ((a, d), (b, c)):
            point = points[u]
            neighbors[group][point].append(((a, b, c, d), (u, v)))
            touches[point].add(group)
    verified = []
    for group, graph in neighbors.items():
        seen = set()
        for start in graph:
            if start in seen:
                continue
            pending = [start]
            seen.add(start)
            chain = set()
            valid = True
            for point in pending:
                entries = graph[point]
                if len(entries) > 2 or len(touches[point]) != 1 or len({ids for _, ids in entries}) != 1:
                    valid = False
                for pair, _ in entries:
                    chain.add(pair)
                    for vertex in pair[:2]:
                        neighbor = points[vertex]
                        if neighbor not in seen:
                            pending.append(neighbor)
                            seen.add(neighbor)
            if valid and len(chain) >= 3:
                verified.extend(sorted(chain))
    return verified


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


def preview_local(points, faces, materials, uv, *, protect_opposing=False, open_corners=None):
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
    open_mode = open_corners is not None
    if not old_defects and not duplicate_positions and not protect_opposing and not open_mode:
        raise ValueError('LOCAL_EXISTING_DEFECT_REQUIRED')
    if protect_opposing and unmatched:
        raise ValueError('LOCAL_UNMATCHED_OPEN_BOUNDARY')
    if open_mode:
        if not unmatched or len(open_corners) != len(faces) or any(len(row) != 3 for row in open_corners):
            raise ValueError('LOCAL_OPEN_WITNESS_REQUIRED')
        components = _face_components(original, len(faces))
        protected.update(points[v] for _, a, b in unmatched for v in (a, b))

    vertex_groups = defaultdict(set)
    for face, material in zip(faces, materials):
        for v in face:
            vertex_groups[v].add(material)
    pairs = []
    cross = []
    opposing_edges = 0
    for coordinates, rows in boundary.items():
        if len(rows) == 1:
            continue
        if len(rows) == 2:
            (i, a, b), (j, c, d) = rows
            if (i != j and points[a] == points[d] and points[b] == points[c] and materials[i] == materials[j]
                    and vertex_groups[a] == vertex_groups[d] and vertex_groups[b] == vertex_groups[c]):
                if sum(x * y for x, y in zip(directions[i], directions[j])) > -.999999:
                    if not open_mode or _witnessed_pair(rows[0], rows[1], faces, open_corners, components):
                        pairs.append((a, b, c, d))
                        continue
                    if (components[i] != components[j] and
                            _witnessed_pair(rows[0], rows[1], faces, open_corners, components, same_component=False)):
                        if components[i] < components[j]:
                            cross.append(((components[i], components[j]), a, b, c, d))
                        else:
                            cross.append(((components[j], components[i]), c, d, a, b))
                    # A neighboring weld may change indices on this edge. Its
                    # incident face must remain unchanged in the candidate.
                    continue
                elif protect_opposing:
                    protected.update(points[v] for face in (faces[i], faces[j]) for v in face)
                    opposing_edges += 1
        protected.update(coordinates)
    if protect_opposing and not opposing_edges:
        raise ValueError('LOCAL_OPPOSING_EDGE_EVIDENCE_REQUIRED')
    chains = _witnessed_chains(cross, points)
    pairs.extend(chains)

    for _ in range(20):
        mapping, count = _union_map(len(points), pairs, points, protected)
        if not count:
            raise ValueError('LOCAL_NO_SAFE_PAIRS')
        repaired = [[mapping[v] for v in face] for face in faces]
        final = edges(repaired)
        merged = {v for i, v in enumerate(mapping) if v != i}
        invalid = _invalid_positions(repaired, final, old_defects, merged, points)
        if open_mode:
            joined = {tuple(sorted((points[a], points[b]))) for a, b, _, _ in pairs
                      if points[a] not in protected and points[b] not in protected}
            invalid.update(_boundary_conflicts(boundary, final, mapping, joined))
        if not invalid:
            resulting_defects = {tuple(sorted((face, points[a], points[b]) for face, a, b in rows))
                                 for rows in final.values() if _bad_edge(rows)}
            if resulting_defects != old_defects or any(points[i] != points[v] for i, v in enumerate(mapping)):
                raise ValueError('LOCAL_MUTATED_DEFECT_OR_POSITION')
            if open_mode and any(final.get(tuple(sorted((a, b)))) != [(face, a, b)] for face, a, b in unmatched):
                raise ValueError('LOCAL_MUTATED_OPEN_BOUNDARY')
            reps = sorted(set(mapping))
            indices = {v: i for i, v in enumerate(reps)}
            after = metrics([points[v] for v in reps], [[indices[v] for v in face] for face in repaired], uv)
            before = metrics(points, faces, uv)
            if after['boundary_edges'] != before['boundary_edges'] - 2 * count:
                raise ValueError('LOCAL_UNVERIFIED_BOUNDARY_CHANGE')
            algorithm = 'open_shell_exact_seams' if open_mode else 'protected_exact_seams'
            return mapping, {'algorithm': algorithm, 'paired_edges': count,
                             'protected_positions': len(protected), 'protected_defects': len(old_defects),
                             'duplicate_face_positions': len(duplicate_positions),
                             'protected_opposing_edges': opposing_edges,
                             'protected_open_edges': len(unmatched) if open_mode else 0,
                             'cross_component_chain_candidates': len(chains),
                             'shape_deviation': 0.0, 'before': before, 'after': after}
        if not invalid - protected:
            break
        protected.update(invalid)
    raise ValueError('LOCAL_SEAM_PLAN_DID_NOT_CONVERGE')

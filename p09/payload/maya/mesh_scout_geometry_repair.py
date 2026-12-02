"""Preview and authorize an exact, single-mesh weld without changing corners.

The DCC caller supplies one source mesh at a time and retains the original. Its
face groups describe any protected material, primitive or part boundaries. The
returned representatives replace only indices, never the faces or their order.
"""

from collections import defaultdict
import hashlib
from itertools import product
import json
import math

from mesh_scout_clean_topology import (
    MAX_CORNERS, MAX_VERTICES, _closed_vertex_links, edges, metrics,
)


ALGORITHM = 'exact_opposite_closed_seams_v1'
MAX_SAMPLES = 12
TOLERANCE_STEPS = (0.0, 0.001, 0.005, 0.01)
NEIGHBORS = tuple(product((-1, 0, 1), repeat=3))


class RepairHold(ValueError):
    pass


def _digest(value):
    encoded = json.dumps(value, separators=(',', ':'), allow_nan=False).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def _finite_vector(value, width):
    return len(value) == width and all(type(item) in (int, float) and math.isfinite(item) for item in value)


def _boundary_metrics(edge_map):
    graph = defaultdict(set)
    for (first, second), uses in edge_map.items():
        if len(uses) == 1:
            graph[first].add(second)
            graph[second].add(first)
    remaining = set(graph)
    loops = other = 0
    while remaining:
        pending = [remaining.pop()]
        closed = True
        while pending:
            neighbors = graph[pending.pop()]
            closed = closed and len(neighbors) == 2
            additions = remaining.intersection(neighbors)
            remaining.difference_update(additions)
            pending.extend(additions)
        if closed:
            loops += 1
        else:
            other += 1
    return {'boundary_loops': loops, 'other_boundary_components': other}


def _direction(points, face):
    # Normalize deltas before accumulating polygon area to handle small meshes.
    origin = points[face[0]]
    deltas = [tuple(value - offset for value, offset in zip(points[index], origin))
              for index in face]
    scale = max(abs(value) for point in deltas for value in point)
    if not scale or not math.isfinite(scale):
        return None
    vectors = [tuple(value / scale for value in delta) for delta in deltas]
    nx = ny = nz = 0.0
    for (ax, ay, az), (bx, by, bz) in zip(vectors[1:-1], vectors[2:]):
        nx += ay * bz - az * by
        ny += az * bx - ax * bz
        nz += ax * by - ay * bx
    length = math.hypot(nx, ny, nz)
    return (nx / length, ny / length, nz / length) if length else None


def _measure(points, faces, corner_uvs, edge_map, face_errors):
    result = metrics(points, faces, corner_uvs)
    result.update(_boundary_metrics(edge_map), **face_errors)
    result['inconsistent_winding_edges'] = sum(
        len(uses) == 2 and uses[0][1:] == uses[1][1:]
        for uses in edge_map.values()
    )
    result['duplicate_positions'] = len(points) - len(set(points))
    return result


def _affected_faces(faces, seeds):
    by_vertex = defaultdict(list)
    for face_id, face in enumerate(faces):
        for vertex in face:
            by_vertex[vertex].append(face_id)
    pending = list(seeds)
    seen = set(seeds)
    while pending:
        for vertex in faces[pending.pop()]:
            for face_id in by_vertex.pop(vertex, ()):
                if face_id not in seen:
                    seen.add(face_id)
                    pending.append(face_id)
    return [faces[face_id] for face_id in sorted(seen)]


def _near_pairs(points, unmatched, radius):
    if len(unmatched) > 50_000:
        raise RepairHold('TOLERANCE_EDGE_LIMIT')

    def cell(point):
        return tuple(math.floor(value / radius) for value in point)

    end_cells = defaultdict(list)
    for edge in unmatched:
        end_cells[cell(points[edge[2]])].append(edge)
    matches = {}
    for first in unmatched:
        face, a, b = first
        key = cell(points[a])
        for offset in NEIGHBORS:
            found = end_cells.get(tuple(x + y for x, y in zip(key, offset)), ())
            if len(found) > 32:
                raise RepairHold('TOLERANCE_DENSE_BOUNDARY')
            for other in found:
                second, c, d = other
                if face == second or math.dist(points[a], points[d]) > radius or math.dist(points[b], points[c]) > radius:
                    continue
                if first in matches:
                    raise RepairHold('TOLERANCE_AMBIGUOUS_EDGE')
                matches[first] = other
    return [(first, other) for first, other in matches.items() if first < other and matches.get(other) == first]


def _shape_deviation(points, faces, remap, directions, radius):
    clusters = defaultdict(set)
    for index, representative in enumerate(remap):
        clusters[representative].add(points[index])
    for cluster in clusters.values():
        if len(cluster) > 32 or any(math.dist(a, b) > radius for a in cluster for b in cluster):
            raise RepairHold('TOLERANCE_TRANSITIVE_CLUSTER')
    maximum = max(math.dist(point, points[remap[i]]) for i, point in enumerate(points))
    for index, face in enumerate(faces):
        moved = [remap[v] for v in face]
        if all(points[a] == points[b] for a, b in zip(face, moved)):
            continue
        if len(set(moved)) != len(moved):
            raise RepairHold('TOLERANCE_FACE_COLLAPSED')
        old_ring = [points[v] for v in face]
        shortest = min(math.dist(a, b) for a, b in zip(old_ring, old_ring[1:] + old_ring[:1]))
        if any(math.dist(points[a], points[b]) > shortest * 0.001 for a, b in zip(face, moved)):
            raise RepairHold('TOLERANCE_LOCAL_FEATURE_MOVEMENT')
        new_direction = _direction(points, moved)
        if new_direction is None or sum(a * b for a, b in zip(directions[index], new_direction)) < 0.99999:
            raise RepairHold('TOLERANCE_FACE_DIRECTION_CHANGED')
    return maximum


def _exact_face_regions(faces, find_vertex):
    root = list(range(len(faces)))

    def find(face):
        while root[face] != face:
            root[face] = root[root[face]]
            face = root[face]
        return face

    mapped = [[find_vertex(vertex) for vertex in face] for face in faces]
    for uses in edges(mapped).values():
        if len(uses) == 2 and uses[0][1:] == uses[1][1:][::-1]:
            a, b = (find(edge[0]) for edge in uses)
            root[max(a, b)] = min(a, b)
    return [find(face) for face in range(len(faces))]


def preview_repair(points, faces, *, face_groups=None, corner_uvs=None, tolerance_percent=0.0):
    """Return (representative indices, report), or (None, report) on HOLD.

    Affected components require a unique oppositely oriented, closed edge cover.
    An unrelated open component is retained. Applying the returned mapping still
    requires caller approval and preservation of other DCC data on a copy.
    """
    report = {'algorithm': ALGORITHM, 'status': 'HOLD', 'merges': 0,
              'shape_deviation': 0.0, 'samples': []}

    def sample(code, face_ids, position=None):
        if len(report['samples']) < MAX_SAMPLES:
            evidence = {'code': code, 'faces': list(face_ids)}
            if position is not None:
                evidence['positions'] = position
            report['samples'].append(evidence)

    try:
        if type(tolerance_percent) not in (int, float) or tolerance_percent not in TOLERANCE_STEPS:
            raise RepairHold('INVALID_TOLERANCE')
        if (not points or not faces or len(points) > MAX_VERTICES
                or sum(map(len, faces)) > MAX_CORNERS):
            raise RepairHold('MESH_SIZE_LIMIT')
        points = [tuple(point) for point in points]
        if any(not _finite_vector(point, 3) for point in points):
            raise RepairHold('NONFINITE_POSITION')
        faces = [list(face) for face in faces]
        groups = [0] * len(faces) if face_groups is None else list(face_groups)
        if len(groups) != len(faces) or any(type(group) not in (str, int) for group in groups):
            raise RepairHold('INVALID_FACE_GROUPS')
        report['protected_face_groups'] = len(set(groups))
        if corner_uvs is not None:
            corner_uvs = [[tuple(uv) for uv in row] for row in corner_uvs]
            if len(corner_uvs) != len(faces) or any(
                len(face) != len(row) or any(not _finite_vector(uv, 2) for uv in row)
                for face, row in zip(faces, corner_uvs)
            ):
                raise RepairHold('INVALID_CORNER_UVS')

        face_errors = dict(invalid_index_faces=0, repeated_index_faces=0,
                           zero_area_faces=0, repeated_geometric_faces=0)
        directions = []
        seen = set()
        for face_id, (face, group) in enumerate(zip(faces, groups)):
            if any(type(vertex) is not int or not 0 <= vertex < len(points) for vertex in face):
                face_errors['invalid_index_faces'] += 1
                sample('INVALID_FACE_INDEX', [face_id])
                continue
            if len(face) < 3 or len(set(face)) != len(face):
                face_errors['repeated_index_faces'] += 1
                sample('INVALID_OR_DEGENERATE_FACE', [face_id])
                continue
            vertices = [points[vertex] for vertex in face]
            direction = _direction(points, face)
            directions.append(direction)
            if direction is None or len(set(vertices)) != len(vertices):
                face_errors['zero_area_faces'] += 1
                sample('ZERO_AREA_OR_COLLAPSED_FACE', [face_id], vertices[:3])
            key = (group, tuple(sorted(vertices)))
            if key in seen:
                face_errors['repeated_geometric_faces'] += 1
                sample('REPEATED_GEOMETRIC_FACE', [face_id], vertices[:3])
            seen.add(key)
        if face_errors['invalid_index_faces'] or face_errors['repeated_index_faces']:
            report['before'] = {'vertices': len(points), 'faces': len(faces), **face_errors}
            raise RepairHold(report['samples'][0]['code'])

        original_edges = edges(faces)
        before = _measure(points, faces, corner_uvs, original_edges, face_errors)
        report['before'] = before
        if report['samples']:
            raise RepairHold(report['samples'][0]['code'])
        if before['nonmanifold_edges'] or before['inconsistent_winding_edges']:
            code = 'SOURCE_NONMANIFOLD_EDGE' if before['nonmanifold_edges'] else 'SOURCE_INCONSISTENT_WINDING'
            for (a, b), uses in original_edges.items():
                if len(uses) > 2 or (len(uses) == 2 and uses[0][1:] == uses[1][1:]):
                    sample(code, [face for face, _, _ in uses[:MAX_SAMPLES]], [points[a], points[b]])
            raise RepairHold(code)

        boundary_groups = defaultdict(list)
        for uses in original_edges.values():
            if len(uses) == 1:
                _, a, b = uses[0]
                boundary_groups[tuple(sorted((points[a], points[b])))].append(uses[0])
        pairs, unmatched = [], []
        for positions, uses in boundary_groups.items():
            if len(uses) == 1:
                unmatched.extend(uses)
                continue
            if len(uses) != 2:
                sample('AMBIGUOUS_BOUNDARY_EDGE', [face for face, _, _ in uses[:MAX_SAMPLES]], positions)
                raise RepairHold('AMBIGUOUS_BOUNDARY_EDGE')
            (first, a, b), (second, c, d) = uses
            if groups[first] != groups[second]:
                sample('PROTECTED_FACE_GROUP_BOUNDARY', [first, second], positions)
                raise RepairHold('PROTECTED_FACE_GROUP_BOUNDARY')
            if first == second or points[a] != points[d] or points[b] != points[c]:
                sample('NON_OPPOSITE_BOUNDARY_EDGE', [first, second], positions)
                raise RepairHold('NON_OPPOSITE_BOUNDARY_EDGE')
            if sum(x * y for x, y in zip(directions[first], directions[second])) <= -0.999999:
                sample('OPPOSING_COINCIDENT_SURFACES', [first, second], positions)
                raise RepairHold('OPPOSING_COINCIDENT_SURFACES')
            pairs.append(((first, a, b), (second, c, d)))

        approximate = []
        if tolerance_percent:
            bounds = [[fn(point[k] for point in points) for k in range(3)] for fn in (min, max)]
            radius = math.dist(*bounds) * tolerance_percent / 100
            report.update(tolerance_percent=tolerance_percent, maximum_allowed_displacement=radius)
            approximate = _near_pairs(points, unmatched, radius) if radius else []
            for (first, a, b), (second, c, d) in approximate:
                if groups[first] != groups[second]:
                    sample('PROTECTED_FACE_GROUP_BOUNDARY', [first, second], [points[a], points[b]])
                    raise RepairHold('PROTECTED_FACE_GROUP_BOUNDARY')
                if sum(x * y for x, y in zip(directions[first], directions[second])) <= -0.95:
                    raise RepairHold('TOLERANCE_OPPOSING_SURFACES')
            pairs.extend(approximate)
            report['approximate_paired_edges'] = len(approximate)

        parent = list(range(len(points)))

        def find(vertex):
            while parent[vertex] != vertex:
                parent[vertex] = parent[parent[vertex]]
                vertex = parent[vertex]
            return vertex

        if pairs:
            memberships = defaultdict(set)
            participants = {vertex for pair in pairs for _, a, b in pair for vertex in (a, b)}
            for group, face in zip(groups, faces):
                for vertex in face:
                    if vertex in participants:
                        memberships[vertex].add(group)
            def join(pair):
                (first, a, b), (second, c, d) = pair
                if memberships[a] != memberships[d] or memberships[b] != memberships[c]:
                    sample('PROTECTED_VERTEX_GROUP_BOUNDARY', [first, second], [points[a], points[b]])
                    raise RepairHold('PROTECTED_VERTEX_GROUP_BOUNDARY')
                for left, right in ((a, d), (b, c)):
                    left, right = find(left), find(right)
                    parent[max(left, right)] = min(left, right)

            for pair in pairs[:len(pairs)-len(approximate)]:
                join(pair)
            if approximate:
                regions = _exact_face_regions(faces, find)
                for first, second in approximate:
                    if regions[first[0]] != regions[second[0]]:
                        raise RepairHold('TOLERANCE_CROSS_COMPONENT')
                    join((first, second))

        remap = [find(index) for index in range(len(points))] if pairs else parent
        repaired = [[remap[vertex] for vertex in face] for face in faces] if pairs else faces
        if pairs:
            seeds = {edge[0] for pair in pairs for edge in pair}
            affected = _affected_faces(repaired, seeds)
            affected_edges = edges(affected)
            if any(len(uses) == 1 for uses in affected_edges.values()):
                for (first, a, b), (second, _, _) in pairs[:MAX_SAMPLES]:
                    sample('OPEN_BOUNDARY_WITH_SEAM_CANDIDATES', [first, second], [points[a], points[b]])
                raise RepairHold('OPEN_BOUNDARY_WITH_SEAM_CANDIDATES')
            if (any(len(uses) != 2 or uses[0][1:] == uses[1][1:]
                    for uses in affected_edges.values()) or not _closed_vertex_links(affected)):
                for (first, a, b), (second, _, _) in pairs[:MAX_SAMPLES]:
                    sample('RESULT_NOT_CLOSED_VERTEX_MANIFOLD', [first, second], [points[a], points[b]])
                raise RepairHold('RESULT_NOT_CLOSED_VERTEX_MANIFOLD')

        if approximate:
            report['shape_deviation'] = _shape_deviation(points, faces, remap, directions, radius)
            coverage = [(group, tuple(sorted(points[v] for v in face))) for group, face in zip(groups, repaired)]
            if len(set(coverage)) != len(coverage):
                raise RepairHold('TOLERANCE_REPEATED_FACE')

        if pairs:
            representatives = sorted(set(remap))
            compact_indices = {source: index for index, source in enumerate(representatives)}
            output_points = [points[source] for source in representatives]
            output_faces = [[compact_indices[vertex] for vertex in face] for face in repaired]
            after = _measure(output_points, output_faces, corner_uvs, edges(output_faces), face_errors)
        else:
            output_points, output_faces, after = points, faces, before
        source_digest = _digest([points, faces, groups, corner_uvs])
        output_digest = _digest([output_points, output_faces, groups, corner_uvs]) if pairs else source_digest
        approval = [ALGORITHM, source_digest, output_digest]
        if tolerance_percent:
            approval.extend(['bounded_tolerance', tolerance_percent])
        report.update(status='PASS', before=before, after=after, paired_edges=len(pairs),
                      merges=len(points) - len(output_points), input_geometry_sha256=source_digest,
                      output_geometry_sha256=output_digest, rollback='retain_source',
                      preview_hash=_digest(approval))
        return remap, report
    except (RepairHold, TypeError, ValueError, OverflowError) as exc:
        code = str(exc) if isinstance(exc, RepairHold) else 'INVALID_ARRAY_DATA'
        report.update(reason='TOPOLOGY_WELD_HOLD: ' + code, after=report.get('before'), rollback='retain_source')
        return None, report


def apply_repair(points, faces, *, preview_hash, face_groups=None, corner_uvs=None, tolerance_percent=0.0):
    """Return a planned map only when the approved preview matches current input."""
    mapping, report = preview_repair(points, faces, face_groups=face_groups, corner_uvs=corner_uvs,
                                     tolerance_percent=tolerance_percent)
    if mapping is None:
        return None, report
    if preview_hash != report['preview_hash']:
        report.update(status='HOLD', merges=0, after=report['before'],
                      reason='TOPOLOGY_WELD_HOLD: PREVIEW_CHANGED')
        report.pop('output_geometry_sha256')
        return None, report
    return mapping, report

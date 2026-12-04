"""Private Maya trials for cross-component chains and verified source indices."""
from collections import defaultdict
import math


def corner_values(state):
    uvs = [uv for uv in state['uvs'].values() if uv['ids']]
    result = []
    offset = 0
    for face in state['faces']:
        values = {}
        for vertex in face:
            uv = tuple((slot['u'][slot['ids'][offset]], slot['v'][slot['ids'][offset]]) for slot in uvs)
            normal = state['normals'][offset]
            length = math.hypot(*normal)
            values[vertex] = uv, tuple(n / length for n in normal)
            offset += 1
        result.append(values)
    return result


def chain_groups(rows, points):
    """Retain complete runs that involve just two original components and two indexed sides."""
    neighbors = defaultdict(lambda: defaultdict(list))
    touches = defaultdict(set)
    for left, right, (_, a, b), (_, c, d) in rows:
        if left > right:
            left, right, a, b, c, d = right, left, c, d, a, b
        group = (left, right)
        for u, v in ((a, d), (b, c)):
            point = points[u]
            neighbors[group][point].append(((a, b, c, d), (u, v)))
            touches[point].add(group)
    for graph in neighbors.values():
        seen = set()
        for start in graph:
            if start in seen:
                continue
            pending, chain, valid = [start], set(), True
            seen.add(start)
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
                yield sorted(chain)


def index_groups(rows, points):
    """Join connected edge proposals as units so dependent operations stand or fall together."""
    incidence = defaultdict(list)
    for _, _, (_, a, b), (_, c, d) in rows:
        pair = (a, b, c, d)
        incidence[points[a]].append(pair)
        incidence[points[b]].append(pair)
    visited = set()
    for start in incidence:
        if start in visited:
            continue
        pending, group = [start], set()
        visited.add(start)
        for point in pending:
            for pair in incidence[point]:
                group.add(pair)
                for vertex in pair[:2]:
                    neighbor = points[vertex]
                    if neighbor not in visited:
                        pending.append(neighbor)
                        visited.add(neighbor)
        yield sorted(group)


def options(route, state, source_indices=None):
    if route == 'A':
        return {}
    uses_identity = route in ('AB-id', 'AC-id')
    if uses_identity:
        if source_indices is None:
            return {}
        if (len(source_indices) != len(state['points']) or
                any(type(index) is not int or index < 0 for index in source_indices)):
            raise ValueError('WELD_SOURCE_INDEX_MAP_INVALID')
        positions_by_id = {}
        for index, point in zip(source_indices, state['points']):
            if positions_by_id.setdefault(index, point) != point:
                raise ValueError('WELD_SOURCE_INDEX_POSITION_MISMATCH')

    if route != 'AC-id':
        corners = corner_values(state)
        members = defaultdict(set)
        for face, material in zip(state['faces'], state['materials']):
            for vertex in face:
                members[vertex].add(material)

    def matching(rows):
        for row in rows:
            _, _, (i, a, b), (j, c, d) = row
            endpoints = ((a, d), (b, c))
            if uses_identity and any(source_indices[u] != source_indices[v] for u, v in endpoints):
                continue
            if route != 'AC-id':
                if state['materials'][i] != state['materials'][j] or any(members[u] != members[v] for u, v in endpoints):
                    continue
                if any(corners[i][u][0] != corners[j][v][0] or math.dist(corners[i][u][1], corners[j][v][1]) > 1e-5
                       for u, v in endpoints):
                    continue
            yield row

    def select(rows, points):
        return (index_groups if route == 'AC-id' else chain_groups)(matching(rows), points)

    return {'cross_plan': select, 'include_indexed': route != 'B'}

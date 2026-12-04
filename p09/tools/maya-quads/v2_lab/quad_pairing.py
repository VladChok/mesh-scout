"""Independent read-only candidate selectors for the Smart Quads V2 experiment."""

from collections import defaultdict
from dataclasses import dataclass
import heapq
from statistics import mean


def edge(a, b):
    return tuple(sorted((a, b)))


def perimeter(loop):
    return tuple(edge(a, b) for a, b in zip(loop, loop[1:] + loop[:1]))


@dataclass(frozen=True)
class Candidate:
    sides: tuple
    loop: tuple
    faces: tuple
    base: float


def side_vectors(points, shared, loop):
    """Vectors pointing into the quad at each end of a shared edge."""
    vectors = []
    for a, b in (shared, shared[::-1]):
        i = loop.index(a)
        c = loop[i - 1] if loop[(i + 1) % 4] == b else loop[(i + 1) % 4]
        side = points[c] - points[a]
        vectors.append(side.normal())
    return vectors


def alignment(points, shared, a, b):
    if len(set(a).intersection(b)) != 2:
        return 0.0
    incoming = side_vectors(points, shared, a)
    outgoing = side_vectors(points, shared, b)
    return mean(max(0, min(1, -(x * y))) for x, y in zip(incoming, outgoing))


def geometry_weight(points, loop):
    ring = [points[i] for i in loop]
    vectors = [ring[(i + 1) % 4] - ring[i] for i in range(4)]
    sizes = [v.length() for v in vectors]
    directions = [v.normal() for v in vectors]
    # Smooth taper can preserve two opposing directions even when aspect ratio changes.
    parallelism = mean(max(0, -(directions[i] * directions[i + 2])) for i in range(2))
    turn_quality = mean(1 - abs(directions[i] * directions[i - 1]) for i in range(4))
    opposite_ratio = mean(min(sizes[i], sizes[i + 2]) / max(sizes[i], sizes[i + 2]) for i in range(2))
    return 0.50 * parallelism + 0.30 * turn_quality + 0.20 * opposite_ratio


def candidate_table(source, eligible, loops, protected=()):
    hints = defaultdict(list)
    for face in source.faces:
        if len(face) == 4:
            for side in perimeter(face):
                hints[side].append(face)

    candidates = {}
    by_side = defaultdict(list)
    for key, loop in sorted(loops.items()):
        if key in protected:
            continue
        sides = perimeter(loop)
        existing = [alignment(source.points, side, loop, q) for side in sides for q in hints[side]]
        score = geometry_weight(source.points, loop) - 0.52
        score += 0.13 * (mean(existing) if existing else 0)
        candidates[key] = Candidate(sides, loop, tuple(sorted(eligible[key])), score)
        for side in sides:
            by_side[side].append(key)
    return candidates, by_side


def clear_choices(candidates):
    """Reuse the V2 clear-choice margins without its artist matching policy."""
    by_face = defaultdict(list)
    for key, item in candidates.items():
        for face in item.faces:
            by_face[face].append((item.base, key))
    best = {face: sorted(entries, reverse=True)[:2] for face, entries in by_face.items()}
    return {key for key, item in candidates.items() if item.base >= 0.18 and all(
        item.base - next((score for score, other in best[face] if other != key), 0) >= 0.045
        for face in item.faces)}


def topology_influence(source, candidates, by_side):
    pending = {key: val.base for key, val in candidates.items()}
    heap = [(-score, key) for key, score in pending.items()]
    heapq.heapify(heap)
    used = set()
    selected = set()
    while heap:
        cost, key = heapq.heappop(heap)
        if pending[key] != -cost:
            continue
        if cost >= 0:
            break
        choice = candidates[key]
        if used.intersection(choice.faces):
            continue
        selected.add(key)
        used.update(choice.faces)
        for side in choice.sides:
            for neighbor in by_side[side]:
                item = candidates[neighbor]
                if used.intersection(item.faces):
                    continue
                influence = alignment(source.points, side, choice.loop, item.loop)
                pending[neighbor] += 0.09 * influence
                heapq.heappush(heap, (-pending[neighbor], neighbor))
    return selected, []


def global_matching(candidates, max_faces=1000):
    import networkx as nx

    graph = nx.Graph()
    for key, item in candidates.items():
        weight = round(10_000 * item.base)
        if weight > 0:
            graph.add_edge(*item.faces, weight=weight, key=key)
    chosen, skipped = set(), []
    for nodes in sorted(nx.connected_components(graph), key=min):
        if len(nodes) > max_faces:
            skipped.append(len(nodes))
            continue
        for a, b in nx.max_weight_matching(graph.subgraph(nodes), maxcardinality=False):
            chosen.add(graph[a][b]['key'])
    return chosen, sorted(skipped, reverse=True)


def pair_map(keys, candidates):
    output = {}
    for key in sorted(keys):
        item = candidates[key]
        a, b = item.faces
        if a in output or b in output:
            raise ValueError('A triangle was matched twice')
        output.update({a: (item.loop, item.faces), b: None})
    return output

"""Experimental, confidence-filtered flow scoring and face matching."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from statistics import mean

from .quad_pairing import alignment, candidate_table, global_matching, perimeter, topology_influence


@dataclass(frozen=True)
class HybridResult:
    selected: set
    candidates: dict
    rejected: dict
    skipped_components: list


def _check_ids(ids, faces, name):
    result = frozenset(ids)
    if any(type(i) is not int or not 0 <= i < len(faces) for i in result):
        raise ValueError(f'{name}: face selection is stale')
    return result


def _check_edges(keys, source, name):
    result = set()
    for key in keys:
        if len(key) != 2 or any(type(index) is not int for index in key):
            raise ValueError(f'{name}: expected two vertex indices per edge')
        key = tuple(sorted(key))
        if key not in source.edges:
            raise ValueError(f'{name}: edge selection is stale')
        result.add(key)
    return result


def _scores(source, candidates, by_side, guide_faces, required):
    # Keep the greedy result advisory. A proposal can contribute only to
    # neighboring candidates that share its direction and use other faces.
    proposals, _ = topology_influence(source, candidates, by_side)
    required_faces = {face for key in required for face in candidates[key].faces}
    proposals = required | {key for key in proposals if required_faces.isdisjoint(candidates[key].faces)}
    guides = defaultdict(list)
    for index in sorted(guide_faces):
        quad = source.faces[index]
        for side in perimeter(quad):
            guides[side].append(quad)

    scored, evidence = {}, {}
    for key, item in candidates.items():
        aligned_sides, marked_sides = [], []
        for side in item.sides:
            aligned = max((alignment(source.points, side, item.loop, candidates[other].loop)
                           for other in by_side[side] if other in proposals and
                           not set(item.faces).intersection(candidates[other].faces)), default=0)
            marked = max((alignment(source.points, side, item.loop, quad)
                          for quad in guides[side]), default=0)
            aligned_sides.append(aligned)
            marked_sides.append(marked)
        bonus = 0.12 * mean(aligned_sides) + 0.10 * max(marked_sides)
        scored[key] = replace(item, base=item.base + bonus)
        evidence[key] = (sum(value >= 0.8 for value in aligned_sides), max(marked_sides))
    return scored, evidence


def _round_fan_edges(source):
    """Protect approximate radial fan spokes from uncertain inferred merges."""
    incident = defaultdict(dict)
    for key, (_, faces) in source.edges.items():
        a, b = key
        incident[a][b] = faces
        incident[b][a] = faces
    protected = set()
    for center, spokes in incident.items():
        if len(spokes) < 8 or any(len(faces) != 2 for faces in spokes.values()):
            continue
        faces = {index for pair in spokes.values() for index in pair}
        if len(faces) != len(spokes) or any(len(source.faces[index]) != 3 for index in faces):
            continue
        ring = defaultdict(set)
        for index in faces:
            a, b = (i for i in source.faces[index] if i != center)
            ring[a].add(b)
            ring[b].add(a)
        if any(len(neighbors) != 2 for neighbors in ring.values()):
            continue
        # A grid star can have a balanced radial layout too, but its outer
        # ring has straight runs through the side midpoints of the grid.
        if any((source.points[a] - source.points[i]).normal() *
               (source.points[b] - source.points[i]).normal() <= -0.96
               for i, (a, b) in ring.items()):
            continue
        vectors = [source.points[index] - source.points[center] for index in spokes]
        lengths = [item.length() for item in vectors]
        if min(lengths) <= 0 or max(lengths) > 1.55 * min(lengths):
            continue
        directions = [item.normal() for item in vectors]
        radial_balance = max(abs(sum(vector[axis] for vector in directions)) for axis in range(3))
        if radial_balance <= 0.1 * len(directions):
            protected.update(tuple(sorted((center, index))) for index in spokes)
    return protected


def _unavailable_competitors(source, eligible, excluded, scoped_loops):
    # Keep evidence of a stronger shape-compatible alternative when Maya has
    # refused that particular diagonal. This table can never offer a pair to
    # matching; it only prevents opportunistic substitutions.
    unavailable = {}
    for key, (a, b) in eligible.items():
        if key in scoped_loops or key in excluded:
            continue
        u, v = key
        fa, fb = source.faces[a], source.faces[b]
        if fa[(fa.index(u) + 1) % 3] != v:
            u, v = v, u
        ring = (u, next(i for i in fb if i not in key), v, next(i for i in fa if i not in key))
        points = [source.points[i] for i in ring]
        edges = [points[(i + 1) % 4] - points[i] for i in range(4)]
        diagonal_normal = (points[2] - points[0]) ^ (points[3] - points[1])
        if all(((edges[i - 1] ^ item) * diagonal_normal) > 0 for i, item in enumerate(edges)):
            unavailable[key] = ring
    return candidate_table(source, eligible, unavailable)[0]


def hybrid_matching(source, eligible, loops, *, keep_edges=(), remove_diagonals=(),
                    guide_faces=(), region_faces=None, max_faces=1000):
    """Return retained candidates and faces to pair, without editing a Maya mesh.

    Manual removals bypass confidence filters only. All selections must respect
    the existing corner, surface and exportability gates supplied in ``loops``.
    A region therefore requires both triangles of a pair. Existing quads can
    guide the selection without being consumed, including from outside it.
    """
    keep = _check_edges(keep_edges, source, 'Keep Edge')
    required = _check_edges(remove_diagonals, source, 'Remove Diagonal')
    guides = _check_ids(guide_faces, source.faces, 'Guide Quads')
    region = _check_ids(region_faces, source.faces, 'Region') if region_faces is not None else None
    if any(len(source.faces[index]) != 4 for index in guides):
        raise ValueError('Guide Quads: select existing quads')

    rejected = Counter()
    outside = {key for key, faces in eligible.items() if region is not None and not region.issuperset(faces)}
    fans = _round_fan_edges(source)
    scoped_loops = {}
    for key, loop in sorted(loops.items()):
        if key in keep:
            rejected['keep_edge'] += 1
        elif key in outside:
            rejected['outside_region'] += 1
        elif key in fans and key not in required:
            rejected['radial_fan'] += 1
        else:
            scoped_loops[key] = loop
    if required - scoped_loops.keys():
        raise ValueError('Remove Diagonal: edge is protected, outside region, or failed a mesh safety check')

    candidates, by_side = candidate_table(source, eligible, scoped_loops)
    used = set()
    for key in sorted(required):
        faces = candidates[key].faces
        if used.intersection(faces):
            raise ValueError('Remove Diagonal: manually marked edges share a triangle')
        used.update(faces)

    scored, evidence = _scores(source, candidates, by_side, guides, required)
    by_face = defaultdict(list)
    for key, item in scored.items():
        if not used.intersection(item.faces):
            for face in item.faces:
                by_face[face].append((item.base, key))
    best = {face: sorted(entries, reverse=True)[:2] for face, entries in by_face.items()}
    unavailable = _unavailable_competitors(source, eligible, keep | outside | fans, scoped_loops)
    best_unavailable = defaultdict(float)
    for item in unavailable.values():
        if used.isdisjoint(item.faces):
            for face in item.faces:
                best_unavailable[face] = max(best_unavailable[face], item.base)

    confident = {}
    for key, item in scored.items():
        if key in required:
            continue
        if used.intersection(item.faces):
            rejected['manual_conflict'] += 1
            continue
        margins = [item.base - next((score for score, other in best[face] if other != key), 0)
                   for face in item.faces]
        neighbors, guide = evidence[key]
        # Two nearly equally strong directions around a triangle are weak
        # evidence, especially at poles. Require an independent flow cue to
        # offer such alternatives to matching, and keep weak offers unmatched.
        clear_choice = min(margins) >= 0.045
        supported_choice = min(margins) >= -0.018 and (neighbors >= 2 or guide >= 0.9)
        if item.base < 0.18:
            rejected['low_score'] += 1
        elif any(best_unavailable[face] > candidates[key].base + 0.065 for face in item.faces):
            rejected['stronger_unavailable_alternative'] += 1
        elif not (clear_choice or supported_choice):
            rejected['ambiguous_alternative'] += 1
        else:
            confident[key] = item

    selected, skipped = global_matching(confident, max_faces=max_faces)
    rejected['matching_unselected'] = len(confident) - len(selected)
    return HybridResult(selected | required, scored, dict(rejected), skipped)

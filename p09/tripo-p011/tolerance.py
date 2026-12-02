"""Estimate bounded, reciprocal seam candidates. Geometry is never changed here."""
from collections import defaultdict
from itertools import product
import math

from compare import metrics  # Initializes the shared Mesh Scout dependency path.
from mesh_scout_clean_topology import edges


STEPS = (0.0, 0.001, 0.005, 0.01)


def estimate(parts, percent):
    if percent not in STEPS:
        raise ValueError('Неподдерживаемый допуск')
    report = dict(percent=percent, candidate_pairs=0, ambiguous_edges=0, maximum_gap=0.0,
                  status='PREVIEW_ONLY', units='GLB metres', capped_parts=0)
    if not percent:
        return report
    neighbors = tuple(product((-1, 0, 1), repeat=3))
    for part in parts:
        points = part['positions']
        boundary = [items[0] for items in edges(part['triangles']).values() if len(items) == 1]
        if len(boundary) > 50000:
            report['capped_parts'] += 1
            continue
        bounds = [[fn(p[k] for p in points) for k in range(3)] for fn in (min, max)]
        radius = math.dist(*bounds) * percent / 100.0
        if not radius:
            continue

        def cell(point):
            return tuple(math.floor(value / radius) for value in point)

        by_end = defaultdict(list)
        for index, (_, _, b) in enumerate(boundary):
            by_end[cell(points[b])].append(index)
        records = []
        for i, (face, a, b) in enumerate(boundary):
            local = cell(points[a])
            matches = []
            saturated = False
            for offset in neighbors:
                candidates = by_end.get(tuple(x + d for x, d in zip(local, offset)), [])
                if len(candidates) > 32:
                    saturated = True
                    break
                for j in candidates:
                    other, c, d = boundary[j]
                    if face == other or i == j:
                        continue
                    forward = math.dist(points[a], points[d])
                    backward = math.dist(points[b], points[c])
                    if max(forward, backward) <= radius:
                        matches.append((j, max(forward, backward)))
            if saturated or len(matches) > 1:
                report['ambiguous_edges'] += 1
                records.append(None)
            else:
                records.append(matches[0] if matches else None)
        for i, found in enumerate(records):
            if found is None:
                continue
            j, gap = found
            if i < j and gap > 0.0 and records[j] and records[j][0] == i:
                report['candidate_pairs'] += 1
                report['maximum_gap'] = max(report['maximum_gap'], gap)
    return report

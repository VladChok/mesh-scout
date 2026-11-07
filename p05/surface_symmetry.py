"""Approximate reflection support from coordinates used by valid source faces.

An exact xyz shared by multiple source indices contributes one observation. The
lookup returns no source index, face correspondence, artist pair, or mesh edit.
"""

import math
from statistics import median

from .geometry import (AMBIGUOUS_POSITION, AXES, DENSE_WINDOW, MAX_FACES, MAX_PARTS,
                       MAX_REGIONS, MAX_VERTICES, MISSING_POSITION, PositionLookup, _Work)


RELATIVE_TOLERANCE = 0.001  # Fraction of the explicitly reported spatial scale.
SLICE_GRID = 32
MAX_PROBED_POSITIONS = 32768   # At most nine reciprocal scans of this many unique points.


def _used_positions(parts, region_maps, work):
    if len(parts) > MAX_PARTS or len(region_maps) > MAX_REGIONS:
        raise ValueError('HOLD_SURFACE_LIMIT')
    by_id = {part['id']: part for part in parts}
    if len(by_id) != len(parts):
        raise ValueError('HOLD_SURFACE_SOURCE')
    used = {pid: set() for pid in by_id}
    visited_faces = 0
    for region in region_maps.values():
        work.step()
        pid = region['part']
        if pid not in by_id:
            raise ValueError('HOLD_SURFACE_SOURCE')
        triangles = by_id[pid]['triangles']
        faces = region['face_indices']  # Produced by the indexed analyzer after excluding degenerate faces.
        visited_faces += len(faces)
        if visited_faces > MAX_FACES:
            raise ValueError('HOLD_SURFACE_LIMIT')
        for face in faces:
            work.step()
            if type(face) is not int or not 0 <= face < len(triangles):
                raise ValueError('HOLD_SURFACE_SOURCE')
            used[pid].update(triangles[face])
    occurrences = sum(map(len, used.values()))
    if occurrences > MAX_VERTICES:
        raise ValueError('HOLD_SURFACE_LIMIT')
    unique = set()
    for pid, indices in used.items():
        positions = by_id[pid]['positions']
        for index in indices:
            work.step()
            if type(index) is not int or not 0 <= index < len(positions):
                raise ValueError('HOLD_SURFACE_SOURCE')
            unique.add(tuple(positions[index]))
    return sorted(unique), occurrences


def _fit_domain(points, diagonal, work):
    # A small distant accessory must not set the whole model's sampling scale or
    # squeeze the body into a single transverse bin. Only the alternate fit uses
    # this central subset. The bbox plane and all support counts retain every point.
    center = tuple(median(point[i] for point in points) for i in range(3))
    local = []
    radii = []
    for point in points:
        work.step()
        relative = tuple(value - origin for value, origin in zip(point, center))
        local.append(relative)
        radii.append(math.hypot(*relative))
    radius = 4 * median(radii)
    fitted = [point for point, distance in zip(local, radii) if distance <= radius]
    bounds = [(min(p[i] for p in fitted), max(p[i] for p in fitted)) for i in range(3)]
    return center, local, fitted, bounds, min(diagonal, 2 * radius)


def _slice_midpoints(points, axis, fit_bounds, tolerance, work):
    # Each occupied transverse patch has at most one vote, independent of split
    # vertices or local sampling density. A lone accessory can move only its patches.
    u, v = [i for i in range(3) if i != axis]
    u0, u1 = fit_bounds[u]
    v0, v1 = fit_bounds[v]
    ranges = {}
    for point in points:
        work.step()
        col = int(((point[u] - u0) / (u1 - u0)) * SLICE_GRID) if u0 != u1 else 0
        row = int(((point[v] - v0) / (v1 - v0)) * SLICE_GRID) if v0 != v1 else 0
        cell = (min(SLICE_GRID - 1, col), min(SLICE_GRID - 1, row))
        value = point[axis]
        bounds = ranges.get(cell)
        if bounds is None:
            ranges[cell] = [value, value]
        else:
            bounds[0] = min(bounds[0], value)
            bounds[1] = max(bounds[1], value)
    return sorted((lo + hi) * .5 for lo, hi in ranges.values() if hi - lo > tolerance)


def _vote_peak(votes, tolerance):
    # Most populated closed window of width tolerance. Ties retain the lower
    # window, and the median selects its actual offset. There are at most 32² votes.
    first = best_first = best_count = 0
    for last, offset in enumerate(votes):
        while offset - votes[first] > tolerance:
            first += 1
        count = last - first + 1
        if count > best_count:
            best_first, best_count = first, count
    if best_count < 2:
        return None
    mid = best_first + (best_count - 1) // 2
    return (votes[mid] + votes[best_first + best_count // 2]) * .5, best_count


def _offsets(fitted, axis, bbox, fit_bounds, tolerance, work):
    votes = _slice_midpoints(fitted, axis, fit_bounds, tolerance, work)
    proposals = [[bbox, ['BBOX_MIDPOINT'], 0]]
    for _ in range(2):
        peak = _vote_peak(votes, tolerance)
        if peak is None:
            break
        offset, support = peak
        if abs(bbox - offset) <= tolerance * .25:
            proposals[0][1].append('TRANSVERSE_SLICE_VOTE')
            proposals[0][2] = support
        else:
            proposals.append([offset, ['TRANSVERSE_SLICE_VOTE'], support])
        votes = [v for v in votes if abs(v - offset) > tolerance * 2]
    return proposals


def _assess(points, lookup, axis, offset, tolerance, work):
    sides = []
    matches = []
    center = 0
    for point in points:
        work.step()
        distance = point[axis] - offset
        if abs(distance) <= tolerance * .5:
            sides.append(0)
            matches.append((MISSING_POSITION, None))
            center += 1
            continue
        sides.append(1 if distance > 0 else -1)
        target = list(point)
        target[axis] = offset - distance
        matches.append(lookup.probe(target))

    missing = ambiguous = dense = 0
    residuals = []
    for source, (partner, residual) in enumerate(matches):
        work.step()
        if sides[source] == 0:
            continue
        if partner == MISSING_POSITION:
            missing += 1
        elif partner == DENSE_WINDOW or (partner >= 0 and matches[partner][0] == DENSE_WINDOW):
            dense += 1
        elif (partner == AMBIGUOUS_POSITION or matches[partner][0] != source
              or sides[source] != -sides[partner]):
            ambiguous += 1
        else:
            residuals.append(residual)
    matched = len(residuals)
    off_plane = len(points) - center
    if not off_plane:
        status = 'IN_PLANE_ONLY'
    elif not matched:
        status = 'NO_RECIPROCAL_SUPPORT'
    elif matched < off_plane:
        status = 'PARTIAL_RECIPROCAL_SUPPORT'
    else:
        status = 'RECIPROCAL_SUPPORT'
    return dict(status=status, center_positions=center, off_plane_positions=off_plane,
                reciprocal_pairs=matched // 2, matched_off_plane_positions=matched, unmatched_positions=missing,
                ambiguous_positions=ambiguous, dense_positions=dense,
                off_plane_coverage=matched / off_plane if off_plane else 0.,
                rms_residual_m=math.sqrt(math.fsum(d*d for d in residuals) / matched) if matched else None,
                max_residual_m=max(residuals) if matched else None)


def surface_candidates(parts, region_maps, *, check=lambda: None):
    """Measure up to three offsets per world axis using the indexed analyzer's region maps.

    Coverage uses all off-plane distinct positions referenced by valid faces as its
    denominator. Positive observations require an opposite-side, unique reciprocal
    match. Coincident source indices, material/UV boundaries and nonmatching points
    retain their original identity. Sampling does not prove triangle or continuous-
    surface symmetry. Multiple supported offsets can describe repeated local details.
    """
    check()
    work = _Work(check)
    points, occurrences = _used_positions(parts, region_maps, work)
    rows = [dict(axis=axis, status='NOT_MEASURED_NO_SURFACE', scope='VALID_SURFACE_UNIQUE_WORLD_XYZ',
                 source_vertex_occurrences=occurrences, unique_positions=len(points),
                 coincident_occurrences=occurrences-len(points), tolerance_m=None,
                 tolerance_fraction_of_bounds_diagonal=None, tolerance_scale_m=None,
                 tolerance_fraction_of_scale=RELATIVE_TOLERANCE, fit_positions=0,
                 fit_domain='WITHIN_4_MEDIAN_RADII_OF_COORDINATE_MEDIAN',
                 transverse_grid_per_dimension=SLICE_GRID, unique_position_probe_limit=MAX_PROBED_POSITIONS,
                 index_correspondence='NOT_ESTABLISHED', unmatched_policy='PRESERVE',
                 multiple_supported_offsets=False, candidates=[]) for axis in AXES]
    if not points:
        return rows
    low = tuple(min(point[i] for point in points) for i in range(3))
    extents = tuple(max(point[i] for point in points) - low[i] for i in range(3))
    diagonal = math.hypot(*extents)
    if not math.isfinite(diagonal) or diagonal <= 0:
        return rows
    center, local, fitted, fit_bounds, scale = _fit_domain(points, diagonal, work)
    tolerance = scale * RELATIVE_TOLERANCE
    if tolerance <= 0:
        return rows
    lookup = PositionLookup(local, tolerance, work.step) if len(points) <= MAX_PROBED_POSITIONS else None
    for axis, row in enumerate(rows):
        check()
        row.update(tolerance_m=tolerance, tolerance_scale_m=scale,
                   tolerance_fraction_of_bounds_diagonal=tolerance / diagonal, fit_positions=len(fitted))
        row['status'] = 'MEASURED' if lookup is not None else 'NOT_MEASURED_POSITION_LIMIT'
        bbox = (low[axis] - center[axis]) + extents[axis] * .5
        for offset, methods, votes in _offsets(fitted, axis, bbox, fit_bounds, tolerance, work):
            candidate = dict(offset_m=center[axis] + offset, methods=methods, slice_votes=votes)
            if lookup is None:
                candidate.update(status='NOT_MEASURED_POSITION_LIMIT', center_positions=None,
                                 off_plane_positions=None, reciprocal_pairs=None, matched_off_plane_positions=None,
                                 unmatched_positions=None, ambiguous_positions=None, dense_positions=None,
                                 off_plane_coverage=None, rms_residual_m=None, max_residual_m=None)
            else:
                candidate.update(_assess(local, lookup, axis, offset, tolerance, work))
            row['candidates'].append(candidate)
        row['multiple_supported_offsets'] = sum(bool(c['reciprocal_pairs']) for c in row['candidates']) > 1
    check()
    return rows

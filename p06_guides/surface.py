"""Continuous orthographic triangle hits and Maya-convention periodic cubic guide sampling."""

import math
from collections import defaultdict
from fractions import Fraction
from heapq import nsmallest
from numbers import Real

import numpy as np


MAX_TRIANGLES = 150_000
MAX_VERTICES = 100_000
MAX_INDEX_ENTRIES = 4_000_000
MAX_BUCKET = 16_384
MAX_VERIFICATION_TESTS = 16_000_000
MAX_EVIDENCE = 16
MAX_SAMPLES = 16_384
MAX_CVS = 256
CELL_PX = 12


def _require(test, code):
    if not test:
        raise ValueError("HOLD_" + code)


def _exact_orient(a, b, q):
    """Fallback for indeterminate signs of a binary64 projected edge determinant."""
    ax, ay = map(Fraction.from_float, map(float, a))
    bx, by = map(Fraction.from_float, map(float, b))
    x, y = map(Fraction.from_float, map(float, q))
    return (ax - x) * (by - y) - (ay - y) * (bx - x)


def _signed(a):
    return (a > 0) - (a < 0)


class RaySurface:
    """Index all view-facing opaque triangles, retaining separate primitive occurrences.

    Pass the accepted P06 opaque materials and Camera. UV means continuous view pixels from
    the upper-left corner. The ray starts on the plane through the largest projected depth
    of any indexed drawable triangle intersecting the view rectangle.
    """

    def __init__(self, parts, materials, camera, *, check=lambda: None):
        check()
        self.camera = camera
        self.front_depth_m = None
        self.refs = []
        self.indices = []
        self.face_counts = {}
        self.bins = defaultdict(list)
        projected_rows, world_rows = [], []
        entries = face_count = vertex_count = 0
        part_ids = set()
        w, h = camera.width, camera.height
        for part in parts:
            check()
            pid = part["id"]
            _require(isinstance(pid, str) and pid not in part_ids, "RAY_PART")
            part_ids.add(pid)
            points = np.asarray(part["positions"], dtype=np.float64)
            triangles = np.asarray(part["triangles"])
            face_count += len(triangles)
            vertex_count += len(points)
            self.face_counts[pid] = len(triangles)
            _require(face_count <= MAX_TRIANGLES and vertex_count <= MAX_VERTICES, "RAY_INPUT_LIMIT")
            if not len(triangles):
                continue
            _require(points.ndim == 2 and points.shape[1] == 3 and np.isfinite(points).all()
                     and np.max(np.abs(points), initial=0) <= 1e12
                     and triangles.ndim == 2 and triangles.shape[1] == 3 and triangles.dtype.kind in "ui"
                     and triangles.min() >= 0 and triangles.max() < len(points), "RAY_GEOMETRY")
            material = part.get("material")
            _require(material is None or material in materials, "RAY_MATERIAL")
            double_sided = materials[material].double_sided if material in materials else False
            reflected = part.get("is_reflected", False)
            _require(type(double_sided) is bool and type(reflected) is bool, "RAY_SIDEDNESS")
            projected = camera.project(points)
            _require(np.isfinite(projected).all(), "RAY_PROJECTION")
            p = projected[triangles]
            ax, bx, cx = p[:, :, 0].T
            ay, by, cy = p[:, :, 1].T
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            visible = abs(den) >= 1e-12
            if not double_sided:
                visible &= (den > 0) == reflected
            lo = np.min(p[:, :, :2], axis=1)
            hi = np.max(p[:, :, :2], axis=1)
            visible &= (hi[:, 0] >= 0) & (lo[:, 0] <= w) & (hi[:, 1] >= 0) & (lo[:, 1] <= h)
            for i, f in enumerate(np.flatnonzero(visible)):
                if i % 128 == 0:
                    check()
                x0, y0 = (np.maximum(lo[f], 0) // CELL_PX).astype(int)
                x1, y1 = (np.minimum(hi[f], (w, h)) // CELL_PX).astype(int)
                entries += (x1 - x0 + 1) * (y1 - y0 + 1)
                _require(entries <= MAX_INDEX_ENTRIES, "RAY_SPATIAL_LIMIT")
                key = len(self.refs)
                self.refs.append((pid, int(f)))
                self.indices.append(tuple(map(int, triangles[f])))
                world_rows.append(points[triangles[f]])
                projected_rows.append(p[f])
                for y in range(y0, y1 + 1):
                    for x in range(x0, x1 + 1):
                        self.bins[x, y].append(key)
        self.screen = np.asarray(projected_rows, dtype=np.float64).reshape(-1, 3, 3)
        self.world = np.asarray(world_rows, dtype=np.float64).reshape(-1, 3, 3)
        if len(self.refs):
            self.front_depth_m = float(self.screen[:, :, 2].max())
        self.bins = {cell: np.asarray(ids, dtype=np.intp) for cell, ids in self.bins.items()}
        check()

    def approved_faces(self, approved, *, check=lambda: None):
        """Freeze and validate source ownership once for a multi-sample verification."""
        _require(isinstance(approved, (set, frozenset)) and len(approved) <= MAX_TRIANGLES, "RAY_APPROVAL")
        scope = frozenset(approved)
        for i, ref in enumerate(scope):
            if i % 1024 == 0:
                check()
            _require(type(ref) is tuple and len(ref) == 2 and type(ref[0]) is str and ref[0] in self.face_counts
                     and type(ref[1]) is int and 0 <= ref[1] < self.face_counts[ref[0]], "RAY_APPROVAL")
        return scope

    def _intersections(self, bucket, uv, check):
        screen = self.screen[bucket, :, :2]
        delta = screen - uv
        x, y = delta[:, :, 0], delta[:, :, 1]
        # Numerators in source vertex order. Near a floating-point cancellation, determine the
        # exact side of the edge in the projected binary64 coordinates, including exact zero.
        first = x[:, (1, 2, 0)] * y[:, (2, 0, 1)]
        second = y[:, (1, 2, 0)] * x[:, (2, 0, 1)]
        nums = first - second
        signs = np.sign(nums)
        uncertain = np.abs(nums) <= (8 * np.finfo(np.float64).eps) * (np.abs(first) + np.abs(second))
        for i, (row, col) in enumerate(zip(*np.nonzero(uncertain))):
            if i % 128 == 0:
                check()
            det = _exact_orient(screen[row, (col + 1) % 3], screen[row, (col + 2) % 3], uv)
            nums[row, col] = float(det)
            signs[row, col] = _signed(det)
        inside = ((signs >= 0).all(axis=1) | (signs <= 0).all(axis=1)) & (signs != 0).any(axis=1)
        ids = bucket[inside]
        nums = nums[inside]
        if not len(ids):
            return ids, nums, nums.astype(bool), np.empty(0)
        weights = nums / nums.sum(axis=1)[:, None]
        # Add weighted depth differences to a common vertex depth to avoid unnecessary loss
        # of precision on translated geometry.
        z = self.screen[ids, :, 2]
        depths = z[:, 0] + weights[:, 1] * (z[:, 1] - z[:, 0]) + weights[:, 2] * (z[:, 2] - z[:, 0])
        depths = np.clip(depths, z.min(axis=1), z.max(axis=1))
        return ids, weights, signs[inside] == 0, depths

    def _shared_edge(self, ids, zeros):
        if len(ids) != 2:
            return None
        edges = []
        for key, zero in zip(ids, zeros):
            possibilities = {}
            for opposite in np.flatnonzero(zero):
                a, b = (opposite + 1) % 3, (opposite + 2) % 3
                ends = sorted((tuple(self.world[key, a]), tuple(self.world[key, b])))
                possibilities[tuple(ends)] = (self.screen[key, a, :2], self.screen[key, b, :2],
                                               self.screen[key, opposite, :2], [self.indices[key][a], self.indices[key][b]])
            edges.append(possibilities)
        common = edges[0].keys() & edges[1].keys()
        if len(common) != 1:
            return None
        segment, = common
        a, b, first, _ = edges[0][segment]
        other = edges[1][segment][2]
        # Opposite interiors allow a common seam. Stacked duplicates and folded-over
        # coincident boundaries on the same side remain ambiguous.
        if _signed(_exact_orient(a, b, first)) * _signed(_exact_orient(a, b, other)) != -1:
            return None
        members = []
        for key, choices in zip(ids, edges):
            pid, face = self.refs[key]
            members.append({"part": pid, "face": face, "vertex_indices": sorted(choices[segment][3])})
        members.sort(key=lambda m: (m["part"], m["face"]))
        indexed = members[0]["part"] == members[1]["part"] and members[0]["vertex_indices"] == members[1]["vertex_indices"]
        return {"kind": "SHARED_INDEXED_EDGE" if indexed else "EXACT_COINCIDENT_EDGES", "members": members}

    def hit(self, uv, approved, *, check=lambda: None):
        check()
        point = np.asarray(uv, dtype=np.float64)
        _require(point.shape == (2,) and np.isfinite(point).all() and isinstance(approved, (set, frozenset)),
                 "RAY_QUERY")
        result = {"uv": point.tolist(), "front_depth_m": self.front_depth_m,
                  "contender_count": 0, "evidence_complete": True, "evidence": []}
        if not (0 <= point[0] <= self.camera.width and 0 <= point[1] <= self.camera.height):
            return {**result, "status": "OUTSIDE_VIEW"}
        bucket = self.bins.get(tuple((point // CELL_PX).astype(int)))
        if bucket is None:
            return {**result, "status": "NO_HIT"}
        _require(len(bucket) <= MAX_BUCKET, "RAY_BUCKET_LIMIT")
        ids, weights, zeros, depths = self._intersections(bucket, point, check)
        if not len(ids):
            return {**result, "status": "NO_HIT"}
        front = float(depths.max())
        depth_window = 1e-10 + 2e-14 * max(1.0, abs(front))
        nearest = front - depths <= depth_window
        ids, weights, zeros, depths = ids[nearest], weights[nearest], zeros[nearest], depths[nearest]
        order = nsmallest(MAX_EVIDENCE, range(len(ids)), key=lambda i: self.refs[ids[i]])
        result.update(contender_count=len(ids), evidence_complete=len(ids) <= MAX_EVIDENCE,
                      frontmost_depth_m=front, depth_tie_tolerance_m=depth_window)
        for i in order:
            key = ids[i]
            pid, face = self.refs[key]
            tri = self.world[key]
            world = tri[0] + weights[i, 1] * (tri[1] - tri[0]) + weights[i, 2] * (tri[2] - tri[0])
            result["evidence"].append({"part": pid, "face": face, "vertex_indices": list(self.indices[key]),
                                       "barycentric": weights[i].tolist(), "world_m": world.tolist(),
                                       "depth_m": float(depths[i]), "ray_distance_m": self.front_depth_m - float(depths[i]),
                                       "approved": (pid, face) in approved})
        seam = self._shared_edge(ids, zeros) if len(ids) == 2 else None
        if len(ids) > 1 and seam is None:
            return {**result, "status": "AMBIGUOUS_DEPTH"}
        if not all(self.refs[key] in approved for key in ids):
            return {**result, "status": "UNAPPROVED"}
        representative = result["evidence"][0]
        return {**result, "status": "HIT", "shared_edge": seam is not None, "edge_evidence": seam, "world_m": representative["world_m"],
                "depth_m": representative["depth_m"], "ray_distance_m": self.front_depth_m - representative["depth_m"]}


def _basis(parameters, count, derivative):
    u = np.remainder(parameters, count)
    k = np.floor(u).astype(np.intp)
    t = u - k
    if derivative == 0:
        weights = ((1 - t)**3 / 6, (3*t**3 - 6*t*t + 4) / 6,
                   (-3*t**3 + 3*t*t + 3*t + 1) / 6, t**3 / 6)
    elif derivative == 1:
        weights = (-(1 - t)**2 / 2, (3*t*t - 4*t) / 2, (-3*t*t + 2*t + 1) / 2, t*t / 2)
    else:
        weights = (1 - t, 3*t - 2, 1 - 3*t, t)
    return (k[..., None] + np.arange(4)) % count, np.stack(weights, axis=-1)


def basis_matrix(parameters, cv_count, *, derivative=0):
    """Dense design matrix for the same four local Maya-convention basis functions."""
    params = np.asarray(parameters, dtype=np.float64)
    _require(type(cv_count) is int and 4 <= cv_count <= MAX_CVS and params.ndim == 1
             and len(params) <= MAX_SAMPLES + 1 and np.isfinite(params).all()
             and type(derivative) is int and derivative in (0, 1, 2), "CUBIC_BASIS")
    ids, weights = _basis(params, cv_count, derivative)
    matrix = np.zeros((len(params), cv_count))
    matrix[np.arange(len(params))[:, None], ids] = weights
    return matrix


def evaluate_periodic(cvs, parameters, *, derivative=0):
    """Maya degree three, N unique CVs plus first three repeated, knots -2 through N+2.

    Domain [0,N] with wrap. On integer span k the basis weights P[k] through P[k+3].
    Derivatives are with respect to the Maya parameter in knot spans.
    """
    points = np.asarray(cvs, dtype=np.float64)
    params = np.asarray(parameters, dtype=np.float64)
    _require(points.ndim == 2 and points.shape[1] == 3 and 4 <= len(points) <= MAX_CVS
             and np.isfinite(points).all() and np.isfinite(params).all() and params.size <= MAX_SAMPLES + 1
             and type(derivative) is int and derivative in (0, 1, 2), "CUBIC_INPUT")
    ids, weights = _basis(params, len(points), derivative)
    # Use the partition of unity (or zero derivative sum) to evaluate near translated geometry.
    origin = points[ids[..., 1]]
    local = points[ids] - origin[..., None, :]
    value = np.sum(weights[..., None] * local, axis=-2)
    return value + origin if derivative == 0 else value


def fit_periodic(targets_world_m, cv_count, *, parameters=None, regularization=1e-4, check=lambda: None):
    """Fit ordered observations, omitting the repeated endpoint, with cyclic second-difference regularization."""
    check()
    data = np.asarray(targets_world_m, dtype=np.float64)
    _require(type(cv_count) is int and 4 <= cv_count <= MAX_CVS and data.ndim == 2 and data.shape[1] == 3
             and cv_count <= len(data) <= MAX_SAMPLES and len(data) * cv_count**2 <= 160_000_000
             and np.isfinite(data).all() and not np.array_equal(data[0], data[-1])
             and isinstance(regularization, Real) and not isinstance(regularization, bool)
             and math.isfinite(regularization) and regularization >= 0,
             "CURVE_FIT_INPUT")
    params = (np.arange(len(data)) * (cv_count / len(data)) if parameters is None
              else np.asarray(parameters, dtype=np.float64))
    _require(params.shape == (len(data),) and np.isfinite(params).all() and np.all(np.diff(params) > 0)
             and params[0] >= 0 and params[-1] < cv_count, "CURVE_FIT_PARAMETERS")
    basis = basis_matrix(params, cv_count)
    origin = data[0]
    targets = data - origin
    if regularization:
        identity = np.eye(cv_count)
        difference = np.roll(identity, 1, axis=1) - 2 * identity + np.roll(identity, -1, axis=1)
        penalty = float(regularization) * (len(data) / cv_count)
        _require(math.isfinite(penalty), "CURVE_FIT_INPUT")
        basis = np.vstack((basis, math.sqrt(penalty) * difference))
        targets = np.vstack((targets, np.zeros((cv_count, 3))))
    check()
    result, _, rank, _ = np.linalg.lstsq(basis, targets, rcond=None)
    check()
    _require(rank == cv_count and np.isfinite(result).all(), "CURVE_FIT_RANK")
    return result + origin


def verify_periodic(surface, cvs, approved, *, samples_per_span=16, max_distance_m, check=lambda: None):
    """Verify discrete samples of the evaluated spline against the true front triangle hit."""
    check()
    points = np.asarray(cvs, dtype=np.float64)
    _require(points.ndim == 2 and points.shape[1] == 3 and 4 <= len(points) <= MAX_CVS, "CUBIC_INPUT")
    count = len(points)
    _require(type(samples_per_span) is int and samples_per_span >= 2 and count * samples_per_span <= MAX_SAMPLES
             and isinstance(max_distance_m, Real) and not isinstance(max_distance_m, bool)
             and math.isfinite(max_distance_m) and max_distance_m >= 0,
             "CURVE_SAMPLE_PROFILE")
    params = np.arange(count * samples_per_span) / samples_per_span
    xyz = evaluate_periodic(points, params)
    tangents = evaluate_periodic(points, params, derivative=1)
    projected = surface.camera.project(xyz)
    _require(np.isfinite(projected).all() and np.isfinite(tangents).all(), "CURVE_PROJECTION")
    speeds = np.linalg.norm(tangents, axis=1)
    uv = projected[:, :2] - projected[0, :2]
    area_px2 = float(0.5 * np.sum(uv[:, 0] * np.roll(uv[:, 1], -1) - uv[:, 1] * np.roll(uv[:, 0], -1)))
    span = float(np.linalg.norm(np.ptp(points, axis=0)))
    degenerate = (span == 0 or speeds.min() <= 1e-12 * span / count
                  or abs(area_px2) <= 1e-12 * float(np.ptp(uv, axis=0) @ np.ptp(uv, axis=0)))
    scope = surface.approved_faces(approved, check=check)
    samples = []
    failures = {}
    maximum = None
    tests = 0
    for i, (parameter, world, screen) in enumerate(zip(params, xyz, projected)):
        if i % 64 == 0:
            check()
        if 0 <= screen[0] <= surface.camera.width and 0 <= screen[1] <= surface.camera.height:
            bucket = surface.bins.get(tuple((screen[:2] // CELL_PX).astype(int)))
            tests += 0 if bucket is None else len(bucket)
        _require(tests <= MAX_VERIFICATION_TESTS, "RAY_VERIFICATION_LIMIT")
        hit = surface.hit(screen[:2], scope, check=check)
        signed = distance = None
        status = hit["status"]
        if status == "HIT":
            signed = float(screen[2] - hit["depth_m"])
            distance = abs(signed)
            maximum = distance if maximum is None else max(maximum, distance)
            status = "PASS" if distance <= max_distance_m else "DISTANCE_EXCEEDED"
        if status != "PASS":
            failures[status] = failures.get(status, 0) + 1
        samples.append({"parameter": float(parameter), "curve_world_m": world.tolist(), "hit": hit, "status": status,
                        "distance_m": distance, "signed_depth_error_m": signed})
    if degenerate:
        failures["DEGENERATE_SAMPLED_LOOP"] = 1
    seam_gaps = [float(np.linalg.norm(np.diff(evaluate_periodic(points, [0, count], derivative=d), axis=0)))
                 for d in range(3)]
    check()
    return {"status": "HOLD" if failures else "PASS", "failures": failures, "samples": samples,
            "samples_per_span": samples_per_span, "sample_count": len(samples), "parameter_domain": [0, count],
            "distance_limit_m": max_distance_m, "max_observed_distance_m": maximum,
            "camera_direction": surface.camera.direction, "front_plane_depth_m": surface.front_depth_m,
            "signed_projected_area_px2": area_px2, "min_sampled_speed_m_per_span": float(speeds.min()),
            "seam_position_gap_m": seam_gaps[0], "seam_tangent_gap_m_per_span": seam_gaps[1],
            "seam_second_derivative_gap_m_per_span2": seam_gaps[2],
            "scope": "Evaluated samples across each cubic span. Distance is along the unit orthographic camera ray. "
                     "Continuous surface contact and inter-sample intersections remain unverified."}

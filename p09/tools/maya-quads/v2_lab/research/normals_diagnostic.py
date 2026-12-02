"""Trace Maya normal assignment for held Hybrid V2 meshes without modifying V1."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math
import sys

import benchmark as bench
import hybrid_benchmark as hybrid
from v2_lab.hybrid_pairing import hybrid_matching
from v2_lab.quad_pairing import pair_map


RUN = bench.RUN / 'normals'
CASES = ('tapered_limb', 'curved_joint', 'mixed', 'maya_sphere', 'maya_torus', 'grid')
TRIALS = ('original', 'trace_original', 'complete_normal_groups', 'complete_vertices',
          'shared_vertex_setter', 'shared_restore_locks', 'all_corners')
TOLERANCE = 1e-5


@dataclass(frozen=True)
class Corner:
    normal_id: int
    direction: tuple
    locked: bool


def face_addresses(faces):
    return [(face, vid) for face, vertices in enumerate(faces) for vid in vertices]


def capture(fn, faces):
    _, ids = fn.getNormalIds()
    normals = fn.getNormals()
    keys = face_addresses(faces)
    if len(ids) != len(keys):
        raise ValueError('Maya returned a different number of corner addresses')
    return {key: Corner(i, tuple(normals[i]), fn.isNormalLocked(i)) for key, i in zip(keys, ids)}


def mapped_corners(source, rows):
    expected = {}
    for out_face, ((vertices, _), corner_refs) in enumerate(zip(rows, bench.ms._corner_map(source, rows))):
        for vertex, (face, slot) in zip(vertices, corner_refs):
            normal_id = source.normal_ids[face][slot]
            normal = tuple(source.normals[normal_id])
            expected[out_face, vertex] = Corner(normal_id, normal, source.locked[normal_id])
    return expected


def angle(left, right):
    product = math.hypot(*left) * math.hypot(*right)
    if not product:
        return None
    dot = sum(a * b for a, b in zip(left, right)) / product
    return math.degrees(math.acos(max(-1, min(1, dot))))


def differences(expected, measured, submitted=()):
    changes = [(math.dist(row.direction, measured[k].direction), k) for k, row in expected.items()]
    wrong = sorted((entry for entry in changes if entry[0] > TOLERANCE), reverse=True)
    lock = Counter((row.locked, measured[k].locked) for k, row in expected.items())
    return dict(corners=len(changes), outside_tolerance=len(wrong),
                outside_submitted=sum(key in submitted for _, key in wrong),
                outside_unsubmitted=sum(key not in submitted for _, key in wrong),
                max_delta=max((delta for delta, _ in changes), default=0),
                max_angle_deg=max((angle(expected[key].direction, measured[key].direction) or 0
                                   for _, key in wrong), default=0),
                locked=sum(row.locked for row in measured.values()),
                newly_locked=lock[False, True], unexpectedly_unlocked=lock[True, False],
                normal_slots=len({value.normal_id for value in measured.values()}))


def average_model(fn, faces, corners):
    points = fn.getPoints()
    face_normals = [fn.getPolygonNormal(index) for index in range(len(faces))]
    iterator = bench.om.MItMeshPolygon(fn.dagPath())
    face_areas = {}
    while not iterator.isDone():
        face_areas[iterator.index()] = iterator.getArea()
        iterator.next()
    norms_by_slot = defaultdict(list)
    for index, row in enumerate(faces):
        for slot, vid in enumerate(row):
            key = index, vid
            normal = corners[key]
            if normal.locked:
                continue
            point = points[vid]
            previous = points[row[slot - 1]] - point
            following = points[row[(slot + 1) % len(row)]] - point
            if previous.length() and following.length():
                norms_by_slot[normal.normal_id].append((face_normals[index], previous.angle(following),
                                                        face_areas[index], normal))
    measured = {'maya_method': bench.cmds.getAttr(fn.fullPathName() + '.vertexNormalMethod')}
    for kind in ('uniform', 'angle_weighted', 'area_weighted', 'angle_area_weighted'):
        distances = []
        for samples in norms_by_slot.values():
            observed = samples[0][3]
            computed = bench.om.MVector()
            for vector, radians, area, _ in samples:
                weight = (radians if 'angle' in kind else 1) * (area if 'area' in kind else 1)
                computed += vector * weight
            distances.append(math.dist(tuple(computed.normal()), observed.direction))
        measured[kind] = {'slots': len(distances), 'match_within_tolerance': sum(d <= TOLERANCE for d in distances),
                          'max_delta': max(distances, default=0)}
    return measured


class SurfaceTrace:
    def __init__(self, target, faces, expected, mode):
        self.target, self.faces, self.expected, self.mode = target, faces, expected, mode
        self.trace = {}

    def __getattr__(self, name):
        return getattr(self.target, name)

    def updateSurface(self):
        self.target.updateSurface()
        current = capture(self.target, self.faces)
        self.trace['after_restore_smoothing'] = differences(self.expected, current)
        self.trace['target_unlocked_average_model'] = average_model(self.target, self.faces, current)

    def setFaceVertexNormals(self, vectors, face_ids, vertex_ids):
        requested = dict(zip(zip(face_ids, vertex_ids), vectors))
        before = capture(self.target, self.faces)
        touched_vertices = {vid for _, vid in requested}
        touched_slots = {before[key].normal_id for key in requested}
        addresses_by_vertex = defaultdict(list)
        for key in before:
            addresses_by_vertex[key[1]].append(key)

        values = set(requested)
        if self.mode == 'complete_normal_groups':
            values.update(key for key, corner in before.items() if corner.normal_id in touched_slots)
        elif self.mode in ('complete_vertices', 'shared_vertex_setter', 'shared_restore_locks'):
            values.update(key for key in before if key[1] in touched_vertices)
        elif self.mode == 'all_corners':
            values.update(before)

        shared_assignments = {}
        if self.mode in ('shared_vertex_setter', 'shared_restore_locks'):
            for vid in sorted(touched_vertices):
                slots = addresses_by_vertex[vid]
                first = self.expected[slots[0]].direction
                if (len({before[key].normal_id for key in slots}) == 1 and
                        all(math.dist(first, self.expected[key].direction) <= TOLERANCE for key in slots)):
                    shared_assignments[vid] = bench.om.MVector(*first)
                    values.difference_update(slots)
            if shared_assignments:
                self.target.setVertexNormals(list(shared_assignments.values()), list(shared_assignments))

        if self.mode == 'trace_original':
            self.target.setFaceVertexNormals(vectors, face_ids, vertex_ids)
        elif values:
            entries = sorted(values)
            result_vectors = [bench.om.MVector(*self.expected[key].direction) for key in entries]
            fs, vs = [i for i, _ in entries], [v for _, v in entries]
            self.target.setFaceVertexNormals(result_vectors, fs, vs)

        if self.mode == 'shared_restore_locks':
            bake = capture(self.target, self.faces)
            try_unlock = [key for key, row in self.expected.items() if not row.locked and bake[key].locked]
            self.trace['try_restore_lock_count'] = len(try_unlock)
            if try_unlock:
                self.target.unlockFaceVertexNormals([i for i, _ in try_unlock], [v for _, v in try_unlock])
                self.target.updateSurface()

        after = capture(self.target, self.faces)
        assigned = values | {key for key in before if key[1] in shared_assignments}
        unsubmitted_drift = [key for key, old in before.items() if key not in assigned and
                             math.dist(old.direction, self.expected[key].direction) <= TOLERANCE and
                             math.dist(after[key].direction, self.expected[key].direction) > TOLERANCE]
        face_projection = {key: tuple(self.target.getPolygonNormal(key[0])) for key in unsubmitted_drift}
        regrouped = defaultdict(set)
        for key, old in before.items():
            regrouped[old.normal_id].add(after[key].normal_id)
        self.trace.update(v1_submitted=len(requested), actually_assigned_corners=len(assigned),
                          shared_vertices_assigned=len(shared_assignments),
                          originally_matching_unsubmitted_drifted=len(unsubmitted_drift),
                          unsubmitted_drift_same_vertex=sum(key[1] in touched_vertices for key in unsubmitted_drift),
                          unsubmitted_drift_same_slot=sum(before[k].normal_id in touched_slots for k in unsubmitted_drift),
                          unsubmitted_drift_became_polygon_normal=sum(math.dist(after[k].direction, face_projection[k])
                                                                     <= TOLERANCE for k in unsubmitted_drift),
                          prior_slots_that_split=sum(len(slots) > 1 for slots in regrouped.values()),
                          after_assignment=differences(self.expected, after, assigned))
        self.trace['after_assignment_unlocked_model'] = average_model(self.target, self.faces, after)
        self.trace['worst_corners'] = [dict(face=k[0], vertex=k[1], submitted=k in assigned,
                                           source=self.expected[k].direction, before=before[k].direction,
                                           after=after[k].direction, normal_id_before=before[k].normal_id,
                                           normal_id_after=after[k].normal_id, locked_after=after[k].locked,
                                           delta=math.dist(after[k].direction, self.expected[k].direction))
                                       for k in sorted(after, key=lambda k: math.dist(
                                               after[k].direction, self.expected[k].direction), reverse=True)[:5]]


def build_trial(mode, source, pairs, baseline, truth, protected, loops):
    cmds, ms = bench.cmds, bench.ms
    node = cmds.createNode('transform', name=f'normalTrial_{mode}')
    stage = 'BUILD'
    observed = {}
    try:
        cmds.xform(node, worldSpace=True, matrix=list(source.path.inclusiveMatrix()))
        before_rows = ms._plan(source, pairs)
        fn, rows = ms._build_surface(node, source, before_rows)
        observed['build'] = dict(proposed_pairs=sum(len(owners) == 2 for _, owners in before_rows),
                                 rebuilt_pairs=ms._check_edges(source, fn, rows),
                                 unchanged_tessellation=True)
        faces = [face for face, _ in rows]
        expected = mapped_corners(source, rows)
        observed['before_transfer'] = differences(expected, capture(fn, faces))
        stage = 'TRANSFER'
        trace = SurfaceTrace(fn, faces, expected, mode)
        observed['trace'] = trace.trace
        ms._transfer(source, fn if mode == 'original' else trace, rows)
        stage = 'LIVE_READBACK'
        output = bench.first_mesh(node)
        observed['after_transfer'] = differences(expected, capture(fn, faces))
        observed['invariants'] = bench.measure(output, source, baseline, truth, protected, loops)
        assert observed['invariants']['invariants_pass']
        observed['status'] = 'PASS'
        return observed, (output, rows)
    except (AssertionError, RuntimeError, ValueError) as error:
        if cmds.objExists(node):
            cmds.delete(node)
        observed.update(status='HOLD', first_fail=stage, error=str(error))
        return observed, None


def normals_without_baking(source, result):
    cmds, ms = bench.cmds, bench.ms
    if any(source.locked):
        return {'status': 'NOT_APPLICABLE', 'reason': 'source has explicitly locked normals'}
    if len(result.selected) > 128:
        return {'status': 'NOT_APPLICABLE', 'reason': 'single-pair probe limit exceeded'}

    def fits(chosen):
        node = cmds.createNode('transform', name='normalProbe#')
        try:
            paired = pair_map(chosen, result.candidates)
            target, rows = ms._build_surface(node, source, ms._plan(source, paired))
            restored = ms._check_edges(source, target, rows)
            indices = list(range(target.numEdges))
            flags = [source.edges[ms._edge(*target.getEdgeVertices(i))][0] for i in indices]
            target.setEdgeSmoothings(indices, flags)
            target.cleanupEdgeSmoothing()
            target.updateSurface()
            changed = differences(mapped_corners(source, rows), capture(target, [face for face, _ in rows]))
            return restored == len(chosen) and not (changed['outside_tolerance'] or changed['locked'])
        finally:
            cmds.delete(node)

    if not fits(set()):
        return {'status': 'HOLD', 'reason': 'unchanged topology base control gave a difference'}
    if fits(result.selected):
        return {'status': 'PASS', 'submitted': len(result.selected), 'individually_safe': None,
                'subset_rechecked': len(result.selected)}
    isolated = {key for key in sorted(result.selected) if fits({key})}
    joint = fits(isolated)
    return {'status': ('PASS' if isolated else 'NO_SAFE_PAIR') if joint else 'HOLD',
            'submitted': len(result.selected),
            'individually_safe': len(isolated), 'subset_rechecked': len(isolated) if joint else None}


def inspect(name):
    cmds, ms = bench.cmds, bench.ms
    shape, truth, protected = hybrid.fixture(name)
    source = ms._Source(shape)
    baseline = bench.address_state(shape)
    adjacent, eligible, loops, _, _ = bench.gates(source)
    result = hybrid_matching(source, eligible, loops)
    pairs = pair_map(result.selected, result.candidates)
    observed = dict(adjacency=len(adjacent), corner_compatible=len(eligible), tessellation_safe=len(loops),
                    hybrid_selected=len(result.selected), options_rejected=result.rejected,
                    source_normal_model=average_model(source.fn, source.faces, capture(source.fn, source.faces)),
                    methods={})
    if truth is not None:
        observed['authored'] = dict(correct=len(result.selected & truth), wrong=len(result.selected - truth),
                                   hold=len(truth - result.selected))
    outputs = {}
    for mode in TRIALS:
        observed['methods'][mode], outputs[mode] = build_trial(mode, source, pairs, baseline, truth, protected, loops)
    observed['strict_unlocked_probe'] = normals_without_baking(source, result)
    assert bench.address_state(shape) == baseline
    pathname = RUN / f'{name}.mb'
    bench.save(pathname)
    cmds.file(str(pathname), open=True, force=True, executeScriptNodes=False)
    assert bench.address_state(shape) == baseline
    source = ms._Source(shape)
    for mode, value in outputs.items():
        if not value:
            continue
        output, rows = value
        target = ms._Source(output)
        reenacted = bench.measure(output, source, baseline, truth, protected, loops)
        report = observed['methods'][mode]
        report['readback'] = {'normal_proof': differences(mapped_corners(source, rows), capture(target.fn, target.faces)),
                              'invariants': reenacted['invariants_pass'],
                              'same': reenacted == report['invariants']}
        target.fn.setPoints(target.fn.getPoints())
        target.fn.updateSurface()
        report['readback']['after_recompute'] = differences(mapped_corners(source, rows),
                                                            capture(target.fn, target.faces))
    observed['scene'] = {'name': pathname.name, 'sha256': bench.sha(pathname)}
    return observed


def main(cases):
    RUN.mkdir(exist_ok=True, parents=True)
    wheel = bench.DONORS / 'networkx-3.5-py3-none-any.whl'
    if bench.sha(wheel) != bench.PINS[wheel.name]:
        raise ValueError('Matching donor SHA-256 mismatch')
    sys.path[:0] = [str(bench.REPO / 'tripo-p013'), str(bench.REPO / 'tools/maya-quads'), str(wheel)]
    import maya.standalone
    maya.standalone.initialize()
    try:
        from maya import cmds
        from maya.api import OpenMaya
        import MeshScout_Quads
        from scene_worker import addresses, shading_proof

        bench.cmds, bench.om, bench.ms = cmds, OpenMaya, MeshScout_Quads
        bench.addresses, bench.shading_proof = addresses, shading_proof
        output = {'maya_api': cmds.about(apiVersion=True), 'python': sys.version,
                  'distance_tolerance': TOLERANCE, 'cases': {}}
        for name in cases:
            output['cases'][name] = inspect(name)
            (RUN / 'diagnostic.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    finally:
        maya.standalone.uninitialize()


if __name__ == '__main__':
    main(sys.argv[1:] or CASES + (('actual',) if bench.ACTUAL else ()))

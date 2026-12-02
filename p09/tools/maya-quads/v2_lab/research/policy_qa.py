"""Exercise all manual normal policies, Maya edits, and binary readback."""

import json
from pathlib import Path
import sys

import benchmark as bench
import hybrid_benchmark as hybrid
from v2_lab.hybrid_pairing import hybrid_matching
from v2_lab.quad_pairing import pair_map


HELD = ('tapered_limb', 'curved_joint', 'mixed', 'maya_sphere', 'maya_torus')
OUT = bench.RUN / 'normal-policy'


def attributes(mesh):
    return (mesh.faces, mesh.edges, mesh.uv, mesh.colors, lab.shader_names(mesh),
            tuple(mesh.path.inclusiveMatrix()))


def edit(copy, policy):
    """Move a vertex and verify recalculation or locked state, then undo."""
    ms = lab.ms
    shape = copy.path.fullPathName()
    baseline = lab.source_state(copy)
    protected = attributes(copy)
    final_corner = lab.normal_policy.read_normals(copy)
    vertex = next(v for face in copy.faces if len(face) == 4 for v in face)
    original = copy.points[vertex]
    moved = original + bench.om.MVector(.041, .023, .053)
    bench.cmds.xform(f'{shape}.vtx[{vertex}]', objectSpace=True, translation=(moved.x, moved.y, moved.z))
    changed = ms._Source(shape)
    assert (changed.points[vertex] - original).length() > .01
    assert attributes(changed) == protected
    current = lab.normal_policy.read_normals(changed)
    drift = lab.normal_policy.compare(final_corner, current)
    if policy == lab.NormalPolicy.LOCK:
        assert drift.different == drift.newly_unlocked == 0, drift
    else:
        assert drift.different > 0 and not any(locked for _, locked in current), drift
    bench.cmds.undo()
    assert lab.source_state(ms._Source(shape)) == baseline
    return {'vertex': vertex, 'normals_changed_after_edit': drift.different, 'undo_verified': True}


def case(name):
    cmds, ms = bench.cmds, lab.ms
    shape, truth, protected = hybrid.fixture(name)
    source = ms._Source(shape)
    original = lab.source_state(source)
    cmds.undoInfo(state=True)
    rows = {}
    for policy in lab.NormalPolicy:
        eligible = lab.eligible_edges(source, policy)
        loops = ms._exportable_pairs(source, eligible)
        result = hybrid_matching(source, eligible, loops)
        plan = lab.PlannedCopy(source, eligible, None, set(), result, policy)
        nodes = tuple(cmds.ls(dag=True, long=True))
        try:
            run = lab.build_plan(plan, exact_preview=True)
        except ValueError as error:
            assert tuple(cmds.ls(dag=True, long=True)) == nodes
            rows[policy.value] = {'status': 'HOLD', 'error': str(error), 'planned_pairs': len(result.selected)}
            continue
        assert run['output'], run
        copy = ms._Source(bench.first_mesh(run['output']))
        removed = source.edges.keys() - copy.edges.keys()
        assert removed == result.selected
        maps = ms._plan(source, pair_map(removed, result.candidates))
        metrics = dict(run['shading'])
        record = rows[policy.value] = {'status': 'EDITABLE_RESULT' if policy == lab.NormalPolicy.EDITABLE else 'PASS',
                                       'joined': run['joined'], 'normal_change': metrics,
                                       'hard_edges_preserved': sum(not smooth for smooth, _ in copy.edges.values()),
                                       'mesh': copy.path.fullPathName(), 'maps': maps,
                                       'source_shape': shape}
        record.update(hybrid.loop_metrics(source, copy, truth))
        record['authored_removed'] = len(removed & truth)
        record['wrong_removed'] = len(removed - truth)
        if policy != lab.NormalPolicy.STRICT:
            record['edit'] = edit(copy, policy)

    assert lab.source_state(ms._Source(shape)) == original
    if name in HELD:
        assert rows[lab.NormalPolicy.STRICT]['status'] == 'HOLD' and 'нормал' in rows[lab.NormalPolicy.STRICT]['error']
    else:
        assert rows[lab.NormalPolicy.STRICT]['status'] == 'PASS'
    assert rows[lab.NormalPolicy.LOCK]['status'] == 'PASS', rows[lab.NormalPolicy.LOCK]
    assert rows[lab.NormalPolicy.EDITABLE]['status'] == 'EDITABLE_RESULT', rows[lab.NormalPolicy.EDITABLE]
    output = OUT / f'{name}.mb'
    bench.save(output)
    cmds.file(str(output), open=True, force=True, executeScriptNodes=False)
    source = ms._Source(shape)
    assert lab.source_state(source) == original
    for policy, row in rows.items():
        if row['status'] == 'HOLD':
            continue
        target = ms._Source(row['mesh'])
        joined, change = lab.verify_copy(source, target, row.pop('maps'), lab.NormalPolicy(policy))
        assert joined == row['joined']
        assert change.different == row['normal_change']['different']
        assert abs(change.max_degrees - row['normal_change']['max_degrees']) < 1e-5
        row['readback_verified'] = True
    return {'source_hard_edges': sum(not smooth for smooth, _ in source.edges.values()),
            'artifact': output.name, 'sha256': bench.sha(output), 'modes': rows}


def editable_hard_diagonal_guard():
    shape, diagonals, _ = hybrid.fixture('grid')
    mesh = lab.ms._Source(shape).fn
    ids = list(range(mesh.numEdges))
    mesh.setEdgeSmoothings(ids, [False] * len(ids))
    mesh.cleanupEdgeSmoothing()
    faces = lab.ms._Source(shape).faces
    mesh.lockFaceVertexNormals([i for i, face in enumerate(faces) for _ in face],
                               [vertex for face in faces for vertex in face])
    mesh.updateSurface()
    source = lab.ms._Source(shape)
    strict = lab.eligible_edges(source, lab.NormalPolicy.STRICT)
    editable = lab.eligible_edges(source, lab.NormalPolicy.EDITABLE)
    assert diagonals <= strict.keys() and not editable
    return len(diagonals)


def main(names):
    global lab
    OUT.mkdir(parents=True, exist_ok=True)
    wheel = bench.DONORS / 'networkx-3.5-py3-none-any.whl'
    if bench.sha(wheel) != bench.PINS[wheel.name]:
        raise ValueError('Matching donor hash mismatch')
    sys.path.insert(0, str(wheel))
    import maya.standalone
    maya.standalone.initialize()
    try:
        from maya import cmds
        from maya.api import OpenMaya
        from v2_lab import v2_panel
        lab = v2_panel
        bench.cmds, bench.om, bench.ms = cmds, OpenMaya, lab.ms
        stats = {'maya_api': cmds.about(apiVersion=True), 'cases': {}}
        for name in names:
            stats['cases'][name] = case(name)
        stats['hard_diagonals_rejected_by_editable'] = editable_hard_diagonal_guard()
        (OUT / 'policy-qa.json').write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding='utf-8')
    finally:
        maya.standalone.uninitialize()


if __name__ == '__main__':
    main(sys.argv[1:] or HELD + ('grid', 'protected'))

"""Compare hybrid and earlier V2 selectors with known edge-loop ground truth."""

import json
import math
import sys
from time import perf_counter

import benchmark as bench
from v2_lab.hybrid_pairing import hybrid_matching
from v2_lab.quad_pairing import edge, pair_map, perimeter


RUN = bench.RUN / 'hybrid'
CASES = ('grid', 'tapered_limb', 'curved_joint', 'curved_explicit_normals', 'pole', 'mixed', 'guided_flat',
         'protected', 'nonmanifold', 'skew_holdout', 'pole_holdout', 'maya_sphere', 'maya_torus')


def fixture(name):
    if name == 'skew_holdout':
        bench.cmds.file(new=True, force=True)
        def skew(x, y):
            return (0.63 * x + 0.26 * y + 0.04 * math.sin(0.5 * x * y),
                    y * 0.9 + 0.07 * math.cos(x * 0.8), 0)
        return bench.make_mesh(name, bench.analytic_grid(5, 9, skew))
    if name == 'pole_holdout':
        bench.cmds.file(new=True, force=True)
        points, faces, truth, protected, attrs = bench.pole()
        points = [(x + 0.08 * y * y, 1.42 * y + 0.04 * x * y, 0) for x, y, _ in points]
        return bench.make_mesh(name, (points, faces, truth, protected, attrs))
    if name == 'guided_flat':
        bench.cmds.file(new=True, force=True)
        def flat(x, y):
            return x + 0.19 * y, y, 0
        return bench.make_mesh(name, bench.analytic_grid(5, 5, flat, mixed=True))
    if name in ('maya_sphere', 'maya_torus'):
        bench.cmds.file(new=True, force=True)
        primitive = bench.cmds.polySphere if name == 'maya_sphere' else bench.cmds.polyTorus
        [node, *_] = primitive(subdivisionsX=12, subdivisionsY=8, constructionHistory=False)
        source = bench.ms._Source(bench.first_mesh(node))
        points = [(p.x, p.y, p.z) for p in source.points]
        faces, truth, intentional = [], set(), set()
        for i, face in enumerate(source.faces):
            if len(face) == 3:
                faces.append(face)
                intentional.update(perimeter(face))
            else:
                a, b, c, d = face[1:] + face[:1] if i % 3 == 0 else face
                faces.extend(((a, b, c), (a, c, d)))
                truth.add(edge(a, c))
        bench.cmds.delete(node)
        return bench.make_mesh(name, (points, faces, truth, intentional, []))
    return bench.source_fixture(name)


def quad_links(boundary):
    return {frozenset((a, b)) for a in boundary for b in boundary if not set(a).intersection(b)}


def loop_metrics(source, target, known):
    expected = {frozenset(face) for face in source.faces if len(face) == 3}
    desired_links = set()
    for face in source.faces:
        if len(face) == 4:
            desired_links.update(quad_links(perimeter(face)))
    for diagonal in known:
        a, b = source.edges[diagonal][1]
        fa, fb = source.faces[a], source.faces[b]
        expected.difference_update((frozenset(fa), frozenset(fb)))
        desired_links.update(quad_links(set(perimeter(fa)) ^ set(perimeter(fb))))

    measured_triangles = set()
    measured_links = set()
    for face in target.faces:
        if len(face) == 3:
            measured_triangles.add(frozenset(face))
        elif len(face) == 4:
            measured_links.update(quad_links(perimeter(face)))
    return {'loop_links_correct': len(desired_links & measured_links),
            'loop_links_wrong': len(measured_links - desired_links),
            'loop_links_missed': len(desired_links - measured_links),
            'intentional_triangles': len(expected),
            'intentional_preserved': len(expected & measured_triangles)}


def output_shape(name, shape, source, result):
    cmds, ms = bench.cmds, bench.ms
    if not result.selected:
        return shape
    node = cmds.createNode('transform', name=name)
    try:
        parent = shape.rsplit('|', 1)[0]
        cmds.xform(node, worldSpace=True, matrix=list(source.path.inclusiveMatrix()))
        for pivot in ('rotatePivot', 'scalePivot'):
            value = cmds.xform(parent, query=True, worldSpace=True, **{pivot: True})
            cmds.xform(node, worldSpace=True, preserve=True, **{pivot: value})
        fn, rows = ms._build_surface(node, source, ms._plan(source, pair_map(result.selected, result.candidates)))
        ms._check_edges(source, fn, rows)
        ms._transfer(source, fn, rows)
        return bench.first_mesh(node)
    except Exception:
        cmds.delete(node)
        raise


def compare(name):
    cmds, ms = bench.cmds, bench.ms
    shape, truth, protected = fixture(name)
    source = ms._Source(shape)
    baseline = bench.address_state(shape)
    _, compatible, loops, table, lookup = bench.gates(source)
    cases = {'p013': None, 'topology_influence': None, 'global_matching': None, 'hybrid': {}}
    if protected:
        cases['hybrid_tagged'] = {'keep_edges': protected}
    if name in ('mixed', 'guided_flat'):
        cases['hybrid_guided'] = {'guide_faces': [i for i, face in enumerate(source.faces) if len(face) == 4]}
    if name == 'grid':
        diagonal = min(truth & loops.keys())
        cases['hybrid_marked_region'] = {'remove_diagonals': {diagonal}, 'region_faces': compatible[diagonal]}
    rows = {}
    for method, options in cases.items():
        started = perf_counter()
        row = rows[method] = {}
        try:
            if options is None:
                target, skipped, _ = bench.proposed(method, shape, source, table, lookup)
                row['skipped_components'] = skipped
            else:
                result = hybrid_matching(source, compatible, loops, **options)
                target = output_shape(method, shape, source, result)
                row.update(selected=len(result.selected), rejected=result.rejected,
                           skipped_components=result.skipped_components)
                if method == 'hybrid_marked_region':
                    assert result.selected == options['remove_diagonals']
            row.update(bench.measure(target, source, baseline, truth, protected, loops))
            if truth is not None:
                row.update(loop_metrics(source, ms._Source(target), truth))
            row['mesh'] = target
        except (RuntimeError, ValueError) as error:
            if options is None and cmds.objExists(method):
                cmds.delete(method)
            row['hold'] = str(error)
        row['seconds'] = round(perf_counter() - started, 4)
    assert bench.address_state(shape) == baseline
    filename = RUN / f'{name}.mb'
    bench.save(filename)
    cmds.file(str(filename), open=True, force=True, executeScriptNodes=False)
    assert bench.address_state(shape) == baseline
    source = ms._Source(shape)
    for row in rows.values():
        if 'mesh' in row:
            after = bench.measure(row['mesh'], source, baseline, truth, protected, loops)
            row['readback_same'] = all(row[key] == value for key, value in after.items())
            if truth is not None:
                row['readback_same'] &= all(row[key] == value for key, value in
                                            loop_metrics(source, ms._Source(row['mesh']), truth).items())
    return {'known': len(truth) if truth is not None else None, 'safe_candidates': len(loops),
            'safe_known': len(truth & loops.keys()) if truth is not None else None,
            'sha256': bench.sha(filename), 'methods': rows}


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
        rows = {'maya_api': cmds.about(apiVersion=True), 'python': sys.version, 'cases': {}}
        for name in cases:
            rows['cases'][name] = compare(name)
            (RUN / 'comparison.json').write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding='utf-8')
    finally:
        maya.standalone.uninitialize()


if __name__ == '__main__':
    main(sys.argv[1:] or CASES + (('actual',) if bench.ACTUAL else ()))

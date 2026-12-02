"""Standalone Maya benchmark. Use an empty MAYA_APP_DIR and maya.standalone."""

from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from v2_lab.quad_pairing import candidate_table, edge, global_matching, pair_map, topology_influence

REPO = HERE.parents[3]
DONORS = Path(os.environ.get('MESHSCOUT_V2_DONORS', HERE.parent / 'donors'))
RUN = Path(os.environ.get('MESHSCOUT_V2_QA_DIR', HERE.parent / 'run'))
ACTUAL = os.environ.get('MESHSCOUT_V2_SOURCE_MB')
PINS = {
    'sbtools_tris_to_quads.py': '4ca86dec2eb7aed57f3bf2489bf4d0979b46092ca0ed3015f2aeba1e6d21a801',
    'networkx-3.5-py3-none-any.whl': '0030d386a9a06dee3565298b4a734b68589749a544acbb6c412dc9e2489ec6ec',
}
METHODS = ('native', 'p013', 'sbtools', 'sbtools_influence_off', 'topology_influence', 'global_matching')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def analytic_grid(width, height, mapping, *, cylinder=False, mixed=False, protected=False):
    columns = width if cylinder else width + 1
    points = [mapping(x, y) for y in range(height + 1) for x in range(columns)]
    faces, truth, locked = [], set(), set()
    extra_shader_faces = []
    for y, x in itertools.product(range(height), range(width)):
        k = (x + 1) % columns
        q = (y * columns + x, y * columns + k, (y + 1) * columns + k, (y + 1) * columns + x)
        if mixed and (x == 0 or y == 0):
            faces.append(q)
            continue
        if (x * 7 + y * 3 + x * y) % 5 in (0, 1):
            q = q[1:] + q[:1]
        a, b, c, d = q
        diagonal = edge(a, c)
        faces.extend(((a, b, c), (a, c, d)))
        if protected and (x, y) in ((2, 1), (3, 2), (4, 3)):
            locked.add(diagonal)
            extra_shader_faces.append((len(faces) - 1, (x, y)))
        else:
            truth.add(diagonal)
    if mixed:
        a, b = (height - 1) * columns + width, height * columns + width
        x, y, z = points[a]
        points.append((x + 0.6, y + 0.55, z))
        faces.append((b, a, len(points) - 1))
        locked.add(edge(a, b))
    return points, faces, truth, locked, extra_shader_faces


def pole():
    points = [(0, 0, 0)] + [(r * math.cos(t * math.pi / 4), r * math.sin(t * math.pi / 4), 0)
                            for r, t in itertools.product((0.8, 1.7, 2.6), range(8))]
    faces = [(0, i + 1, (i + 1) % 8 + 1) for i in range(8)]
    truth = set()
    for ring, i in itertools.product((0, 1), range(8)):
        a = ring * 8 + i + 1
        b = ring * 8 + (i + 1) % 8 + 1
        q = (a, a + 8, b + 8, b)
        if i % 2:
            q = q[1:] + q[:1]
        a, b, c, d = q
        faces.extend(((a, b, c), (a, c, d)))
        truth.add(edge(a, c))
    return points, faces, truth, {edge(0, i) for i in range(1, 9)}, []


def defects():
    points = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0.5, -0.3, 0.3),
              (0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    faces = [(0, 1, 2), (0, 2, 3), (2, 0, 4), (5, 6, 7), (5, 7, 8)]
    return points, faces, {edge(5, 7)}, {edge(0, 2)}, []


def cylinder(x, y):
    theta = x * (2 * math.pi / 12) + y * 0.09
    radius = 1 + 0.21 * math.cos(0.65 * y)
    return (radius * math.cos(theta) + 0.06 * y * y, y * 0.53, radius * math.sin(theta))


def taper(x, y):
    z = 0.45 * math.sin(0.25 * x) * (1 + 0.6 * math.sin(y * 0.2))
    return x * (1.05 - 0.089 * y) + 0.21 * y, y * (0.6 + 0.065 * y), z


def make_mesh(name, data, *, explicit_normals=False):
    points, faces, truth, protected, extra_shader_faces = data
    transform = cmds.createNode('transform', name=name)
    fn = ms._new_shape(transform, [om.MPoint(*p) for p in points], faces)
    edges = list(range(fn.numEdges))
    fn.setEdgeSmoothings(edges, [edge(*fn.getEdgeVertices(i)) not in protected or not extra_shader_faces
                                for i in edges])
    fn.cleanupEdgeSmoothing()
    fn.updateSurface()
    shape = fn.fullPathName()
    cmds.sets(shape, edit=True, forceElement='initialShadingGroup')
    u = [p[0] * 0.07 + p[2] * 0.11 for p in points]
    v = [p[1] * 0.09 + p[2] * 0.17 for p in points]
    uv_faces = [list(face) for face in faces]
    for i, location in extra_shader_faces:
        if location == (2, 1):
            sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='protectedSG')
            shader = cmds.shadingNode('lambert', asShader=True, name='protectedMaterial')
            cmds.connectAttr(shader + '.outColor', sg + '.surfaceShader')
            cmds.sets(f'{shape}.f[{i}]', edit=True, forceElement=sg)
        if location == (3, 2):
            for corner, vid in enumerate(faces[i]):
                uv_faces[i][corner] = len(u)
                u.append(u[vid] + 0.014)
                v.append(v[vid] + 0.018)
    fn.setUVs(u, v, 'map1')
    fn.assignUVs([len(f) for f in faces], [v for f in uv_faces for v in f], 'map1')
    if explicit_normals:
        fs = [i for i, face in enumerate(faces) for _ in face]
        vs = [vid for face in faces for vid in face]
        normals = [fn.getFaceVertexNormal(i, v) for i, v in zip(fs, vs)]
        fn.setFaceVertexNormals(normals, fs, vs)
        fn.lockFaceVertexNormals(fs, vs)
    return shape, truth, protected


def source_fixture(name):
    cmds.file(new=True, force=True)
    flat = lambda x, y: (x, y, 0)
    if name == 'grid':
        return make_mesh(name, analytic_grid(7, 6, flat))
    if name == 'tapered_limb':
        return make_mesh(name, analytic_grid(8, 8, taper))
    if name in ('curved_joint', 'curved_explicit_normals'):
        return make_mesh(name, analytic_grid(12, 7, cylinder, cylinder=True),
                         explicit_normals=name == 'curved_explicit_normals')
    if name == 'pole':
        return make_mesh(name, pole())
    if name == 'mixed':
        return make_mesh(name, analytic_grid(7, 6, taper, mixed=True))
    if name == 'protected':
        return make_mesh(name, analytic_grid(7, 6, flat, protected=True))
    if name == 'nonmanifold':
        return make_mesh(name, defects())
    if name != 'actual' or not ACTUAL:
        raise ValueError('Provide MESHSCOUT_V2_SOURCE_MB to run the optional actual case')
    cmds.file(ACTUAL, open=True, force=True, executeScriptNodes=False)
    [shape] = cmds.ls(type='mesh', long=True, noIntermediate=True)
    return shape, None, set()


def gates(source):
    adjacent = {key: faces for key, (_, faces) in source.edges.items()
                if len(faces) == 2 and all(len(source.faces[i]) == 3 for i in faces)}
    compatible = {key: faces for key, (smooth, faces) in source.edges.items()
                  if source.joinable(key, smooth, faces, capture_normals=True)}
    loops = ms._exportable_pairs(source, compatible)
    table, lookup = candidate_table(source, compatible, loops)
    return adjacent, compatible, loops, table, lookup


def first_mesh(transform):
    return cmds.listRelatives(transform, shapes=True, noIntermediate=True, fullPath=True, type='mesh')[0]


def proposed(method, shape, source, table, lookup):
    if method == 'p013':
        [result] = ms.build_copies([shape], approximate=True)
        moved = cmds.rename(result['mesh'], method)
        return first_mesh(moved), [], None
    elif method.startswith(('topology_influence', 'global_matching')):
        keys, skipped = (topology_influence(source, table, lookup) if method.startswith('topology_influence')
                         else global_matching(table))
        node = cmds.createNode('transform', name=method)
        cmds.xform(node, worldSpace=True, matrix=list(source.path.inclusiveMatrix()))
        parent = shape.rsplit('|', 1)[0]
        for pivot in ('rotatePivot', 'scalePivot'):
            value = cmds.xform(parent, query=True, worldSpace=True, **{pivot: True})
            cmds.xform(node, worldSpace=True, preserve=True, **{pivot: value})
        fn, rows = ms._build_surface(node, source, ms._plan(source, pair_map(keys, table)))
        ms._check_edges(source, fn, rows)
        ms._transfer(source, fn, rows)
        return first_mesh(node), skipped, len(keys)
    orig = shape.rsplit('|', 1)[0]
    [copy] = cmds.duplicate(orig, returnRootsOnly=True, name=method)
    current = first_mesh(copy)
    if method == 'native':
        cmds.polyQuad(copy, angle='30deg', keepHardEdges=True, keepTextureBorders=True,
                      keepGroupBorder=True, worldSpace=False, constructionHistory=False)
    else:
        proof = ms._Source(current)
        sb.triangles_to_quads(proof.fn, proof.path, topo_influence=float(method == 'sbtools'))
        cmds.delete(copy, constructionHistory=True)
    return first_mesh(copy), [], None


def edges(target):
    return set(target.edges)


def normal_delta(left, right):
    if left.keys() != right.keys():
        return None
    return max((math.dist(a, b) for k in left for x, y in zip(sorted(left[k]), sorted(right[k]))
                for a, b in zip(x, y)), default=0)


def address_state(shape):
    shading = shading_proof([shape])
    return addresses(shape), shading['textures']


def triangle_counts(rows, key):
    records = Counter()
    for (corners, shader), normals in rows.items():
        records[key(corners, shader)] += len(normals)
    return records


def valences(edges):
    return Counter(vertex for key in edges for vertex in key)


def measure(shape, source, baseline, known, protected, loops):
    target = ms._Source(shape)
    removed = edges(source) - edges(target)
    added = edges(target) - edges(source)
    actual, textures = address_state(shape)
    original, expected_textures = baseline
    delta = normal_delta(original, actual)
    lost_quads = {frozenset(f) for f in source.faces if len(f) == 4} - {
        frozenset(f) for f in target.faces if len(f) == 4}
    points_only = lambda corners, shader: tuple(point for point, uv in corners)
    with_uv = lambda corners, shader: corners
    with_material = lambda corners, shader: (points_only(corners, shader), shader)
    got = dict(
        removed=len(removed), new_edges=len(added), removed_protected=len(removed & protected),
        ineligible_removals=len(removed - set(loops)), quads=sum(len(f) == 4 for f in target.faces),
        triangles=sum(len(f) == 3 for f in target.faces), existing_quads_lost=len(lost_quads),
        fixed_positions=tuple(source.points) == tuple(target.points),
        same_world_transform=all(math.isclose(a, b, abs_tol=1e-9) for a, b in
                                 zip(source.path.inclusiveMatrix(), target.path.inclusiveMatrix())),
        same_render_triangles=triangle_counts(original, points_only) == triangle_counts(actual, points_only),
        same_render_uv=triangle_counts(original, with_uv) == triangle_counts(actual, with_uv),
        same_render_material=triangle_counts(original, with_material) == triangle_counts(actual, with_material),
        same_render_triangle_uv_material=(Counter({k: len(v) for k, v in original.items()})
                                          == Counter({k: len(v) for k, v in actual.items()})),
        texture_sha_match=sorted(textures.values()) == sorted(expected_textures.values()),
        max_normal_delta=delta,
    )
    got['invariants_pass'] = (got['fixed_positions'] and got['same_world_transform']
                              and got['same_render_triangle_uv_material']
                              and got['texture_sha_match'] and delta is not None and delta <= 1e-5
                              and not (got['new_edges'] or got['removed_protected'] or got['existing_quads_lost']))
    if known is not None:
        tp, fp, fn = len(removed & known), len(removed - known), len(known - removed)
        desired_valence = valences(edges(source) - known)
        actual_valence = valences(edges(target))
        got.update(correct=tp, wrong=fp, missed=fn,
                   precision=tp / (tp + fp) if tp + fp else None,
                   recall=tp / (tp + fn) if tp + fn else None,
                   valence_mismatch=sum(desired_valence[i] != actual_valence[i] for i in range(len(source.points))))
    return got


def save(filename):
    cmds.file(rename=str(filename))
    cmds.file(save=True, force=True, type='mayaBinary')


def benchmark_case(name):
    shape, truth, protected = source_fixture(name)
    source = ms._Source(shape)
    baseline = address_state(shape)
    start = perf_counter()
    adjacent, compatible, loops, table, lookup = gates(source)
    shared_ms = round((perf_counter() - start) * 1000, 2)
    result = dict(faces=len(source.faces), known=len(truth) if truth is not None else None,
                  adjacency=len(adjacent), compatible=len(compatible), safe_tessellation=len(loops),
                  available_truth=len(truth & set(loops)) if truth is not None else None,
                  safety_gate_ms=shared_ms, methods={})
    methods = METHODS
    if name == 'pole':
        methods += ('topology_influence_tagged', 'global_matching_tagged')
        tagged_table, tagged_lookup = candidate_table(source, compatible, loops, protected)
    for method in methods:
        start = perf_counter()
        try:
            chosen = (tagged_table, tagged_lookup) if method.endswith('_tagged') else (table, lookup)
            target, skipped, selections = proposed(method, shape, source, *chosen)
            elapsed = round((perf_counter() - start) * 1000, 2)
            result['methods'][method] = dict(measure(target, source, baseline, truth, protected, loops),
                                             ms=elapsed, skipped_matching_components=skipped,
                                             selected_before_maya_build=selections, mesh=target)
        except (RuntimeError, ValueError, IndexError, KeyError) as err:
            if cmds.objExists(method):
                cmds.delete(method)
            result['methods'][method] = {'error': str(err)}
    assert address_state(shape) == baseline, 'Source corner data was changed'
    artifact = RUN / f'{name}.mb'
    save(artifact)
    cmds.file(str(artifact), open=True, force=True, executeScriptNodes=False)
    assert address_state(shape) == baseline, 'Source corner data changed at readback'
    source = ms._Source(shape)
    for checks in result['methods'].values():
        if 'mesh' not in checks:
            continue
        after = measure(checks['mesh'], source, baseline, truth, protected, loops)
        checks['readback_same'] = all(checks[k] == v for k, v in after.items())
        checks['readback_invariants_pass'] = after['invariants_pass']
    result['artifact'] = {'name': artifact.name, 'sha256': sha(artifact)}
    return result


def main():
    global cmds, om, ms, sb, addresses, shading_proof
    RUN.mkdir(exist_ok=True, parents=True)
    for name, digest in PINS.items():
        if sha(DONORS / name) != digest:
            raise ValueError(f'Donor hash mismatch: {name}')
    sys.path[:0] = [str(REPO / 'tripo-p013'), str(REPO / 'tools/maya-quads'), str(DONORS),
                    str(DONORS / 'networkx-3.5-py3-none-any.whl')]
    import maya.standalone
    maya.standalone.initialize()
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    import MeshScout_Quads as ms
    import sbtools_tris_to_quads as sb
    import networkx
    from scene_worker import addresses, shading_proof

    result = {'maya': cmds.about(version=True), 'api': cmds.about(apiVersion=True), 'python': sys.version,
              'networkx': networkx.__version__, 'batch': cmds.about(batch=True), 'pins': PINS, 'cases': {}}
    cases = sys.argv[1:] or ['grid', 'tapered_limb', 'curved_joint', 'curved_explicit_normals', 'pole', 'mixed',
                           'protected', 'nonmanifold'] + (['actual'] if ACTUAL else [])
    for name in cases:
        try:
            result['cases'][name] = benchmark_case(name)
        except (AssertionError, RuntimeError, ValueError, IndexError, KeyError) as err:
            result['cases'][name] = {'error': str(err)}
            import traceback
            traceback.print_exc()
        (RUN / 'benchmark.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    maya.standalone.uninitialize()


if __name__ == '__main__':
    main()

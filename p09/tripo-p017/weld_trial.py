"""Maya ground-truth replay for one attribute split at a time."""
import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tripo-p016'))
from native_trial import SPLIT_FACTORS, author_shells, edge, edges, prepare, read, weld_counts, write


def controls(maya):
    cmds, om = maya.cmds, maya.om
    cmds.file(new=True, force=True)

    def mesh(name, points, faces):
        parent = cmds.createNode('transform', name=name)
        node = om.MSelectionList().add(parent).getDependNode(0)
        fn = om.MFnMesh()
        shape = fn.create([om.MPoint(*p) for p in points], list(map(len, faces)),
                          [v for face in faces for v in face], parent=node)
        path = om.MFnDagNode(shape).fullPathName()
        cmds.sets(path, edit=True, forceElement='initialShadingGroup')
        return path, fn

    def charts(fn, points, faces, chosen):
        pairs = [(x, y) for x, y, _ in points] + [(x + 20, y) for x, y, _ in points]
        fn.setUVs(*zip(*pairs))
        fn.assignUVs(list(map(len, faces)), [v + (len(points) if i in chosen else 0)
                                           for i, face in enumerate(faces) for v in face])

    points = [(x, y, 0) for y in range(7) for x in range(7)]
    cells = [(x, y) for y in range(6) for x in range(6) if (x, y) != (1, 1)]
    faces = [[a, a + 1, a + 8, a + 7] for x, y in cells for a in (7 * y + x,)]
    patch = {i for i, (x, y) in enumerate(cells) if 2 <= x <= 3 and 2 <= y <= 3}
    path, fn = mesh('PanelWithOpening', points, faces)
    charts(fn, points, faces, patch)
    hard = edges([faces[i] for i in patch])
    iterator = om.MItMeshEdge(fn.object())
    while not iterator.isDone():
        if hard[edge(iterator.vertexId(0), iterator.vertexId(1))] == 1:
            fn.setEdgeSmoothing(iterator.index(), False)
        iterator.next()
    fn.cleanupEdgeSmoothing()
    chosen = sorted(patch)
    normal_faces = [i for i in chosen for _ in faces[i]]
    normal_verts = [v for i in chosen for v in faces[i]]
    fn.setFaceVertexNormals([om.MVector(0, 0.6, 0.8)] * len(normal_verts), normal_faces, normal_verts)
    mat = cmds.shadingNode('lambert', asShader=True, name='PanelInsert')
    group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='PanelInsertSG')
    cmds.connectAttr(mat + '.outColor', group + '.surfaceShader')
    cmds.sets([f'{path}.f[{i}]' for i in chosen], edit=True, forceElement=group)

    # Two authored shells share an exact, four-edge boundary with identical UVs and normals.
    points = [(x, y, 3) for start in (-3, 0) for y in range(5) for x in range(start, start + 4)]
    faces = [[a, a + 1, a + 5, a + 4] for start in (0, 20) for y in range(4) for x in range(3)
             for a in (start + 4 * y + x,)]
    _, fn = mesh('TouchingSeparateShells', points, faces)
    charts(fn, points, faces, set())


def run(args, *, configure=None, capture_indices=False, control_builder=controls):
    for folder in ('tripo-p013', 'tripo-p01', 'tripo-p01/dependencies', 'tools/maya-quads'):
        sys.path.append(str(args.runtime / folder))
    from scene_worker import maya, process

    for name in args.factors:
        root = args.output / name
        job = root / 'tri-split'
        if args.source:
            seed = args.source / name
            job.mkdir(parents=True)
            for filename in ('source.mb', 'request.json'):
                (job / filename).write_bytes((seed / 'tri-split' / filename).read_bytes())
            if capture_indices and (seed / 'tri-split/test-capture-indices.json').is_file():
                trace = 'test-capture-indices.json'
                (job / trace).write_bytes((seed / 'tri-split' / trace).read_bytes())
            (root / 'truth.json').write_bytes((seed / 'truth.json').read_bytes())
        else:
            root.mkdir(parents=True)
            maya.cmds.file(new=True, force=True)
            anchored = name.startswith('anchored-')
            factor = name.removeprefix('anchored-')
            if anchored and args.fbx is not None:
                raise ValueError('Anchored fixtures are defined only for the control panel')
            prepare(args.fbx, root, args.sha256, SPLIT_FACTORS if factor == 'combined' else (factor,),
                    variants=('tri-split',), quads=False, control=control_builder if args.fbx is None else None,
                    split_vertex=anchored_corner if anchored else None, capture_indices=capture_indices)
        report = {}
        try:
            if configure is None:
                process(job, report)
            else:
                process(job, report, topology_options=configure(job, report))
        except (KeyError, OSError, RuntimeError, ValueError) as error:
            report.update(status='HOLD', reason=str(error))
        write(job / 'report.json', report)
        passed = report['status'] == 'PASS'
        maya.load(job / ('Repair.mb' if passed else 'source.mb'))
        tally = Counter()
        parts = {}
        for path, original in read(root / 'truth.json')['meshes'].items():
            state = maya.state(path)
            result, mapping = weld_counts(original['tri-split'], state['faces'],
                                          author_shells(original['faces'], len(original['points'])))
            expected = {key for key, count in edges(original['faces']).items() if count == 1}
            actual = Counter(edge(mapping[a][0], mapping[b][0]) for (a, b), count in edges(state['faces']).items()
                             if count == 1 and len(set(mapping[a])) == len(set(mapping[b])) == 1)
            result['authored_boundary_edges'] = len(expected)
            result['preserved_authored_boundary_edges'] = sum(actual[key] == 1 for key in expected)
            result['before_vertices'] = len(original['tri-split']['vertices'])
            result['after_vertices'] = len(state['points'])
            result['before_open_edges'] = sum(c == 1 for c in edges(original['tri-split']['faces']).values())
            result['after_open_edges'] = sum(c == 1 for c in edges(state['faces']).values())
            tally.update(result)
            parts[path] = result | {'repair': report['parts'][path].get('algorithm'),
                                   'hold': report['parts'][path].get('local_reason')}
        write(root / 'weld.json', {'status': report['status'], 'reason': report.get('reason'),
                                   'totals': tally, 'parts': parts})
        print(name, dict(tally), flush=True)


def absolute(value):
    return Path(value).resolve()


def anchored_corner(path, vertex):
    return path.startswith('|PanelWithOpening|') and vertex == 17


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime', type=absolute)
    parser.add_argument('output', type=absolute)
    parser.add_argument('--fbx', type=absolute)
    parser.add_argument('--sha256')
    parser.add_argument('--source', type=absolute)
    factors = (*SPLIT_FACTORS, 'combined')
    parser.add_argument('--factors', nargs='+', choices=(*factors, *(f'anchored-{f}' for f in factors)), default=factors)
    options = parser.parse_args()
    try:
        run(options)
    finally:
        from maya import standalone
        standalone.uninitialize()

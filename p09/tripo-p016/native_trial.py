"""Private Maya ground-truth trial. The worker never reads the evaluator's labels."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import runpy
import struct
import sys
from uuid import uuid4
import zlib

SPLIT_FACTORS = ('uv', 'normal', 'material', 'draw')


def write(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def edge(a, b):
    return (a, b) if a < b else (b, a)


def edges(faces):
    return Counter(edge(a, face[(i+1) % len(face)]) for face in faces for i, a in enumerate(face))


def thumbnail(path):
    def chunk(tag, payload):
        return struct.pack('>I', len(payload)) + tag + payload + struct.pack('>I', zlib.crc32(tag + payload))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)) +
                     chunk(b'IDAT', zlib.compress(b'\0\xb0\xb0\xb0')) + chunk(b'IEND', b''))


def prepare(fbx, out, expected, factors=SPLIT_FACTORS, *, variants=('tri-indexed', 'tri-split'),
            quads=True, control=None, split_vertex=None, capture_indices=False):
    from MeshScout_Quads import _Source
    from import_job import shading_proof, snapshot_hash
    from scene_worker import addresses, maya, save

    cmds = maya.cmds
    if control is None:
        if sha(fbx) != expected:
            raise ValueError('AUTHOR_FBX_SHA_MISMATCH')
        cmds.loadPlugin('fbxmaya', quiet=True)
        cmds.file(str(fbx), i=True, type='FBX', preserveReferences=False, namespace='Authored')
    else:
        control(maya)
    missing = {}
    placeholder = out / 'missing-texture-fixture.png'
    for node in cmds.ls(type='file'):
        attr = node + '.fileTextureName'
        name = cmds.getAttr(attr)
        if not name or not Path(name).is_file():
            if not placeholder.exists():
                thumbnail(placeholder)
            missing[node] = name
            cmds.setAttr(attr, str(placeholder), type='string')
    original = out / 'Author.mb'
    save(original)
    mesh_names = maya.objects()
    if not mesh_names:
        raise ValueError('AUTHOR_NO_MESHES')
    truth = {}
    for variant in variants:
        maya.load(original)
        job = out / variant
        job.mkdir()
        capture_maps = {}
        for path in mesh_names:
            src = _Source(path)
            state = maya.state(path)
            if any(len(f) not in (3, 4) for f in src.faces):
                raise ValueError(f'AUTHOR_UNSUPPORTED_POLYGON {path}')
            triangles = [tri for tess in src.tess for tri in tess]
            if len(triangles) != sum(len(face) - 2 for face in src.faces):
                raise ValueError(f'AUTHOR_TESSELLATION_HOLD {path}')
            expected_corners = addresses(path)
            owners = [i for i, tess in enumerate(src.tess) for _ in tess]
            offsets = [0]
            for face in src.faces:
                offsets.append(offsets[-1] + len(face))
            original_corners = [[offsets[f] + src.faces[f].index(v) for v in tri]
                                for f, tri in zip(owners, triangles)]
            if variant == 'tri-indexed':
                labels = list(range(len(state['points'])))
                new_faces = triangles
            else:
                # Simulate per-corner stream vertices and two spatial draw chunks.
                axis = max(range(3), key=lambda k: max(p[k] for p in state['points']) - min(p[k] for p in state['points']))
                axis_positions = [p[axis] for p in state['points']]
                cut = (min(axis_positions) + max(axis_positions)) / 2
                stream_vertices, labels, new_faces = {}, [], []
                source_stream, capture_map = {}, []
                for tri, face, corners in zip(triangles, owners, original_corners):
                    draw = sum(axis_positions[v] for v in tri) >= 3 * cut
                    indices = []
                    for v, c in zip(tri, corners):
                        values = {
                            'draw': draw, 'material': state['materials'][face],
                            'normal': tuple(state['normals'][c]),
                            'uv': tuple((uv['u'][uv['ids'][c]], uv['v'][uv['ids'][c]])
                                        for uv in state['uvs'].values()),
                        }
                        split = split_vertex is None or split_vertex(path, v)
                        signature = (v, *(values[factor] for factor in factors)) if split else (v,)
                        if signature not in stream_vertices:
                            stream_vertices[signature] = len(labels)
                            labels.append(v)
                            if capture_indices:
                                source_key = (v, *(values[factor] for factor in factors if factor != 'draw' and split))
                                capture_map.append(source_stream.setdefault(source_key, len(source_stream)))
                        indices.append(stream_vertices[signature])
                    new_faces.append(indices)
                if capture_indices:
                    capture_maps[path] = capture_map
            corners = [c for row in original_corners for c in row]
            sharp = set(map(tuple, state['sharp']))
            new_state = state | {
                'points': [state['points'][v] for v in labels],
                'counts': [3] * len(new_faces),
                'uvs': {name: uv | {'counts': [3] * len(new_faces), 'ids': [uv['ids'][c] for c in corners]}
                        for name, uv in state['uvs'].items()},
                'normals': [state['normals'][c] for c in corners],
                'normal_locks': [state['normal_locks'][c] for c in corners],
                'materials': [state['materials'][f] for f in owners],
                'sharp': [e for e in edges(new_faces) if edge(labels[e[0]], labels[e[1]]) in sharp],
            }
            truth.setdefault(path, {'faces': src.faces, 'triangles': triangles, 'owners': owners,
                                    'points': state['points'], 'matrix': state['matrix']})[variant] = {
                'vertices': labels, 'faces': new_faces}
            maya.write(path, new_state, list(range(len(labels))), new_faces, list(range(len(labels))))
            measured = addresses(path)
            if not same_corners(expected_corners, measured):
                raise ValueError(f'FIXTURE_CHANGED_CORNER_ATTRIBUTES {path}')
        scene = job / 'source.mb'
        save(scene)
        maya.load(scene)
        if maya.objects() != mesh_names or any(cmds.listConnections(n + '.inMesh', s=True, d=False) for n in mesh_names):
            raise ValueError('FIXTURE_CHANGED_NAMES_OR_HAS_HISTORY')
        write(job / 'request.json', {'job': str(uuid4()), 'source_sha256': sha(scene),
                                     'meshes': sorted(snapshot_hash(n) for n in mesh_names),
                                     'shading': shading_proof(mesh_names), 'tolerance': 0, 'quads': quads})
        if capture_maps:
            write(job / 'test-capture-indices.json', {'source_sha256': sha(scene), 'parts': capture_maps})
    if fbx is not None and sha(fbx) != expected:
        raise ValueError('AUTHOR_FBX_CHANGED')
    write(out / 'truth.json', {'fbx_sha256': expected, 'texture_fixture': missing, 'meshes': truth})


def same_corners(before, after):
    if before.keys() != after.keys():
        return False
    for key in before:
        first, second = sorted(before[key]), sorted(after[key])
        if len(first) != len(second) or any(math.dist(a, b) > 1e-5
                                            for u, v in zip(first, second) for a, b in zip(u, v)):
            return False
    return True


def artist_trial(job, launcher):
    from scene_worker import addresses, maya, save
    lab = runpy.run_path(str(launcher))['load_panel']()
    from quad_guard import changed_incidence, edge_incidence

    result = {}
    for policy in lab.NormalPolicy:
        maya.load(job / 'Repair.mb')
        names = maya.objects()
        rows = {}
        for path in names:
            src = lab.ms._Source(path)
            baseline = lab.source_state(src)
            marks = lab.Marks()
            marks.uuid, marks.stamp = marks.check(src.path)
            row = {'status': 'NO_PAIRS', 'output': path, 'joined': 0}
            copy = None
            try:
                preview = lab.plan_copy(marks, policy=policy)
                row['preview'] = len(preview.result.selected)
                response = lab.build_plan(preview, exact_preview=True)
                copy = response['output']
                if copy:
                    [shape] = maya.cmds.listRelatives(copy, shapes=True, fullPath=True, type='mesh')
                    if changed_incidence(edge_incidence(src.fn), edge_incidence(maya._fn(shape))):
                        raise ValueError('QUADS_NATIVE_INCIDENCE_CHANGED')
                    if policy != lab.NormalPolicy.EDITABLE and not same_corners(addresses(path), addresses(shape)):
                        raise ValueError('QUADS_STRICT_CORNER_READBACK_CHANGED')
                    row.update(status='PASS', output=shape, joined=response['joined'], shading=response['shading'])
            except (ValueError, RuntimeError) as error:
                if copy and maya.cmds.objExists(copy):
                    maya.cmds.delete(copy)
                row.update(status='HOLD', reason=str(error))
            if lab.source_state(lab.ms._Source(path)) != baseline:
                raise ValueError('ARTIST_SOURCE_CHANGED')
            rows[path] = row
        filename = 'V2-' + policy.name.lower() + '.mb'
        save(job / filename)
        result[policy.name] = {'scene': filename, 'parts': rows}
    write(job / 'v2.json', result)


def author_shells(faces, count):
    parent = list(range(count))

    def find(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in edges(faces):
        a, b = find(a), find(b)
        parent[max(a, b)] = min(a, b)
    return [find(i) for i in range(count)]


def weld_counts(fixture, repair_faces, shells):
    old_to_new = {}
    old_labels = fixture['vertices']
    for before, after in zip(fixture['faces'], repair_faces, strict=True):
        for a, b in zip(before, after, strict=True):
            if old_to_new.setdefault(a, b) != b:
                raise ValueError('REPAIR_UNEXPECTEDLY_SPLIT_VERTEX')
    new_to_old = defaultdict(list)
    for vertex, output in old_to_new.items():
        new_to_old[output].append(old_labels[vertex])
    choose = lambda n: n * (n - 1) // 2
    expected = sum(choose(n) for n in Counter(old_labels[v] for v in old_to_new).values())
    welded = sum(choose(len(ids)) for ids in new_to_old.values())
    true = sum(choose(n) for labels in new_to_old.values() for n in Counter(labels).values())
    within_shell = sum(choose(n) for labels in new_to_old.values() for n in Counter(shells[v] for v in labels).values())
    return {'expected_pairs': expected, 'true': true, 'false': welded - true, 'missed': expected - true,
            'false_cross_shell': welded - within_shell}, new_to_old


def canonical(triangle):
    return min(triangle[i:] + triangle[:i] for i in range(3))


def score(root, report_path, *, include_artist=True):
    from MeshScout_Quads import _Source
    from scene_worker import maya

    truth = read(root / 'truth.json')['meshes']
    result = {}
    for variant in ('tri-indexed', 'tri-split'):
        job = root / variant
        repair = read(job / 'report.json')
        if repair['status'] != 'PASS':
            raise ValueError(repair)
        maya.load(job / 'Repair.mb')
        staged = {}
        for path, source in truth.items():
            recovered = _Source(path)
            stats, mapping = weld_counts(source[variant], recovered.faces, author_shells(source['faces'], len(source['points'])))
            staged[path] = (stats, mapping, {canonical(row): i for i, row in enumerate(recovered.faces)})
            if len(staged[path][2]) != len(recovered.faces):
                raise ValueError(f'EVALUATION_AMBIGUOUS_TRIANGLE_OCCURRENCES {path}')
        stages = read(job / 'v2.json') if include_artist else {}
        v1 = repair.get('quads', {})
        stages['V1'] = {'scene': 'Smart Quads.mb' if v1.get('status') == 'PASS' else 'Repair.mb',
                        'parts': {path: {'output': v1.get('parts', {}).get(path, path),
                                         'status':v1.get('status','HOLD'), 'reason':v1.get('reason')} for path in truth}}
        result[variant] = {}
        for mode, evaluation in stages.items():
            maya.load(job / evaluation['scene'])
            result[variant][mode] = {}
            for path, row in evaluation['parts'].items():
                original = truth[path]
                src = _Source(row['output'])
                weld, mapping, triangles = staged[path]
                removed = set()
                preserved_triangles = 0
                for tess in src.tess:
                    faces = [triangles[canonical(t)] for t in tess]
                    if len(faces) == 2:
                        removed.add(tuple(sorted(faces)))
                    elif len(faces) == 1 and len(original['faces'][original['owners'][faces[0]]]) == 3:
                        preserved_triangles += 1
                ideal = defaultdict(list)
                for i, owner in enumerate(original['owners']):
                    ideal[owner].append(i)
                diagonals = {tuple(ids) for ids in ideal.values() if len(ids) == 2}
                authored = edges(original['faces'])
                final = Counter()
                boundary = Counter()
                for (a, b), incidence in edges(src.faces).items():
                    if len(set(mapping[a])) == len(set(mapping[b])) == 1:
                        key = edge(mapping[a][0], mapping[b][0])
                        final[key] += 1
                        if incidence == 1:
                            boundary[key] += 1
                authored_boundary = {key for key, incidence in authored.items() if incidence == 1}
                result[variant][mode][path] = {
                    'status': row['status'], 'reason': row.get('reason'), 'weld': weld,
                    'true_diagonals': len(removed & diagonals), 'false_diagonals': len(removed - diagonals),
                    'missed_diagonals': len(diagonals - removed), 'author_quads': len(diagonals),
                    'author_triangles': sum(len(f) == 3 for f in original['faces']),
                    'preserved_author_triangles': preserved_triangles,
                    'authored_edges': len(authored), 'retained_authored_edges': len(authored.keys() & final.keys()),
                    'authored_boundary_edges': len(authored_boundary),
                    'preserved_authored_boundary_edges': sum(boundary[key]==1 for key in authored_boundary),
                    'extra_boundary_edges': sum(count for key, count in boundary.items() if key not in authored_boundary),
                    'final_vertices': len(src.points), 'render_triangles': sum(map(len, src.tess)),
                    'preview': row.get('preview'), 'shading': row.get('shading')}
    write(report_path, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'artist', 'score'))
    parser.add_argument('runtime', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--fbx', type=Path)
    parser.add_argument('--sha256')
    parser.add_argument('--v2', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--v1-only', action='store_true')
    args = parser.parse_args()
    runtime = args.runtime.resolve()
    out = args.output.resolve()
    sys.path[:0] = [str(runtime / folder) for folder in (
        'tripo-p013', 'tripo-p01', 'tripo-p01/dependencies', 'tools/maya-quads')]
    try:
        if args.action == 'prepare':
            out.mkdir()
            prepare(args.fbx.resolve(), out, args.sha256)
        elif args.action == 'artist':
            artist_trial(out, args.v2.resolve())
        else:
            score(out, args.report.resolve() if args.report else out / 'score.json', include_artist=not args.v1_only)
    finally:
        from maya import standalone
        standalone.uninitialize()


if __name__ == '__main__':
    main()

"""DCC entry point for the isolated Geometry Repair launcher."""
import hashlib
import importlib
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / 'dependencies'), str(ROOT.parent.parent),
                str(ROOT.parent / 'candidates/p033-image64/backend'), str(ROOT.parent / 'payload/maya')]

from mesh_scout_geometry_repair import apply_repair, preview_repair


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode('utf-8')).hexdigest()


def grouped_uv(state):
    if not state['uvs']:
        return None
    uv = next(iter(state['uvs'].values()))
    if isinstance(uv, dict):
        if uv['counts'] != [len(face) for face in state['faces']]:
            return None
        uv = [(uv['u'][i], uv['v'][i]) for i in uv['ids']]
    result = []
    start = 0
    for face in state['faces']:
        result.append(uv[start:start + len(face)])
        start += len(face)
    return result


def plan(state, preview_hash=None):
    options = {'face_groups': [value if value is not None else '<unassigned>'
                               for value in state['materials']], 'corner_uvs': grouped_uv(state)}
    if preview_hash is not None:
        return apply_repair(state['points'], state['faces'], preview_hash=preview_hash, **options)
    return preview_repair(state['points'], state['faces'], **options)


def remapped(mapping, state):
    representatives = sorted(set(mapping))
    by_source = {v: i for i, v in enumerate(representatives)}
    new_indices = [by_source[v] for v in mapping]
    faces = [[new_indices[v] for v in face] for face in state['faces']]
    return representatives, faces, new_indices


def verify(name, before, actual, representatives, faces, indices):
    expected_corners = [before['points'][v] for face in before['faces'] for v in face]
    actual_corners = [actual['points'][v] for face in actual['faces'] for v in face]
    if (actual['faces'] != faces or expected_corners != actual_corners or
            actual['points'] != [before['points'][v] for v in representatives]):
        raise ValueError(f'DCC_TRIANGLE_COVERAGE_CHANGED: {name}')
    keys = ('uvs', 'materials', 'matrix', 'pivots', 'colors', 'slots', 'smooth', 'uv_settings',
            'shape_attrs', 'mesh_name', 'normal_locks')
    if any(before.get(key) != actual.get(key) for key in keys):
        raise ValueError(f'DCC_UV_MATERIAL_OR_TRANSFORM_CHANGED: {name}')
    if len(actual['normals']) != len(before['normals']) or any(
            sum((a - b) ** 2 for a, b in zip(earlier, later)) > 1e-8
            for earlier, later in zip(before['normals'], actual['normals'])):
        raise ValueError(f'DCC_CORNER_NORMAL_CHANGED: {name}')
    authored = {tuple(sorted((indices[a], indices[b]))) for a, b in before.get('sharp', [])}
    actual_sharp = set(actual.get('sharp', []))
    if not authored.issubset(actual_sharp) or any(
            edge not in authored and len(uses) == 2 and len({
                tuple(sorted((before['faces'][f][i], before['faces'][f][(i + 1) % len(faces[f])])))
                for f, i in uses}) == 1 for edge, uses in _sharp_uses(faces, actual_sharp - authored).items()):
        raise ValueError(f'DCC_EXISTING_SHARP_EDGE_CHANGED: {name}')
    seams = {tuple(sorted((indices[a], indices[b]))) for a, b in before.get('seam', [])}
    if seams != set(actual.get('seam', [])):
        raise ValueError(f'DCC_UV_SEAM_FLAGS_CHANGED: {name}')


def _sharp_uses(faces, sharp):
    result = {edge: [] for edge in sharp}
    for face, corners in enumerate(faces):
        for i, a in enumerate(corners):
            edge = tuple(sorted((a, corners[(i + 1) % len(corners)])))
            if edge in result:
                result[edge].append((face, i))
    return result


def execute(dcc, mode, source, out, previous, report):
    adapter = importlib.import_module('repair_' + dcc)
    expected_source = file_hash(source)
    report.update(source_sha256=expected_source, dcc=dcc, dcc_version=adapter.version)
    source_stage = adapter.load(source)
    if file_hash(source) != expected_source:
        raise ValueError('SOURCE_CHANGED_WHILE_LOADING')
    textures = adapter.texture_hashes()
    mesh_states = {name: adapter.state(obj) for name, obj in
                   ((item if isinstance(item, str) else item.name, item) for item in adapter.objects())}
    if source_stage is not None:
        report['source_primitives'] = source_stage
        if sum(row['triangles'] for row in source_stage) != sum(len(s['faces']) for s in mesh_states.values()):
            raise ValueError('SOURCE_TO_DCC_TRIANGLE_COUNT_CHANGED')
    if not mesh_states:
        raise ValueError('NO_MESHES')
    plans = {name: plan(state) for name, state in mesh_states.items()}
    rows = [dict(plans[name][1], part=name) for name in mesh_states]
    token = fingerprint({'source': expected_source, 'dcc': dcc, 'version': adapter.version,
                         'meshes': mesh_states, 'plans': rows, 'textures': textures})
    report.update(preview_sha256=token, meshes=rows, texture_sha256=textures)
    if any(mapping is None for mapping, _ in plans.values()):
        raise ValueError('AMBIGUOUS_OR_INVALID_TOPOLOGY')
    if mode == 'apply':
        if previous.stat().st_size > 16 * 1024 * 1024:
            raise ValueError('PREVIEW_REPORT_SIZE_LIMIT')
        consent = json.loads(previous.read_text(encoding='utf-8'))
        if (consent.get('schema'), consent.get('mode'), consent.get('status'),
                consent.get('preview_sha256')) != (report['schema'], 'preview', 'PASS', token):
            raise ValueError('PREVIEW_MISMATCH')
    if not any(row['merges'] for row in rows):
        report.update(status='PASS', result='NO_REPAIR_NEEDED')
        return
    work = []
    for obj in adapter.objects():
        name = obj if isinstance(obj, str) else obj.name
        before = mesh_states[name]
        mapping, audit = plans[name]
        if mode == 'apply':
            mapping, _ = plan(before, audit['preview_hash'])
        if mapping is None:
            raise ValueError('PREVIEW_PLAN_MISMATCH')
        if audit['merges']:
            adapter.check_writable(obj)
        work.append((obj, name, before, audit['merges'], *remapped(mapping, before)))
    for obj, _name, before, count, representatives, faces, indices in work:
        if count:
            adapter.write(obj, before, representatives, faces, indices)
    if set(mesh_states) != {o if isinstance(o, str) else o.name for o in adapter.objects()}:
        raise ValueError('DCC_PARTS_CHANGED')
    for obj, name, before, _count, representatives, faces, indices in work:
        verify(name, before, adapter.state(obj), representatives, faces, indices)
    if adapter.texture_hashes() != textures or file_hash(source) != expected_source:
        raise ValueError('SOURCE_OR_TEXTURE_BYTES_CHANGED')
    report.update(status='PASS', result='DCC_PREVIEW_VERIFIED', corner_data_preserved=True)
    if mode == 'apply':
        output = out / ('repaired' + adapter.suffix)
        adapter.save(output)
        adapter.load(output)
        planned = {row[1]: row for row in work}
        names = {o if isinstance(o, str) else o.name for o in adapter.objects()}
        if set(planned) != names:
            raise ValueError('REOPEN_DCC_PARTS_CHANGED')
        for obj in adapter.objects():
            name = obj if isinstance(obj, str) else obj.name
            _, _, before, _, representatives, faces, indices = planned[name]
            verify(name, before, adapter.state(obj), representatives, faces, indices)
        if adapter.texture_hashes() != textures or file_hash(source) != expected_source:
            raise ValueError('REOPEN_TEXTURE_OR_SOURCE_BYTES_CHANGED')
        report.update(result='DCC_COPY_REOPENED', output=output.name, output_sha256=file_hash(output),
                      rollback='DISCARD_OUTPUT_COPY')


def main():
    dcc, mode, source, output, previous = sys.argv[sys.argv.index('--') + 1:]
    out = Path(output)
    report = {'schema': 'mesh-scout-geometry-repair/v1', 'mode': mode}
    try:
        execute(dcc, mode, Path(source), out, Path(previous), report)
    except Exception as error:
        for suffix in ('.ma', '.blend'):
            (out / ('repaired' + suffix)).unlink(missing_ok=True)
        report.update(status='HOLD', result=type(error).__name__, reason=str(error))
    (out / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return report['status'] == 'PASS'


if __name__ == '__main__':
    sys.modules['repair_scene'] = sys.modules[__name__]
    if not main():
        raise SystemExit(1)

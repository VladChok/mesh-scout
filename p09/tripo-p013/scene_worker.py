"""Process one exported Maya asset in an isolated mayapy process."""
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tripo-p01'), str(HERE.parent / 'tripo-p01/dependencies'),
                str(HERE.parent / 'payload/maya'), str(HERE.parent / 'tools/maya-quads')]

import repair_maya as maya
from repair_scene import file_hash, fingerprint, grouped_uv, plan, remapped, verify
from mesh_scout_clean_maya import mesh_snapshot
from local_seams import preview_local, validate_corner_data
from import_job import shading_proof


def save(path):
    maya.cmds.file(rename=str(path))
    maya.cmds.file(save=True, type='mayaBinary')


def addresses(shape):
    from MeshScout_Quads import _Source

    mesh = _Source(shape)
    uv = {name: tuple(zip(*mesh.fn.getUVs(name))) for name in mesh.uv}
    shaders = [maya.om.MFnDependencyNode(shader).name() for shader in mesh.shaders]
    corners = {}
    for i, triangles in enumerate(mesh.tess):
        slots = {vertex: k for k, vertex in enumerate(mesh.faces[i])}
        shader = shaders[mesh.shader_ids[i]]
        for tri in triangles:
            rows = tuple((tuple(mesh.points[v]), tuple(uv[name][mesh.uv[name][i][slots[v]]] for name in uv)) for v in tri)
            key = min(rows[j:] + rows[:j] for j in range(3)), shader
            normals = tuple(tuple(mesh.normals[mesh.normal_ids[i][slots[v]]]) for v in tri)
            offset = rows.index(key[0][0])
            corners.setdefault(key, []).append(normals[offset:] + normals[:offset])
    return corners


def run_quads(folder, before, textures):
    from quad_guard import build_verified_copies, changed_incidence, edge_incidence

    baseline = {shape: addresses(shape) for shape in before}
    edges = {shape: edge_incidence(maya._fn(shape)) for shape in before}
    copies = build_verified_copies(before, edges)
    output = folder / 'smart-quads.pending.mb'
    save(output)
    maya.load(output)
    if maya.texture_hashes() != textures or copies.keys() != baseline.keys():
        raise ValueError('QUADS_TEXTURE_OR_PARTS_CHANGED')
    for source, row in copies.items():
        shape = row['shape']
        if changed_incidence(edges[source], edge_incidence(maya._fn(shape))):
            raise ValueError('QUADS_EDGE_INCIDENCE_CHANGED_ON_READBACK')
        old = baseline[source]
        new = addresses(shape)
        if old.keys() != new.keys():
            raise ValueError('QUADS_TRIANGLE_UV_OR_MATERIAL_CHANGED')
        for key, a in old.items():
            b = new[key]
            if len(a) != len(b) or any(math.dist(v, w) > 1e-5 for x, y in zip(sorted(a), sorted(b))
                                       for v, w in zip(x, y)):
                raise ValueError('QUADS_NORMAL_OR_COVERAGE_CHANGED')
    if any(maya.cmds.getAttr(shape + '.visibility') for shape in before):
        raise ValueError('QUADS_SOURCE_VISIBILITY_HOLD')
    output.rename(folder / 'Smart Quads.mb')
    return {'status': 'PASS', 'quads': sum(row['quads'] for row in copies.values()),
            'triangles': sum(row['triangles'] for row in copies.values()),
            'parts': {source: row['shape'] for source, row in copies.items()}}


def process(folder, report, *, topology_options=None):
    request = json.loads((folder / 'request.json').read_bytes())
    source = folder / 'source.mb'
    if file_hash(source) != request['source_sha256']:
        raise ValueError('STAGED_SOURCE_CHANGED')
    maya.load(source)
    names = maya.objects()
    actual = sorted(fingerprint(mesh_snapshot(name)) for name in names)
    if not names or actual != request['meshes']:
        raise ValueError('EXPORT_CHANGED_MESH_DATA')
    shading = shading_proof(names)
    if shading != request['shading']:
        raise ValueError('EXPORT_CHANGED_SHADING')
    textures = shading['textures']
    before = {name: maya.state(name) for name in names}
    rows = {}
    mappings = {}
    report['parts'] = rows
    for name, state in before.items():
        mapping, row = plan(state, tolerance_percent=request['tolerance'])
        strict_hold = row.get('reason')
        opposing = strict_hold == 'TOPOLOGY_WELD_HOLD: OPPOSING_COINCIDENT_SURFACES'
        open_border = strict_hold == 'TOPOLOGY_WELD_HOLD: OPEN_BOUNDARY_WITH_SEAM_CANDIDATES'
        topology_hold = open_border or strict_hold in {
            'TOPOLOGY_WELD_HOLD: PROTECTED_FACE_GROUP_BOUNDARY',
            'TOPOLOGY_WELD_HOLD: PROTECTED_VERTEX_GROUP_BOUNDARY',
            'TOPOLOGY_WELD_HOLD: AMBIGUOUS_BOUNDARY_EDGE',
            'TOPOLOGY_WELD_HOLD: NON_OPPOSITE_BOUNDARY_EDGE',
        }
        if mapping is None and (opposing or topology_hold or strict_hold in {
            'TOPOLOGY_WELD_HOLD: SOURCE_NONMANIFOLD_EDGE',
            'TOPOLOGY_WELD_HOLD: SOURCE_INCONSISTENT_WINDING',
            'TOPOLOGY_WELD_HOLD: REPEATED_GEOMETRIC_FACE',
        }):
            try:
                if topology_hold:
                    validate_corner_data(state)
                options = topology_options(name, state) if topology_hold and topology_options else {}
                mapping, row = preview_local(state['points'], state['faces'], state['materials'], grouped_uv(state),
                                             protect_opposing=opposing, topology_witness=topology_hold, **options)
            except ValueError as error:
                row['local_reason'] = str(error)
            else:
                row['status'] = 'PARTIAL' if topology_hold else 'PASS'
                row['strict_hold_reason'] = strict_hold
        rows[name] = row
        if mapping is None:
            mapping = list(range(len(state['points'])))
        mappings[name] = remapped(mapping, state)
        if len(mappings[name][0]) < len(state['points']):
            maya.check_writable(name)
            maya.write(name, state, *mappings[name])
    output = folder / 'repair.pending.mb'
    save(output)
    maya.load(output)
    if maya.texture_hashes() != textures or maya.objects() != names or file_hash(source) != request['source_sha256']:
        raise ValueError('REPAIR_TEXTURE_SOURCE_OR_PARTS_CHANGED')
    for name, state in before.items():
        delta = rows[name].get('shape_deviation', 0)
        verify(name, state, maya.state(name), *mappings[name], displacement=delta)
    output.rename(folder / 'Repair.mb')
    report.update(status='PASS', job=request['job'], repair='Repair.mb', textures=len(textures),
                  vertices_merged=sum(len(before[name]['points']) - len(part[0]) for name, part in mappings.items()),
                  held_parts=sum(row['status'] == 'HOLD' for row in rows.values()),
                  partial_parts=sum(row['status'] == 'PARTIAL' for row in rows.values()))
    if request['quads']:
        try:
            report['quads'] = run_quads(folder, names, textures)
        except (IndexError, KeyError, OSError, RuntimeError, ValueError) as error:
            report['quads'] = {'status': 'HOLD', 'reason': str(error)}
    report['scene_sha256'] = {name: file_hash(folder / name) for name, ready in (
        ('Repair.mb', True), ('Smart Quads.mb', report.get('quads', {}).get('status') == 'PASS')) if ready}
    if request.get('viewport'):
        from presentation import export_transfer

        scene = 'Smart Quads.mb' if 'Smart Quads.mb' in report['scene_sha256'] else 'Repair.mb'
        try:
            if file_hash(folder / scene) != report['scene_sha256'][scene]:
                raise ValueError('PRESENT_SAVED_SCENE_HASH_HOLD')
            maya.load(folder / scene)
            parts = report['quads']['parts'] if scene == 'Smart Quads.mb' else {name: name for name in names}
            report['viewport_sha256'] = export_transfer(folder, parts, scene)
            report['viewport_scene'] = scene
        except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            report['viewport_reason'] = str(error)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    report = {'status': 'HOLD'}
    try:
        process(folder, report)
    except (KeyError, OSError, RuntimeError, ValueError) as error:
        report['reason'] = str(error)
    (folder / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    sys.exit(0 if report['status'] == 'PASS' else 1)

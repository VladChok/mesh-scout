"""Round trip the two authorized fixture draws through GLB and a native Maya mesh."""
import argparse
import json
from pathlib import Path
import shutil
import sys
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'tripo-p018')]
from read_capture import read
from weld_routes import options


def create_mesh(maya, doc, draws):
    if len(draws) != 2 or any(set(row['node']) != {'name', 'mesh'} for row in draws):
        raise ValueError('PROVENANCE_FIXTURE_LAYOUT')
    if [sorted(row['source_indices']) for row in draws] != [[0, 1, 3, 4], [1, 2, 4, 5]]:
        raise ValueError('PROVENANCE_FIXTURE_GPU_IDS')
    if any(not row['trace']['fixtureContract'] for row in draws):
        raise ValueError('PROVENANCE_FIXTURE_SHADER_CONTRACT')
    points, faces, uvs, normals, source_ids = [], [], [], [], []
    material_segments = []
    for draw in draws:
        offset = len(points)
        data = draw['values']
        points.extend(data['POSITION'])
        uvs.extend(data['TEXCOORD_0'])
        normals.extend(data['NORMAL'])
        added = [[offset + v for v in face] for face in draw['faces']]
        material_segments.append((len(faces), len(faces) + len(added), draw['primitive']['material']))
        faces.extend(added)
        source_ids.extend(draw['source_indices'])
    cmds, om = maya.cmds, maya.om
    parent = cmds.createNode('transform', name='CaptureFixture')
    fn = om.MFnMesh()
    corners = [v for face in faces for v in face]
    shape = fn.create([om.MPoint(*point) for point in points], [3] * len(faces), corners,
                      parent=om.MSelectionList().add(parent).getDependNode(0))
    fn.setUVs(*zip(*uvs))
    fn.assignUVs([3] * len(faces), corners)
    if set(normals) != {(0.0, 0.0, 1.0)}:
        raise ValueError('PROVENANCE_FIXTURE_NORMALS')
    corner_faces = [i for i in range(len(faces)) for _ in range(3)]
    fn.lockFaceVertexNormals(corner_faces, corners)
    fn.setFaceVertexNormals([om.MVector(*normals[v]) for v in corners], corner_faces, corners)
    mesh = om.MFnDagNode(shape).fullPathName()
    for start, end, material in material_segments:
        shader = cmds.shadingNode('lambert', asShader=True, name='DrawMaterial#')
        label = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='DrawSG#')
        color = doc['materials'][material]['pbrMetallicRoughness']['baseColorFactor'][:3]
        cmds.setAttr(shader + '.color', *color, type='double3')
        cmds.connectAttr(shader + '.outColor', label + '.surfaceShader')
        cmds.sets([f'{mesh}.f[{i}]' for i in range(start, end)], edit=True, forceElement=label)
    return mesh, points, faces, source_ids


def run(runtime, capture, out):
    sys.path.insert(0, str(runtime / 'tripo-p013'))
    from scene_worker import file_hash, maya, process, save, shading_proof
    from import_job import snapshot_hash

    receipt = json.loads((capture / 'capture.json').read_bytes())
    if receipt.get('fixture') is not True:
        raise ValueError('PROVENANCE_FIXTURE_MODE_REQUIRED')
    digest, doc, draws = read(capture / 'webgl.glb', receipt['sha256'])
    if len(draws) != 2 or any(row['trace'] is None for row in draws) or draws[0]['trace']['domain'] != draws[1]['trace']['domain']:
        raise ValueError('PROVENANCE_FIXTURE_DOMAINS_DIFFER')
    out.mkdir()
    source = out / 'source.mb'
    mesh, points, faces, ids = create_mesh(maya, doc, draws)
    save(source)
    maya.load(source)
    state = maya.state(mesh)
    if [list(p) for p in points] != state['points'] or faces != state['faces']:
        raise ValueError('PROVENANCE_MAYA_MAPPING_CHANGED')
    binding = file_hash(source)
    request = {'job': str(uuid4()), 'source_sha256': binding, 'meshes': [snapshot_hash(mesh)],
               'shading': shading_proof([mesh]), 'tolerance': 0, 'quads': False}
    result = {'glb_sha256': digest, 'maya_source_sha256': binding, 'source_indices_in_maya_order': ids}
    for route in ('A', 'AC-id'):
        folder = out / route
        folder.mkdir()
        shutil.copy2(source, folder / 'source.mb')
        (folder / 'request.json').write_text(json.dumps(request), encoding='utf-8')

        def configure(name, staged):
            if name != mesh or staged['points'] != state['points'] or staged['faces'] != faces:
                raise ValueError('PROVENANCE_MAYA_MAPPING_CHANGED')
            return options(route, staged, ids)

        report = {}
        process(folder, report, topology_options=configure)
        maya.load(folder / 'Repair.mb')
        final = maya.state(mesh)
        result[route] = {'vertices_merged': report['vertices_merged'], 'open_edges': final['metrics']['boundary_edges'],
                         'faces': final['faces'], 'cross_pairs': report['parts'][mesh].get('cross_component_paired_edges', 0)}
    if result['A']['vertices_merged'] or result['AC-id']['vertices_merged'] != 2 or result['AC-id']['cross_pairs'] != 1:
        raise ValueError('PROVENANCE_MAYA_WELD_FIXTURE_FAILED')
    (out / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('runtime', 'capture', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    try:
        run(args.runtime.resolve(), args.capture.resolve(), args.output.resolve())
    finally:
        from maya import standalone
        standalone.uninitialize()

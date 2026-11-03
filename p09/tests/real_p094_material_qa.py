"""Opt-in isolated DCC QA. Never run in an interactive Blender/Maya session.

Stages: ordinary Python prepare; Blender --background ... -- blender; mayapy maya.
All generated data belongs to --work. No installed scripts or live receivers used.
"""
import argparse
import copy
import hashlib
import json
import struct
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'p09/payload/maya'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def inputs(root):
    return {p.relative_to(root / 'fixtures').as_posix(): sha(p)
            for p in (root / 'fixtures').rglob('*') if p.is_file()}


def prepare(root):
    import shutil
    import maya_convert
    demo = REPO / 'demo'
    fixtures = root / 'fixtures'
    fixtures.mkdir(parents=True, exist_ok=True)
    for name in ('sample-scene.gltf', 'mesh.bin', 'sample-triangle.obj',
                 'sample-triangle.mtl', 'textures/albedo.png', 'textures/gpu-albedo.png'):
        dst = fixtures / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(demo / name, dst)
    doc = json.loads((fixtures / 'sample-scene.gltf').read_text('utf-8'))
    cases = [{'file': 'sample-scene.gltf', 'names': ['Fixture albedo'], 'meshes': 1},
             {'file': 'sample-triangle.obj', 'names': ['Demo'], 'meshes': 1}]
    # Distinct raw PNGs catch swapped material assignments, not merely file counts.
    for label, names in (
        ('spaces-unicode', ['Fixture albedo', 'Ткань 漢字:01']),
        ('literal-escape', ['MatFBXASC032A', 'Mat A']),
        ('duplicate-label', ['Repeated', 'Repeated']),
        ('alias-collision', ['A', maya_convert.fbx_material_alias(0, 'A')]),
    ):
        d = copy.deepcopy(doc)
        d['nodes'] = [{'name': 'P094_Left', 'mesh': 0},
                      {'name': 'P094_Right', 'mesh': 1, 'translation': [2, 0, 0]}]
        d['scenes'][0]['nodes'] = [0, 1]
        d['meshes'] = [copy.deepcopy(d['meshes'][0]), copy.deepcopy(d['meshes'][0])]
        d['meshes'][1]['primitives'][0]['material'] = 1
        d['materials'] = [copy.deepcopy(d['materials'][0]), copy.deepcopy(d['materials'][0])]
        for index, name in enumerate(names):
            d['materials'][index]['name'] = name
            d['materials'][index]['pbrMetallicRoughness']['baseColorTexture']['index'] = index
        d['images'].append({'uri': 'textures/gpu-albedo.png'})
        d['textures'].append({'source': 1})
        file = label + '.gltf'
        write(fixtures / file, d)
        cases.append({'file': file, 'names': names, 'meshes': 2})
    regression = copy.deepcopy(doc)
    regression['nodes'][0].update(name='P09_Triangle', translation=[1, 2, 3])
    regression['materials'][0]['name'] = 'P09_Albedo'
    write(fixtures / 'p09.gltf', regression)
    binary = bytearray((fixtures / 'mesh.bin').read_bytes())
    binary.extend(b'\0' * (-len(binary) % 4))
    image = (fixtures / 'textures/albedo.png').read_bytes()
    regression['bufferViews'].append({'buffer': 0, 'byteOffset': len(binary), 'byteLength': len(image)})
    regression['images'] = [{'bufferView': len(regression['bufferViews']) - 1, 'mimeType': 'image/png'}]
    binary.extend(image)
    regression['buffers'] = [{'byteLength': len(binary)}]
    binary.extend(b'\0' * (-len(binary) % 4))
    data = json.dumps(regression, separators=(',', ':')).encode('utf-8')
    data += b' ' * (-len(data) % 4)
    glb = (struct.pack('<III', 0x46546c67, 2, 28 + len(data) + len(binary)) +
           struct.pack('<II', len(data), 0x4e4f534a) + data +
           struct.pack('<II', len(binary), 0x004e4942) + binary)
    (fixtures / 'p09.glb').write_bytes(glb)
    cases += [{'file': f, 'names': ['P09_Albedo'], 'meshes': 1} for f in ('p09.gltf', 'p09.glb')]
    write(root / 'cases.json', cases)
    write(root / 'input-hashes-before.json', inputs(root))


def blender(root):
    import bpy
    import maya_convert
    assert bpy.app.background, 'Headless process required'
    reports = []
    for case in json.loads((root / 'cases.json').read_text('utf-8')):
        source = root / 'fixtures' / case['file']
        out = root / 'converted' / case['file']
        sys.argv = ['qa', '--', str(source), str(out)]
        maya_convert.main()
        manifest = json.loads((out / 'material_manifest.json').read_text('utf-8'))
        aliases = [m['fbx_name'] for m in manifest['materials']]
        assert len(aliases) == len(set(aliases)) == case['meshes']
        assert sorted(m['name'] for m in manifest['materials']) == sorted(case['names'])
        if source.suffix == '.gltf' or source.suffix == '.glb':
            assert sorted(m['source_material_index'] for m in manifest['materials']) == list(range(case['meshes']))
        assert '_mesh_scout_material_identity' not in sys.modules
        assert '_mesh_scout_material_identity' not in bpy.context.preferences.addons
        mesh_data = []
        for obj in bpy.data.objects:
            if obj.type != 'MESH':
                continue
            slots = [mat.name for mat in obj.data.materials]
            mesh_data.append({'name': obj.name, 'vertices': len(obj.data.vertices),
                'triangles': len(obj.data.polygons), 'uv_sets': [uv.name for uv in obj.data.uv_layers],
                'uv_coordinates': [list(v.uv) for v in obj.data.uv_layers.active.data],
                'world_vertices_m': [list(obj.matrix_world @ v.co) for v in obj.data.vertices],
                'slots': slots, 'polygon_materials': [slots[p.material_index] for p in obj.data.polygons]})
        assert len(mesh_data) == case['meshes']
        for image in manifest['images']:
            assert sha(out / 'textures' / image['name']) == image['sha256']
        reports.append({'case': case['file'], 'source_names': case['names'],
                        'meshes': mesh_data, 'manifest': manifest})
    assert inputs(root) == json.loads((root / 'input-hashes-before.json').read_text('utf-8'))
    write(root / 'blender-evidence.json', {'version': bpy.app.version_string,
          'build_hash': bpy.app.build_hash.decode(), 'cases': reports, 'input_bytes_unchanged': True})
    print('P094_BLENDER_PASS')


def maya(root):
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import maya.mel as mel
    import maya.api.OpenMaya as om
    import mesh_scout_maya as bridge
    from mesh_scout_receiver import Receiver
    # This function is called only by a separate mayapy executable, never GUI Maya.
    cmds.file(new=True, force=True)
    sentinel = cmds.polyCube(name='P09_Triangle')[0]
    cmds.setAttr(sentinel + '.translate', 17, 23, 31)
    cmds.setAttr(sentinel + '.rotate', 11, 29, -13)
    cmds.setAttr(sentinel + '.scale', 2, 3, 4)
    camera = cmds.camera(name='P094_QA_Camera')[0]
    cmds.setAttr(camera + '.translate', -8, 12, 19)
    cmds.namespace(add='ExistingJob')
    mat = cmds.shadingNode('phong', asShader=True, name='P09_Albedo')
    cmds.setAttr(mat + '.color', .2, .3, .4, type='double3')
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='P094_SentinelSG')
    cmds.connectAttr(mat + '.outColor', sg + '.surfaceShader')
    cmds.sets(sentinel, edit=True, forceElement=sg)
    cases = json.loads((root / 'blender-evidence.json').read_text('utf-8'))['cases']
    for case in cases:
        for item in case['manifest']['materials']:
            for name in (item['fbx_name'], 'ExistingJob:' + item['fbx_name']):
                if not cmds.objExists(name):
                    shader = cmds.shadingNode('phong', asShader=True, name=name)
                    cmds.setAttr(shader + '.color', .7, .1, .8, type='double3')
    cmds.loadPlugin('fbxmaya', quiet=True)
    mel.eval('FBXImportMode -v "merge";')

    def snapshot():
        nodes = {}
        for node in cmds.ls(long=True):
            kind = cmds.nodeType(node)
            row = {'name': node, 'type': kind}
            if kind == 'transform':
                row['matrix'] = cmds.xform(node, query=True, worldSpace=True, matrix=True)
                row['parent'] = cmds.listRelatives(node, parent=True, fullPath=True) or []
            if kind == 'mesh':
                sel = om.MSelectionList(); sel.add(node)
                fn = om.MFnMesh(sel.getDagPath(0))
                row['points'] = [list(p) for p in fn.getPoints(om.MSpace.kObject)]
                row['uvs'] = [list(a) for a in fn.getUVs()]
                row['sg'] = sorted(cmds.listConnections(node, type='shadingEngine') or [])
            if kind in ('phong', 'lambert'):
                row['color'] = cmds.getAttr(node + '.color')
                row['inputs'] = sorted(cmds.listConnections(node + '.color', source=True, destination=False, plugs=True) or [])
            if kind == 'camera':
                row['focalLength'] = cmds.getAttr(node + '.focalLength')
            if kind == 'file':
                row['path'] = cmds.getAttr(node + '.fileTextureName')
                row['colorspace'] = cmds.getAttr(node + '.colorSpace')
            nodes[cmds.ls(node, uuid=True)[0]] = row
        return nodes

    rec = Receiver('chrome-extension://' + 'a'*32, 'b'*40, port=0, import_root=root / 'receipts')
    bridge._STATE['receiver'] = rec
    results = []
    try:
        for case in cases:
            before = snapshot()
            namespaces = set(cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True))
            jid = str(uuid.uuid4())
            folder = root / 'receipts' / jid
            folder.mkdir(parents=True)
            rec.jobs[jid] = {'status': 'queued', 'originals_dir': str(folder), 'warnings': []}
            out = root / 'converted' / case['case']
            bridge._import_maya(jid, out / 'import.fbx', out / 'material_manifest.json')
            actual = json.loads((folder / 'receipt.json').read_text('utf-8'))
            assert actual['status'] == 'done' and actual['linked_images'] == len(case['manifest']['materials']), actual
            assert actual['missing_assets'] == 0 and not any('AMBIGUOUS' in w for w in actual['warnings'])
            assert mel.eval('FBXImportMode -q;') == 'merge'
            after = snapshot()
            assert all(after.get(key) == val for key, val in before.items()), 'Existing node mutated'
            assert namespaces.issubset(set(cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True)))
            ns = actual['maya_namespace']
            rows = []
            for mesh in cmds.ls(ns + ':*', type='mesh', long=True):
                selection = om.MSelectionList(); selection.add(mesh)
                fn = om.MFnMesh(selection.getDagPath(0))
                transform = cmds.listRelatives(mesh, parent=True)[0].split(':')[-1]
                expected = next((x for x in case['meshes'] if x['name'] == transform), None)
                # OBJ importer adds the shape's name to the transform in some versions.
                if expected is None and len(case['meshes']) == 1:
                    expected = case['meshes'][0]
                assert expected, transform
                points = sorted([list(p)[:3] for p in fn.getPoints(om.MSpace.kWorld)])
                # Blender's Z-up world basis -> Maya Y-up; metres -> centimetres.
                expected_points = sorted([[p[0]*100, p[2]*100, -p[1]*100]
                                          for p in expected['world_vertices_m']])
                assert all(abs(a-b) < .002 for p,q in zip(points, expected_points) for a,b in zip(p,q)), (points, expected_points)
                u,v = fn.getUVs()
                actual_uv = sorted(zip(u,v))
                assert len(actual_uv) == 3
                assert all(abs(a-b)<1e-5 for p,q in zip(actual_uv, sorted(expected['uv_coordinates'])) for a,b in zip(p,q))
                groups = cmds.listConnections(mesh, type='shadingEngine') or []
                assert len(groups) == 1
                shader = cmds.listConnections(groups[0] + '.surfaceShader', source=True, destination=False)[0]
                alias = shader.split(':')[-1]
                assert shader == ns + ':' + alias and alias == expected['polygon_materials'][0]
                item = next(x for x in case['manifest']['materials'] if x['fbx_name'] == alias)
                file_node = cmds.listConnections(shader + '.color', source=True, destination=False, type='file')[0]
                path = Path(cmds.getAttr(file_node + '.fileTextureName'))
                expected_sha = next(x['sha256'] for x in case['manifest']['images'] if x['name'] == item['textures']['baseColor'])
                assert path.is_file() and sha(path) == expected_sha
                assert cmds.getAttr(file_node + '.colorSpace') == 'sRGB'
                # Independent source-side expected PNG catches wrong/swap mappings.
                texture_index = 1 if transform == 'P094_Right' else 0
                source_image = root / 'fixtures/textures' / ('gpu-albedo.png' if texture_index else 'albedo.png')
                assert sha(source_image) == expected_sha
                rows.append({'mesh': mesh, 'vertices': fn.numVertices, 'triangles': cmds.polyEvaluate(mesh, triangle=True),
                    'uv_sets': cmds.polyUVSet(mesh, query=True, allUVSets=True), 'uv_coordinates': actual_uv,
                    'world_vertices_cm': points, 'shading_engine': groups[0], 'shader': shader,
                    'source_material': item['name'], 'fbx_alias': alias, 'file_node': file_node,
                    'png_path': '$QA_ROOT/' + path.relative_to(root).as_posix(), 'png_exists': True,
                    'source_png_sha256': sha(source_image), 'linked_png_sha256': sha(path), 'colorspace': 'sRGB',
                    'connection': file_node + '.outColor -> ' + shader + '.color'})
            transforms = [v for v in before.values() if v['type'] == 'transform']
            actual['originals_dir'] = '$QA_ROOT/receipts/' + jid
            results.append({'case': case['case'], 'receipt': actual, 'meshes': rows,
                'existing_nodes_checked': len(before), 'existing_nodes_unchanged': True,
                'existing_transform_matrices': transforms, 'fbx_import_mode_restored': True})
        # A real Maya namespace collision/ambiguity, not a fabricated duplicate list.
        ns = 'QA_Ambiguous'
        cmds.namespace(add=ns); cmds.namespace(add=ns + ':Nested')
        alias = cases[0]['manifest']['materials'][0]['fbx_name']
        one = cmds.shadingNode('phong', asShader=True, name=ns + ':' + alias)
        two = cmds.shadingNode('phong', asShader=True, name=ns + ':Nested:' + alias)
        assert bridge._match_imported_material([one, two], ns, {'name': 'Fixture albedo', 'fbx_name': alias}) is None
        assert bridge._match_imported_material(['ExistingJob:' + alias], ns, {'name': 'Fixture albedo', 'fbx_name': alias}) is None
        # Backend failure must clean up only its new nodes, preserving the last user action.
        before = snapshot()
        original = bridge._add_texture_nodes
        def fail(*unused):
            raise RuntimeError('QA injected texture failure')
        bridge._add_texture_nodes = fail
        jid = str(uuid.uuid4()); rec.jobs[jid] = {'status': 'queued', 'warnings': []}
        out = root / 'converted/sample-scene.gltf'
        try:
            bridge._import_maya(jid, out / 'import.fbx', out / 'material_manifest.json')
            raise AssertionError('Injected failure was ignored')
        except RuntimeError as exc:
            assert str(exc) == 'QA injected texture failure'
        finally:
            bridge._add_texture_nodes = original
        assert snapshot() == before, 'Failure cleanup changed pre-existing nodes'
        assert mel.eval('FBXImportMode -q;') == 'merge'
        assert inputs(root) == json.loads((root / 'input-hashes-before.json').read_text('utf-8'))
        write(root / 'maya-evidence.json', {'maya': cmds.about(version=True), 'api': cmds.about(apiVersion=True),
            'fbx_plugin': cmds.pluginInfo('fbxmaya', query=True, version=True), 'units': cmds.currentUnit(query=True, linear=True),
            'up_axis': cmds.upAxis(query=True, axis=True), 'cases': results,
            'ambiguous_real_materials_rejected': True, 'foreign_namespace_rejected': True,
            'injected_failure_cleanup_preserves_existing_nodes': True,
            'source_bytes_unchanged': True, 'scene_has_filename': bool(cmds.file(query=True, sceneName=True))})
        print('P094_MAYA_PASS')
    finally:
        rec.close()
        maya.standalone.uninitialize()


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'blender', 'maya'])
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args(argv)
    args.work.mkdir(parents=True, exist_ok=True)
    globals()[args.stage](args.work.resolve())

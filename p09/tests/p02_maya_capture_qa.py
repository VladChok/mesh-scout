"""Evaluate the real Clean Import transaction in disposable mayapy with no server."""
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import sys
import uuid
from collections import Counter
from types import SimpleNamespace

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
from p02_dcc_driver import PAYLOAD, REPO, load_json, read_glb, sha, write_json

sys.path.insert(0, str(PAYLOAD))
from real_p096_clean_qa import scene_snapshot


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def accessor(doc, binary, index):
    item = doc['accessors'][index]
    view = doc['bufferViews'][item['bufferView']]
    count = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[item['type']]
    kind = {5121: 'B', 5123: 'H', 5125: 'I', 5126: 'f'}[item['componentType']]
    fmt = '<' + kind * count
    step = struct.calcsize(fmt)
    stride = view.get('byteStride', step)
    assert view['buffer'] == 0 and not item.get('sparse') and not item.get('normalized')
    start = view.get('byteOffset', 0) + item.get('byteOffset', 0)
    return [struct.unpack_from(fmt, binary, start + stride * i) for i in range(item['count'])]


def key(point):
    return tuple(round(a, 3) for a in point)


def source_faces(source):
    # Based on the raw accessor -> final Maya comparison in R1 verify_job.py.
    # Only the owned identity-transform triangle fixtures are supported.
    doc, binary, images = read_glb(source)
    identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    assert all(n.get('matrix', identity) == identity and not any(k in n for k in ('translation', 'rotation', 'scale'))
               for n in doc['nodes'] if 'mesh' in n or 'children' in n)
    primitives = [p for mesh in doc['meshes'] for p in mesh['primitives']]
    points = [p for prim in primitives for p in accessor(doc, binary, prim['attributes']['POSITION'])]
    low = [min(p[k] for p in points) * 100 for k in range(3)]
    high = [max(p[k] for p in points) * 100 for k in range(3)]
    offset = [(low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2]
    expected = {}
    for prim in primitives:
        assert prim.get('mode', 4) == 4
        positions = accessor(doc, binary, prim['attributes']['POSITION'])
        uvs = accessor(doc, binary, prim['attributes']['TEXCOORD_0'])
        normals = accessor(doc, binary, prim['attributes']['NORMAL'])
        indices = [i[0] for i in accessor(doc, binary, prim['indices'])]
        material = doc['materials'][prim['material']]['pbrMetallicRoughness']['baseColorTexture']
        image = images[doc['textures'][material['index']]['source']]
        for at in range(0, len(indices), 3):
            corners = {}
            for i in indices[at:at + 3]:
                position = [p * 100 - o for p, o in zip(positions[i], offset)]
                corners[key(position)] = (position, (uvs[i][0], 1 - uvs[i][1]), normals[i])
            face = tuple(sorted(corners))
            assert len(corners) == 3 and face not in expected, 'Reference triangle is ambiguous'
            expected[face] = (corners, image)
    return expected


def pathsafe_snapshot(snapshot, work):
    public = {}
    for uid, record in snapshot.items():
        item = dict(record)
        if item['type'] == 'file':
            path = Path(item['path']).resolve()
            assert path.is_relative_to(work)
            item['path'] = '$QA/' + path.relative_to(work).as_posix()
        public[uid] = item
    return public


def make_sentinel(work):
    import maya.cmds as cmds
    import maya.mel as mel

    assert cmds.about(batch=True) and not cmds.file(q=True, sceneName=True)
    cmds.loadPlugin('fbxmaya', quiet=True)
    mel.eval('FBXImportMode -v "merge";')
    cube = cmds.polyCube(name='CapturedAsset_GEO')[0]
    cmds.setAttr(cube + '.translate', 13, 21, -9)
    cmds.setAttr(cube + '.rotate', 5, 11, 17)
    cmds.setAttr(cube + '.scale', 2, 3, 4)
    mat = cmds.shadingNode('standardSurface', asShader=True, name='CapturedAsset_MAT')
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name='SentinelSG')
    file = cmds.shadingNode('file', asTexture=True, name='SentinelFile')
    png = work / 'sentinel.png'
    shutil.copyfile(REPO / 'demo/textures/albedo.png', png)
    cmds.setAttr(file + '.fileTextureName', str(png), type='string')
    cmds.setAttr(file + '.colorSpace', 'sRGB', type='string')
    cmds.connectAttr(file + '.outColor', mat + '.baseColor')
    cmds.connectAttr(mat + '.outColor', sg + '.surfaceShader')
    cmds.sets(cube, edit=True, forceElement=sg)
    cmds.camera(name='SentinelCamera')
    cmds.namespace(add='OwnerNamespace')
    cmds.namespace(set=':OwnerNamespace')


def validate_delivered(work, row, receipt, added):
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    import mesh_scout_clean_maya as clean

    n = row['parts']
    info = receipt['clean_maya_receipt']
    assert receipt['clean_status'] == 'CLEAN_PASS' and receipt['clean_delivered'] is True
    assert receipt['status'] == 'done' and receipt['rollback']['status'] == 'NOT_REQUIRED'
    assert receipt['linked_images'] == n and receipt['missing_assets'] == 0
    assert info['source_glb_sha256'] == row['source_sha256']
    assert len(info['meshes']) == len(info['materials']) == n
    types = Counter(v['type'] for v in added.values())
    assert types == {'mesh': n, 'transform': n + int(n > 1), 'standardSurface': n,
                     'shadingEngine': n, 'materialInfo': n, 'place2dTexture': n, 'file': n}, types
    prefix = info['asset_name']
    assert prefix.startswith('CapturedAsset_')  # intentional sentinel name collision
    assert all(v['name'].rsplit('|', 1)[-1].startswith(prefix + '_') for v in added.values())
    assert all(':' not in v['name'] and 'MS_' not in v['name'] for v in added.values())
    root = info['root']
    assert root == '|' + prefix + ('_GEO' if n == 1 else '_GRP')
    trs = {k: list(cmds.getAttr(root + '.' + k)[0]) for k in ('translate', 'rotate', 'scale')}
    assert trs == info['TRS'] == {'translate': [0, 0, 0], 'rotate': [0, 0, 0], 'scale': [1, 1, 1]}
    matrix = cmds.xform(root, q=True, ws=True, matrix=True)
    assert matrix == [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    pivots = {k: cmds.xform(root, q=True, ws=True, **{k: True}) for k in ('rotatePivot', 'scalePivot')}
    assert all(max(map(abs, p)) < .001 for p in pivots.values())
    bbox = cmds.exactWorldBoundingBox([m['name'] for m in info['meshes']])
    assert bbox == info['resulting_bbox']
    assert max(abs(bbox[1]), abs(bbox[0] + bbox[3]) / 2, abs(bbox[2] + bbox[5]) / 2) < .001
    source = work / 'inputs' / (row['case'] + '.glb')
    expected = source_faces(source)
    graph_by_sg = {}
    graphs = []
    texture_dir = work / 'converted' / row['case'] / 'textures'
    for graph in info['materials']:
        shader, sg, file = [graph[k].lstrip(':') for k in ('shader', 'sg', 'file')]
        assert cmds.nodeType(shader) == 'standardSurface' and cmds.nodeType(file) == 'file'
        assert cmds.listConnections(shader + '.baseColor', s=True, d=False, p=True) == [file + '.outColor']
        assert cmds.listConnections(sg + '.surfaceShader', s=True, d=False, p=True) == [shader + '.outColor']
        png = Path(cmds.getAttr(':' + file + '.fileTextureName')).resolve()
        assert png.is_relative_to(texture_dir) and png.is_file()
        png_sha = sha(png)
        assert png_sha == graph['png_sha256'] and png_sha in row['embedded_png_sha256']
        assert cmds.getAttr(':' + file + '.colorSpace') == 'sRGB'
        graph_by_sg[sg] = png_sha
        graphs.append(dict(shader=shader, shading_group=sg, file=file, texture=png.name,
                           exists=True, color_space='sRGB', png_sha256=png_sha))
    assert len(set(graph_by_sg.values())) == n
    mesh_rows = []
    position_error = uv_error = 0.0
    normal_dot = 1.0
    corners = 0
    for mesh in info['meshes']:
        name = mesh['name']
        state = clean.mesh_snapshot(name)
        assert name.endswith('_GEOShape') and state['counts'] == [3] * 12
        assert len(state['points']) == 8 and state['metrics']['connected_components'] == 1
        assert state['hard_edges'] == 12 and state['metrics']['uv_shells'] == 6
        fn = clean._fn(name)
        assert len(state['uvs']) == 1
        uv_name, uv = next(iter(state['uvs'].items()))
        shells = fn.getUvShellsIds(uv_name)
        assert (shells[0] if isinstance(shells[0], int) else shells[1]) == 6
        sets, ids = fn.getConnectedShaders(0)
        assert len(set(ids)) == 1  # one source BaseColor per owned test part
        for face_index, face in enumerate(state['faces']):
            winding = [key(state['points'][vertex]) for vertex in face]
            reference, expected_png = expected.pop(tuple(sorted(winding)))
            first = winding.index(next(iter(reference)))
            assert winding[first:] + winding[:first] == list(reference), 'Triangle winding changed'
            sg = om.MFnDependencyNode(sets[ids[face_index]]).name()
            assert graph_by_sg[sg] == expected_png, 'Swapped source face material'
            for i, vertex in enumerate(face):
                p = state['points'][vertex]
                want_position, want_uv, want_normal = reference[key(p)]
                at = face_index * 3 + i
                uv_id = uv['ids'][at]
                observed_uv = [uv['u'][uv_id], uv['v'][uv_id]]
                position_error = max(position_error, max(abs(a - b) for a, b in zip(p, want_position)))
                uv_error = max(uv_error, max(abs(a - b) for a, b in zip(observed_uv, want_uv)))
                normal = state['normals'][at]
                dot = sum(a * b for a, b in zip(normal, want_normal)) / (math.hypot(*normal) * math.hypot(*want_normal))
                normal_dot = min(normal_dot, dot)
                corners += 1
        mesh_rows.append({'name': name, **state['metrics'], 'hard_edges': state['hard_edges'],
                          'api_uv_shells': 6, 'sha256': digest(state), 'assigned_png_sha256': expected_png})
    assert not expected and corners == n * 36
    assert position_error < .001 and uv_error < 1e-5 and normal_dot > .9999
    return dict(root=root, root_TRS=trs, pivots=pivots, bbox_cm=bbox, meshes=mesh_rows, materials=graphs,
                new_node_types=dict(types), new_node_names=sorted(v['name'] for v in added.values()),
                corner_check=dict(corners=corners, triangles=corners // 3, position_max_error_cm=position_error,
                                  uv_convention='Maya(U,V)=(glTF.U,1-glTF.V)', uv_max_error=uv_error,
                                  normal_min_dot=normal_dot, position_tolerance_cm=.001,
                                  uv_tolerance=1e-5, normal_dot_threshold=.9999))


def run(work):
    assert not sys.flags.optimize and Path(sys.executable).name.lower() == 'mayapy.exe'
    assert Path(os.environ['MESHSCOUT_P02_QA_ROOT']).resolve() == work
    for variable in ('MAYA_APP_DIR', 'LOCALAPPDATA', 'APPDATA', 'MESHSCOUT_MAYA_IMPORT_ROOT',
                     'MAYA_PROJECT', 'TEMP', 'TMP', 'MAYA_MODULE_PATH', 'MAYA_SCRIPT_PATH', 'USERPROFILE'):
        assert Path(os.environ[variable]).resolve().is_relative_to(work)
    assert os.environ['MAYA_SKIP_USERSETUP_PY'] == '1'
    import maya.standalone
    maya.standalone.initialize(name='python')
    try:
        import maya.cmds as cmds
        import maya.mel as mel
        import mesh_scout_maya as bridge
        from mesh_scout_receiver import Receiver

        assert Path(cmds.internalVar(userAppDir=True)).resolve().is_relative_to(work)
        assert bridge._STATE['receiver'] is None and bridge._STATE['timer'] is None
        assert bridge.ORIGINALS == work / 'receipts' and not bridge.PAIR.exists()
        make_sentinel(work)
        versions = {'maya_product': cmds.about(version=True), 'maya_api': cmds.about(apiVersion=True),
                    'fbx': cmds.pluginInfo('fbxmaya', q=True, version=True), 'python': sys.version.split()[0]}
        assert versions['maya_api'] == 20260300
        # Local transaction adapter. Only the job/disk methods are exercised. Do
        # not construct Receiver (even port=0 would create an HTTP listener).
        job_store = SimpleNamespace(jobs={}, root=work / 'unused-upload-root', import_root=bridge.ORIGINALS)
        job_store.write_receipt = Receiver.write_receipt.__get__(job_store)
        job_store.release = Receiver.release.__get__(job_store)
        bridge._STATE['receiver'] = job_store
        rows = []
        baselines = {}
        for row in load_json(work / 'cases.json'):
            name = row['case']
            jid = str(uuid.uuid4())
            folder = bridge.ORIGINALS / jid
            folder.mkdir()
            out = work / 'converted' / name
            source = work / 'inputs' / (name + '.glb')
            shutil.copyfile(source, folder / 'source.glb')
            before = scene_snapshot()
            original_namespace = cmds.namespaceInfo(currentNamespace=True)
            original_import_mode = mel.eval('FBXImportMode -q;')
            assert original_namespace.lstrip(':') == 'OwnerNamespace' and original_import_mode == 'merge'
            job_store.jobs[jid] = dict(status='queued', warnings=[], clean_maya=True, asset_name='CapturedAsset',
                                       originals_dir=str(folder), model_path=str(folder / 'source.glb'))
            bridge._import_maya(jid, out / 'import.fbx', out / 'material_manifest.json')
            receipt = load_json(folder / 'receipt.json')
            assert receipt == job_store.jobs[jid] and sha(folder / 'source.glb') == row['source_sha256']
            after = scene_snapshot()
            assert all(after.get(uid) == old for uid, old in before.items()), 'Existing scene node changed'
            old_after = {uid: after[uid] for uid in before}
            public_before = pathsafe_snapshot(before, work)
            public_after = pathsafe_snapshot(old_after, work)
            assert public_before == public_after
            # Persist a complete numeric baseline including UUID-keyed topology,
            # corner data, shader memberships, transform matrices and camera.
            before_sha = digest(public_before)
            if before_sha not in baselines:
                snapshot_file = work / 'evidence' / (name + '-scene-before.json')
                lines = [f'  "{uid}": {json.dumps(record, sort_keys=True)}' for uid, record in sorted(public_before.items())]
                snapshot_file.write_text('{\n' + ',\n'.join(lines) + '\n}\n', encoding='utf-8')
                baselines[before_sha] = snapshot_file.name
            assert not cmds.file(q=True, sceneName=True)
            assert not cmds.namespace(exists=':' + receipt['maya_namespace'])
            assert cmds.namespaceInfo(currentNamespace=True) == original_namespace
            assert mel.eval('FBXImportMode -q;') == original_import_mode
            info = receipt['clean_maya_receipt']
            assert info['old_uuid_matrix_preserved'] and info['source_asset_sha256'] == row['source_sha256']
            assert info['working_glb_sha256'] == row['converted_files_sha256']['clean_working.glb']
            added = {k: v for k, v in after.items() if k not in before}
            if row['expected_reason']:
                assert receipt['status'] == 'error' and receipt['clean_status'] == 'CLEAN_HOLD'
                assert receipt['clean_delivered'] is False and receipt['linked_images'] == 0
                assert receipt['clean_reason'] == row['expected_reason']
                assert receipt['rollback']['status'] == 'PASS' and not added
                details = {}
            else:
                details = validate_delivered(work, row, receipt, added)
            for relative, checksum in row['converted_files_sha256'].items():
                assert sha(out / relative) == checksum
            public_receipt = dict(receipt, originals_dir='$QA/receipts/' + jid,
                                  model_path='$QA/receipts/' + jid + '/source.glb')
            write_json(work / 'evidence' / (name + '-receipt.json'), public_receipt)
            rows.append(dict(case=name, job_id=jid, source_kind=row['source_kind'], clean_status=receipt['clean_status'],
                             clean_reason=receipt['clean_reason'], rollback=receipt['rollback']['status'],
                             source_sha256=row['source_sha256'], status='PASS', new_nodes=len(added),
                             scene_named=False, old_uuid_count=len(before),
                             before_snapshot_file=baselines[before_sha], before_snapshot_sha256=before_sha,
                             after_old_subset_sha256=digest(public_after),
                             receipt_disk_matches_memory=True, **details))
            print('P02_MAYA_CASE', name, receipt['clean_status'], receipt['clean_reason'])
        write_json(work / 'evidence/maya.json', {'versions': versions, 'cases': rows})
    finally:
        maya.standalone.uninitialize()


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve())

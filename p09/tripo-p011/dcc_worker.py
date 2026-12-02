"""Run trusted existing import code in a fresh standalone DCC without starting a Receiver."""
import copy
import json
from pathlib import Path
import queue
import shutil
import sys
import threading
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from production import HERE, MODULES, P01, SOURCE_MODULES, sha

sys.path[:0] = [str(P01), str(MODULES), str(SOURCE_MODULES)]


def blender(source, mode, folder):
    import bpy
    from maya_convert import clean_source_attributes, import_gltf_material_identities
    from mesh_scout_clean_blender import apply
    from mesh_scout_clean_topology import metrics
    from repair_blender import objects, save, state, texture_hashes
    from repair_scene import grouped_uv, verify

    bpy.ops.wm.read_factory_settings(use_empty=True)
    import_gltf_material_identities(bpy, source)
    bpy.context.view_layer.update()
    clean = None
    if mode == 'clean':
        if not clean_source_attributes(source):
            raise ValueError('CLEAN требует исходные UV и нормали')
        clean = apply(bpy)
        if clean['status'] != 'PASS':
            raise ValueError(', '.join(clean.get('warnings') or ['CLEAN HOLD']))
    scene = folder / 'model.blend'
    textures = texture_hashes()
    fresh = {obj.name: state(obj) for obj in objects()}
    save(scene)
    bpy.ops.wm.open_mainfile(filepath=str(scene), load_ui=False, use_scripts=False)
    reopened = {obj.name: state(obj) for obj in objects()}
    if not reopened or reopened.keys() != fresh.keys() or textures != texture_hashes():
        raise ValueError('Сохранённая Blender-сцена не прошла повторное чтение')
    for name, initial in fresh.items():
        identity = list(range(len(initial['points'])))
        verify(name, initial, reopened[name], identity, initial['faces'], identity)
    rows = [metrics(s['points'], s['faces'], grouped_uv(s)) for s in reopened.values()]
    return dict(output_sha256=sha(scene), meshes=rows, textures=textures, mode=mode)


def maya(source, mode, folder):
    import maya.cmds as cmds
    from mesh_scout_clean_topology import metrics
    from repair_maya import load, objects, save, state, texture_hashes
    from repair_scene import grouped_uv, verify

    if mode == 'raw':
        from maya_glb import assemble
        textures_folder = folder / 'textures'
        textures_folder.mkdir()
        warning = assemble(source, textures_folder)
    else:
        warning = legacy_clean_maya(source, folder)
    scene = folder / 'model.ma'
    textures = texture_hashes()
    fresh = {obj: state(obj) for obj in objects()}
    cmds.select(clear=True)
    save(scene)
    load(scene)
    reopened = {obj: state(obj) for obj in objects()}
    if not reopened or reopened.keys() != fresh.keys() or textures != texture_hashes():
        raise ValueError('Сохранённая Maya-сцена не прошла повторное чтение')
    storage_deviation = {'position_cm': 0.0, 'uv': 0.0}
    for name, initial in fresh.items():
        identity = list(range(len(initial['points'])))
        roundtrip = maya_ascii_roundtrip(initial, reopened[name], storage_deviation)
        verify(name, roundtrip, reopened[name], identity, initial['faces'], identity)
    rows = [metrics(s['points'], s['faces'], grouped_uv(s)) for s in reopened.values()]
    return dict(output_sha256=sha(scene), meshes=rows, textures=textures, mode=mode, warning=warning,
                storage_deviation=storage_deviation)


def maya_ascii_roundtrip(initial, reopened, measured):
    """Allow bounded ASCII float serialization while keeping all assignment IDs exact."""
    result = copy.deepcopy(initial)
    if len(initial['points']) == len(reopened['points']):
        delta = max(abs(a - b) for p, q in zip(initial['points'], reopened['points']) for a, b in zip(p, q))
        if delta <= 1e-5:
            result['points'] = reopened['points']
            measured['position_cm'] = max(measured['position_cm'], delta)
    for name, uv in result['uvs'].items():
        after = reopened['uvs'].get(name)
        if after and uv['counts'] == after['counts'] and uv['ids'] == after['ids']:
            for axis in ('u', 'v'):
                if len(uv[axis]) != len(after[axis]):
                    continue
                delta = max((abs(a - b) for a, b in zip(uv[axis], after[axis])), default=0)
                if delta <= 1e-7:
                    uv[axis] = after[axis]
                    measured['uv'] = max(measured['uv'], delta)
    return result


def legacy_clean_maya(source, folder):
    import mesh_scout_maya as bridge
    from mesh_scout_receiver import Receiver, import_options

    receiver = Receiver.__new__(Receiver)
    receiver.lock = threading.RLock()
    receiver.jobs, receiver.uploads, receiver.queue = {}, {}, queue.Queue()
    receiver.root, receiver.import_root = folder / 'receiving', folder / 'originals'
    receiver.root.mkdir()
    receiver.import_root.mkdir()
    bridge._STATE['receiver'] = receiver
    job_id = str(uuid4())
    digest = sha(source)
    options = import_options({'kind': 'glb', 'clean_maya': True})
    staged = receiver.root / job_id / 'payload.glb'
    staged.parent.mkdir()
    shutil.copyfile(source, staged)
    if sha(staged) != digest:
        raise ValueError('Input changed before Maya import')
    custody = receiver.preserve(job_id, staged, digest, 'p011-isolated-artist')
    receiver.jobs[job_id] = dict(job_id=job_id, status='queued', warnings=[], asset_name='MeshScout',
                                 payload_sha256=digest, **custody, **options)
    bridge._import_maya(job_id, folder / 'converted/import.fbx', folder / 'converted/material_manifest.json')
    receipt = receiver.jobs[job_id]
    if receipt['status'] != 'done':
        raise ValueError(receipt.get('clean_reason') or 'CLEAN HOLD')
    return 'Maya Clean Strict · FBX / PBR PARTIAL'


def main(argv):
    target, mode, source, folder = argv
    folder = Path(folder)
    try:
        result = {'blender': blender, 'maya': maya}[target](Path(source), mode, folder)
        result['status'] = 'PASS'
    except Exception as error:
        result = {'status': 'HOLD', 'reason': str(error)}
    with (folder / 'result.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    return result['status'] == 'PASS'


if __name__ == '__main__':
    from repair_scene import file_hash
    sys.exit(0 if main(sys.argv[sys.argv.index('--') + 1:]) else 1)

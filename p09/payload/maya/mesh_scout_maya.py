"""P09 experimental Maya 2026 receiver. Run only from trusted local installation.

WebGL data is UNTRUSTED. Network threads validate/cache only (P06 Receiver);
Maya scene operations always occur on Maya's main thread through MTimerMessage.
"""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import threading
from pathlib import Path

from mesh_scout_receiver import Receiver

PORT = 17556
APP = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'MeshScout'
PAIR = APP / 'config' / 'pair.json'
ORIGINALS = Path.home() / 'Documents' / 'MeshScoutImportsMaya'
CONVERT = Path(__file__).with_name('maya_convert.py')
_STATE = {'receiver': None, 'timer': None, 'busy': None, 'ready': queue.Queue(), 'status': 'Остановлен'}


def blender_executable():
    # Only trusted local executables explicitly set by the owner or detected in known install dirs.
    candidate = os.getenv('MESHSCOUT_BLENDER_EXE', '').strip()
    if candidate and Path(candidate).is_file():
        return Path(candidate)
    p = shutil.which('blender.exe') or shutil.which('blender')
    if p:
        return Path(p)
    for drive in 'CDEFG':
        for suffix in (r'\apps\steam\steamapps\common\Blender\blender.exe',
                       r'\Program Files\Blender Foundation\Blender 5.2\blender.exe',
                       r'\Program Files\Steam\steamapps\common\Blender\blender.exe'):
            name = Path(drive + ':' + suffix)
            if name.is_file():
                return name
    return None


def _set_status(msg):
    _STATE['status'] = str(msg)[:200]
    try:
        import maya.cmds as cmds
        if cmds.control('meshScoutMayaStatus', exists=True):
            cmds.text('meshScoutMayaStatus', edit=True, label=_STATE['status'])
        if cmds.control('meshScoutMayaToggle', exists=True):
            cmds.button('meshScoutMayaToggle', edit=True,
                        label='Остановить Bridge' if _STATE['receiver'] else 'Запустить Bridge')
    except Exception:
        pass


def _convert_in_worker(jid, source, out):
    """Only approved trusted Blender executable and a fixed trusted script, no shell."""
    try:
        exe = blender_executable()
        if not exe:
            raise RuntimeError('BLENDER_NOT_FOUND: GLB/glTF needs local Blender for Maya conversion')
        if source.suffix.lower() not in ('.glb', '.gltf', '.obj'):
            raise RuntimeError('UNSUPPORTED_SOURCE: use GLB, glTF, or OBJ')
        out.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([str(exe), '--background', '--factory-startup', '--disable-autoexec',
                            '--python', str(CONVERT), '--', str(source), str(out)],
                           capture_output=True, text=True, timeout=110, check=False,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if r.returncode:
            raise RuntimeError('Blender conversion failed: ' + (r.stderr or r.stdout)[-220:])
        fbx = out / 'import.fbx'
        meta = out / 'material_manifest.json'
        if not fbx.is_file() or not meta.is_file():
            raise RuntimeError('Blender did not produce FBX and manifest')
        _STATE['ready'].put((jid, fbx, meta, None))
    except Exception as exc:
        _STATE['ready'].put((jid, None, None, str(exc)[:220]))


def _add_texture_nodes(mat, links, folder, warnings):
    import maya.cmds as cmds
    if not cmds.objExists(mat):
        warnings.append(f'IMPORTED_MATERIAL_NOT_FOUND: {mat}')
        return 0
    linked = 0
    # FBX commonly creates phong/lambert shaders, whose albedo input is color.
    base = 'baseColor' if cmds.attributeQuery('baseColor', node=mat, exists=True) else 'color'
    emission = 'emissionColor' if cmds.attributeQuery('emissionColor', node=mat, exists=True) else 'incandescence'
    roles = {'baseColor': (base, 'sRGB'), 'roughness': ('specularRoughness', 'Raw'),
             'metallic': ('metalness', 'Raw'), 'emissive': (emission, 'sRGB')}
    for role, (target, color) in roles.items():
        if role not in links:
            continue
        if role in ('roughness', 'metallic'):
            warnings.append('ORM_CHANNEL_HOLD: ' + role)
            continue
        if not cmds.attributeQuery(target, node=mat, exists=True):
            warnings.append('MATERIAL_INPUT_UNSUPPORTED: ' + role + ' on ' + mat)
            continue
        path = (folder / links[role]).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file():
            warnings.append('INVALID_TEXTURE: ' + role)
            continue
        node = cmds.shadingNode('file', asTexture=True, name='MeshScout_' + role + '_file#')
        place = cmds.shadingNode('place2dTexture', asUtility=True, name='MeshScout_UV#')
        cmds.connectAttr(place + '.outUV', node + '.uvCoord', force=True)
        cmds.connectAttr(place + '.outUvFilterSize', node + '.uvFilterSize', force=True)
        cmds.setAttr(node + '.fileTextureName', str(path), type='string')
        try:
            cmds.setAttr(node + '.colorSpace', color, type='string')
        except RuntimeError:
            warnings.append('COLORSPACE_MANUAL: ' + node)
        source_attr = node + '.outColor'
        cmds.connectAttr(source_attr, mat + '.' + target, force=True)
        linked += 1
    if 'normal' in links:
        warnings.append('NORMAL_MAP_RETAINED_NOT_CONNECTED: validate Maya normal shading before linking')
    if 'opacity' in links:
        warnings.append('OPACITY_MAP_RETAINED_NOT_CONNECTED')
    return linked


def _import_maya(jid, fbx, meta):
    """Executed from MTimerMessage / Maya UI thread. Never from HTTP or converter thread."""
    import maya.cmds as cmds
    import maya.mel as mel
    receiver = _STATE['receiver']
    job = receiver.jobs[jid]
    doc = json.loads(meta.read_text(encoding='utf-8'))
    warnings = list(job.get('warnings', [])) + list(doc.get('warnings', []))
    if not cmds.pluginInfo('fbxmaya', query=True, loaded=True):
        cmds.loadPlugin('fbxmaya', quiet=True)
    namespace = 'MS_' + jid.replace('-', '')
    before_nodes = set(cmds.ls(long=True) or [])
    failed = False
    cmds.undoInfo(openChunk=True, chunkName='Mesh Scout import')
    try:
        # FBX's default Add-and-Update can ignore the requested namespace and
        # update existing same-name objects. Use Add for this one import only.
        previous_mode = mel.eval('FBXImportMode -q;')
        try:
            mel.eval('FBXImportMode -v "add";')
            objects = cmds.file(str(fbx), i=True, type='FBX', namespace=namespace,
                                ignoreVersion=True, returnNewNodes=True,
                                mergeNamespacesOnClash=False, options='fbx') or []
        finally:
            if previous_mode in ('add', 'merge', 'exmerge'):
                mel.eval('FBXImportMode -v "' + previous_mode + '";')
        transforms = [o for o in objects if cmds.objExists(o) and cmds.nodeType(o) == 'transform']
        meshes = [o for o in objects if cmds.objExists(o) and cmds.nodeType(o) == 'mesh']
        if not meshes:
            raise RuntimeError('Maya FBX import created no mesh')
        mats = []
        try:
            mats = cmds.ls(materials=True) or []
        except Exception:
            warnings.append('MATERIAL_QUERY_FAILED')
        linked = 0
        texture_dir = meta.parent / 'textures'
        for item in doc.get('materials', []):
            name = item.get('name', '')
            # Require one unambiguous material match; do not reassign unrelated Maya materials.
            matches = [m for m in mats if m.startswith(namespace + ':') and m.split(':')[-1] == name]
            if len(matches) == 1:
                linked += _add_texture_nodes(matches[0], item.get('textures', {}), texture_dir, warnings)
            elif item.get('textures'):
                warnings.append('MATERIAL_REMAP_AMBIGUOUS: ' + name[:70])
        vertices = sum(cmds.polyEvaluate(m, vertex=True) for m in meshes)
        uv_layers = sum(len(cmds.polyUVSet(m, query=True, allUVSets=True) or []) for m in meshes)
        uv_meshes = sum(bool(cmds.polyEvaluate(m, uvcoord=True)) for m in meshes)
        uv_coordinates = sum(cmds.polyEvaluate(m, uvcoord=True) for m in meshes)
        job.update(status='done', result='PARTIAL', warnings=warnings,
                   meshes=len(meshes), vertices=vertices, uv_layers=uv_layers,
                   uv=uv_meshes, uv_coordinates=uv_coordinates,
                   materials=len(doc.get('materials', [])), images=len(doc.get('images', [])),
                   linked_images=linked, missing_assets=len(warnings), maya_namespace=namespace)
        _set_status(f'Импортировано в Maya: {len(meshes)} мешей, {linked} карт · PARTIAL')
    except Exception:
        failed = True
        raise
    finally:
        try:
            if failed:
                # FBX import is not reliably undoable. Never call undo(), which
                # could revert the artist's preceding action instead of ours.
                created = list(set(cmds.ls(long=True) or []) - before_nodes)
                if created:
                    cmds.delete(created)
        finally:
            cmds.undoInfo(closeChunk=True)
        receiver.write_receipt(jid)
        receiver.release(jid)


def _tick(_elapsed, _last, _data=None):
    receiver = _STATE['receiver']
    if not receiver:
        return
    receiver.expire()
    try:
        jid, fbx, meta, error = _STATE['ready'].get_nowait()
    except queue.Empty:
        jid = None
    if jid:
        if jid not in receiver.jobs:  # stale conversion must not clear a newer active job
            return
        if error:
            receiver.jobs[jid].update(status='error', error=error)
            receiver.write_receipt(jid)
            receiver.release(jid)
            _set_status(error)
        else:
            try:
                _import_maya(jid, fbx, meta)
            except Exception as exc:
                receiver.jobs[jid].update(status='error', error='Maya import failed: ' + str(exc)[:200])
                receiver.write_receipt(jid)
                receiver.release(jid)
                _set_status(str(exc))
        _STATE['busy'] = None
    if _STATE['busy'] is None:
        try:
            jid, path, _host = receiver.queue.get_nowait()
        except queue.Empty:
            return
        if receiver.jobs.get(jid, {}).get('status') == 'cancelled':
            receiver.release(jid)
            return
        receiver.jobs[jid]['status'] = 'converting'
        _STATE['busy'] = jid
        out = Path(receiver.jobs[jid].get('originals_dir') or path.parent) / 'maya-adapter'
        threading.Thread(target=_convert_in_worker, args=(jid, Path(path), out), daemon=True).start()
        _set_status('Конвертация GLB → FBX для Maya…')


def show_panel():
    import maya.cmds as cmds
    win = 'meshScoutMayaWindow'
    if cmds.window(win, exists=True):
        cmds.deleteUI(win)
    cmds.window(win, title='Mesh Scout · Maya', widthHeight=(340, 130), sizeable=False)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=9)
    cmds.text('meshScoutMayaStatus', label=_STATE['status'], align='left')
    cmds.button('meshScoutMayaToggle', label='Остановить Bridge' if _STATE['receiver'] else 'Запустить Bridge', command=lambda *_: stop() if _STATE['receiver'] else start())
    cmds.text(label='127.0.0.1:17556 · Chrome → Maya 2026. FBX adapter (PARTIAL)', align='left')
    cmds.showWindow(win)


def start():
    """Opt-in Maya plugin startup, called after Maya GUI is initialized."""
    if _STATE['receiver']:
        return
    import maya.api.OpenMaya as om
    if not PAIR.is_file():
        _set_status('Сначала запусти Mesh Scout Setup P09')
        show_panel()
        return
    cfg = json.loads(PAIR.read_text(encoding='utf-8'))
    rec = None
    try:
        rec = Receiver(cfg['origin'], cfg['token'], port=PORT, import_root=ORIGINALS)
        timer = om.MTimerMessage.addTimerCallback(0.4, _tick)
        _STATE.update(receiver=rec, timer=timer)
    except Exception as exc:
        if rec:
            rec.close()
        _STATE['receiver'] = None
        _STATE['timer'] = None
        _set_status('Maya Bridge HOLD: ' + str(exc))
        show_panel()
        return
    _set_status('Подключено · готово к приёму в Maya')
    # Keep the artist's workspace unchanged; diagnostics are available via show_panel().


def stop():
    import maya.api.OpenMaya as om
    if _STATE['timer'] is not None:
        om.MMessage.removeCallback(_STATE['timer'])
        _STATE['timer'] = None
    rec = _STATE['receiver']
    _STATE['receiver'] = None
    if rec:
        rec.close()
    _STATE['busy'] = None
    while not _STATE['ready'].empty():
        try: _STATE['ready'].get_nowait()
        except queue.Empty: break
    _set_status('Остановлен')
    show_panel()

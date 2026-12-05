"""P09 experimental Maya 2026 receiver. Run only from trusted local installation.

WebGL data is UNTRUSTED. Network threads validate/cache only (P06 Receiver);
Maya scene operations always occur on Maya's main thread through MTimerMessage.
"""
from __future__ import annotations

import json
import hashlib
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from mesh_scout_receiver import Receiver

PORT = 17556
APP = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'MeshScout'
PAIR = APP / 'config' / 'pair.json'
# Trusted launch-time override for disposable QA/managed asset storage. The
# default artist location is unchanged; web/job metadata cannot set this value.
ORIGINALS = Path(os.getenv('MESHSCOUT_MAYA_IMPORT_ROOT') or
                 (Path.home() / 'Documents' / 'MeshScoutImportsMaya'))
if not ORIGINALS.is_absolute():
    raise ValueError('MESHSCOUT_MAYA_IMPORT_ROOT must be an absolute path')
CONVERT = Path(__file__).with_name('maya_convert.py')
# importlib.reload retains the module dictionary. Preserve ownership of live
# sockets/callbacks; overwriting this dict strands both in the previous generation.
if '_STATE' not in globals():
    _STATE = {}
for _key, _value in {
    'receiver': None, 'timer': None, 'busy': None, 'ready': queue.Queue(),
    'status': 'Остановлен', 'generation': 0, 'timer_callback': None,
    'pending_receiver': None, 'enabled': False, 'ticks': 0,
    'last_tick_at': None, 'last_error': None, 'events': [],
}.items():
    _STATE.setdefault(_key, _value)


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


def _convert_in_worker(jid, source, out, result_queue=None, clean_maya=False, raw_preserve=False):
    """Only approved trusted Blender executable and a fixed trusted script, no shell."""
    result_queue = _STATE['ready'] if result_queue is None else result_queue
    try:
        exe = blender_executable()
        if not exe:
            raise RuntimeError('BLENDER_NOT_FOUND: GLB/glTF needs local Blender for Maya conversion')
        if source.suffix.lower() not in ('.glb', '.gltf', '.obj'):
            raise RuntimeError('UNSUPPORTED_SOURCE: use GLB, glTF, or OBJ')
        out.mkdir(parents=True, exist_ok=True)
        command = [str(exe), '--background', '--factory-startup', '--disable-autoexec',
                   '--python-exit-code', '1', '--python', str(CONVERT), '--', str(source), str(out)]
        if clean_maya:
            command.append('--clean-maya')
        elif raw_preserve:
            command.append('--raw-preserve')
        r = subprocess.run(command,
                           capture_output=True, text=True, timeout=110, check=False,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if r.returncode:
            if raw_preserve:
                codes=re.findall(r'\bRAW_[A-Z0-9_]+_HOLD\b',r.stderr+'\n'+r.stdout)
                if codes:raise RuntimeError(codes[-1])
            raise RuntimeError('Blender conversion failed: ' + (r.stderr or r.stdout)[-220:])
        fbx = out / 'import.fbx'
        meta = out / 'material_manifest.json'
        if not fbx.is_file() or not meta.is_file():
            raise RuntimeError('Blender did not produce FBX and manifest')
        result_queue.put((jid, fbx, meta, None))
    except Exception as exc:
        result_queue.put((jid, None, None, str(exc)[:220]))


def _add_texture_nodes(mat, links, folder, warnings, journal=None, namespace=None):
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
        prefix = ':' + namespace + ':' if namespace else ''
        create = lambda phase, *args, **kwargs: journal.call(phase,cmds.shadingNode,*args,**kwargs) if journal else cmds.shadingNode(*args,**kwargs)
        node = create('build_file_create','file', asTexture=True, name=prefix+'MeshScout_' + role + '_file#')
        if journal:journal.claim(node,'legacy_texture_return',scoped=bool(namespace))
        place = create('build_place_create','place2dTexture', asUtility=True, name=prefix+'MeshScout_UV#')
        if journal:journal.claim(place,'legacy_placement_return',scoped=bool(namespace))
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


def _missing_assets_from_warnings(warnings):
    """Count only explicitly missing source dependencies, never fidelity/connection warnings.

    A texture retained on disk but not linked to a Maya shader is NOT a missing
    source asset. Likewise the required FBX-intermediary warning says nothing
    about the presence of source images.
    """
    prefixes = ('MISSING TEXTURE:', 'MISSING MATERIAL:',
                'NO_ORIGINAL_IMAGE_BYTES:', 'INVALID_TEXTURE:')
    return len({str(w).strip() for w in warnings
                if str(w).strip().upper().startswith(prefixes)})



def _decode_fbx_material_name(name):
    """Legacy v1 manifest fallback; Maya FBX importer escapes ASCII as FBXASCddd."""
    def decode(match):
        code = int(match.group(1))
        return chr(code) if 32 <= code <= 126 else match.group(0)
    return re.sub(r'FBXASC([0-9]{3})', decode, name)


def _match_imported_material(materials, namespace, item, already_used=None):
    """Unique job-owned material match only. Never guess or touch another scene's shader.

    New v2 conversion sidecars use exporter-created ASCII aliases. Old v1 sidecars
    may have source names with FBXASC escape sequences introduced by Maya/FBX.
    """
    seen = already_used if already_used is not None else set()
    source = str(item.get('name', ''))
    scoped = [m for m in materials if m.startswith(namespace + ':') and m not in seen]
    alias = item.get('fbx_name')
    if alias is not None:
        if not isinstance(alias, str) or not re.fullmatch(r'MSMATP09[0-9]{4}[A-F0-9]{12}', alias):
            return None
        matched = [m for m in scoped if m.rsplit(':', 1)[-1] == alias]
        return matched[0] if len(matched) == 1 else None
    if not source:
        return None
    # Exact source spelling wins if the source itself contains literal FBXASC.
    exact = [m for m in scoped if m.rsplit(':', 1)[-1] == source]
    if exact:
        return exact[0] if len(exact) == 1 else None
    decoded = [m for m in scoped if _decode_fbx_material_name(m.rsplit(':', 1)[-1]) == source]
    return decoded[0] if len(decoded) == 1 else None

def _editable_fallback(jid, reason, rollback):
    """One same-job conversion, only after known quality failure and proven cleanup.

    Never resubmit HTTP/Chrome jobs, retry unknown outcomes or relax ownership/SHA.
    The original unmodified GLB is reconverted; the welded derivative is not reused.
    """
    if reason not in {'CLEAN_SOURCE_ATTRIBUTES_HOLD','TOPOLOGY_WELD_HOLD','CLEAN_VERIFY_HOLD'}:
        return False
    receiver=_STATE['receiver'];job=receiver.jobs[jid]
    if (job.get('editable_fallback') or rollback.get('status')!='PASS' or
        rollback.get('old_uuid_matrix_preserved') is not True or
        rollback.get('old_scene_snapshot_preserved') is not True):
        return False
    source=Path(job.get('model_path',''))
    expected=job.get('payload_sha256')
    if (source.suffix.lower()!='.glb' or not source.is_file() or
        not isinstance(expected,str) or hashlib.sha256(source.read_bytes()).hexdigest()!=expected):
        return False
    previous=dict(job)
    job.update(status='converting',result='PENDING',clean_maya=False,
        clean_status='CLEAN_NOT_APPLIED',clean_delivered=False,
        maya_mode='raw_preserve',editable_fallback={'requested_mode':'clean',
            'reason':reason,'clean_rollback':rollback,'pending':True},
        warnings=list(job.get('warnings',[]))+['CLEAN_NOT_APPLIED: '+reason])
    job.pop('error',None)
    out=source.parent/'maya-adapter-editable'
    try:
        threading.Thread(target=_convert_in_worker,
            args=(jid,source,out,_STATE['ready'],False,True),daemon=True).start()
    except Exception:
        job.clear();job.update(previous)
        return False
    _set_status('Импорт меша и текстур без Clean · Подготовка…')
    return True


def _import_clean_maya(jid, fbx, meta):
    """One bounded transaction. Terminal failures never fall into legacy success."""
    import maya.cmds as cmds
    import maya.mel as mel
    import mesh_scout_clean_maya as clean
    receiver=_STATE['receiver'];job=receiver.jobs[jid]
    namespace='MS_'+jid.replace('-','')
    before=clean.snapshot_scene()
    journal=clean.ImportJournal(jid,namespace)
    info=None;doc={};outcome='CLEAN_ERROR';reason='CLEAN_BUILD_ERROR'
    try:
        doc=json.loads(meta.read_text(encoding='utf-8'))
        reason=clean.preflight(doc,meta.parent/'textures')
        if reason:
            outcome='CLEAN_HOLD'
            return
        if not journal.namespace_owned:
            outcome='CLEAN_HOLD';reason='CLEAN_OWNERSHIP_HOLD'
            return
        if not cmds.pluginInfo('fbxmaya',query=True,loaded=True):cmds.loadPlugin('fbxmaya',quiet=True)
        previous_mode=mel.eval('FBXImportMode -q;')
        journal.phase='import'
        try:
            mel.eval('FBXImportMode -v "add";')
            objects=cmds.file(str(fbx),i=True,type='FBX',namespace=':'+namespace,
                ignoreVersion=True,returnNewNodes=True,mergeNamespacesOnClash=False,options='fbx') or []
        finally:
            if previous_mode in ('add','merge','exmerge'):mel.eval('FBXImportMode -v "'+previous_mode+'";')
        for node in objects:
            if cmds.objExists(node):journal.claim(node,'fbx_return_new_nodes')
        journal.adopt_native();imported=set(journal.owned)
        clean.checkpoint('after_fbx_import',journal)
        journal.phase='build';doc['_texture_root']=str(meta.parent/'textures')
        info=clean.assemble(namespace,objects,imported,doc,job.get('asset_name'),_match_imported_material,journal)
        if info['status']!='SOURCE_QA_PASS':
            outcome='CLEAN_HOLD';reason=clean.reason_code(info.get('reason'))
            return
        journal.check_unknown()
        if not journal.preserved():raise RuntimeError('CLEAN_SCENE_PRESERVATION_HOLD')
        info['old_uuid_matrix_preserved']=True
        job.update(status='done',result='PARTIAL',clean_status='CLEAN_PASS',clean_delivered=True,
            clean_reason='CLEAN_OK',fbx_fidelity='PARTIAL',clean_maya_receipt=info,
            rollback={'status':'NOT_REQUIRED'},meshes=len(info['meshes']),
            vertices=sum(m['vertices'] for m in info['meshes']),
            uv_layers=sum(len(m['uv_sets']) for m in info['meshes']),uv=len(info['meshes']),
            uv_coordinates=sum(cmds.polyEvaluate(m['name'],uvcoord=True) for m in info['meshes']),
            materials=len(info['materials']),images=len(doc.get('images',[])),linked_images=len(info['materials']),
            missing_assets=0,maya_namespace=namespace,warnings=list(doc.get('warnings',[]))+info.get('warnings',[]))
        outcome='CLEAN_PASS'
        _set_status('Clean Maya Import завершён · FBX: fidelity PARTIAL')
    except Exception as exc:
        reason=clean.reason_code(str(exc))
        # Only a fixed code, never exception text/paths/secrets, reaches receipt.
        outcome='CLEAN_ERROR'
    finally:
        retry_editable=False
        try:
            if outcome!='CLEAN_PASS':
                rollback=journal.rollback()
                rollback['old_scene_snapshot_preserved']=clean.verify_unchanged(before)
                retry_editable=_editable_fallback(jid,reason,rollback)
                if not retry_editable:
                    clean.failure_job(job,outcome,reason,rollback)
                    job.update(maya_namespace=namespace,clean_maya_receipt={
                        'status':job['clean_status'],'reason':job['clean_reason'],
                        'old_uuid_matrix_preserved':rollback['old_uuid_matrix_preserved'],
                        'source_asset_sha256':doc.get('source_sha256'),
                        'working_glb_sha256':doc.get('working_glb_sha256')})
                    _set_status(job['error'])
            job['transaction_journal']=journal.summary()
        finally:
            journal.close()
            receiver.write_receipt(jid)
            if not retry_editable:
                receiver.release(jid)


def _raw_failure(job, reason, rollback):
    if rollback.get('status')=='HOLD' or rollback.get('old_scene_snapshot_preserved') is False:
        reason='RAW_ROLLBACK_HOLD'
    if not isinstance(reason,str) or not re.fullmatch(r'RAW_[A-Z0-9_]+_HOLD',reason):
        reason='RAW_IMPORT_HOLD'
    job.update(status='error',result='HOLD',maya_mode='raw_preserve',raw_status=reason,
               raw_reason=reason,raw_delivered=False,error=reason,rollback=rollback)
    if job.get('editable_fallback'):
        job['editable_fallback']['pending']=False


def _import_raw_maya(jid, fbx, meta):
    """Explicit conservative static Raw transaction. Never falls into Clean or
    legacy success. FBX/PBR remains PARTIAL, even after verified geometry.
    """
    import maya.cmds as cmds
    import maya.mel as mel
    import mesh_scout_clean_maya as clean
    receiver=_STATE['receiver'];job=receiver.jobs[jid]
    namespace='MS_'+jid.replace('-','')
    journal=None;before=None;success=False;reason='RAW_PREFLIGHT_HOLD'
    try:
        doc=json.loads(meta.read_text(encoding='utf-8'))
        proof=doc.get('raw_preserve')
        source=Path(job.get('model_path',''))
        if (job.get('clean_maya') is True or not isinstance(proof,dict) or
            proof.get('schema')!='mesh-scout-raw-fbx-proof/v1' or
            doc.get('source_format')!='.glb' or not source.is_file() or
            hashlib.sha256(source.read_bytes()).hexdigest()!=doc.get('source_sha256') or
            cmds.currentUnit(query=True,linear=True)!='cm' or cmds.upAxis(query=True,axis=True)!='y'):
            raise RuntimeError(reason)
        if job.get('payload_sha256') and hashlib.sha256(source.read_bytes()).hexdigest()!=job['payload_sha256']:
            raise RuntimeError('RAW_SOURCE_SHA_HOLD')
        images=doc.get('images',[]);folder=(meta.parent/'textures').resolve()
        for image in images:
            path=(folder/image['name']).resolve()
            if (not path.is_relative_to(folder) or not path.is_file() or
                hashlib.sha256(path.read_bytes()).hexdigest()!=image.get('sha256')):
                raise RuntimeError('RAW_TEXTURE_SHA_HOLD')
        if not cmds.pluginInfo('fbxmaya',query=True,loaded=True):cmds.loadPlugin('fbxmaya',quiet=True)
        before=clean.snapshot_scene();journal=clean.ImportJournal(jid,namespace)
        if not journal.namespace_owned:raise RuntimeError('RAW_OWNERSHIP_HOLD')
        previous=mel.eval('FBXImportMode -q;')
        try:
            mel.eval('FBXImportMode -v "add";');journal.phase='import'
            objects=cmds.file(str(fbx),i=True,type='FBX',namespace=':'+namespace,
                ignoreVersion=True,returnNewNodes=True,mergeNamespacesOnClash=False,options='fbx') or []
        finally:
            if previous in ('add','merge','exmerge'):mel.eval('FBXImportMode -v "'+previous+'";')
        for node in objects:
            if cmds.objExists(node):journal.claim(node,'raw_fbx_return')
        journal.adopt_native();journal.check_unknown()
        clean.checkpoint('raw_after_fbx_import',journal)
        allowed={'transform','mesh','phong','lambert','standardSurface','shadingEngine',
                 'file','place2dTexture','materialInfo','groupId'}
        if any(cmds.nodeType(clean._node(uid)) not in allowed for uid in journal.owned):
            raise RuntimeError('RAW_NODE_TYPES_HOLD')
        meshes=[node for node in objects if cmds.objExists(node) and cmds.nodeType(node)=='mesh' and not cmds.getAttr(node+'.intermediateObject')]
        if not meshes:raise RuntimeError('RAW_PARTS_HOLD')
        mats=cmds.ls(materials=True) or [];aliases={};used=set();linked=0
        warnings=list(job.get('warnings',[]))+list(doc.get('warnings',[]))
        for item in doc.get('materials',[]):
            match=_match_imported_material(mats,namespace,item,used)
            if not match:raise RuntimeError('RAW_MATERIAL_REMAP_HOLD')
            used.add(match);aliases[match]=item['fbx_name'];aliases[match.lstrip(':')]=item['fbx_name']
            linked+=_add_texture_nodes(match,item.get('textures',{}),folder,warnings,journal,namespace)
        expected=sum(bool(item.get('textures',{}).get('baseColor')) for item in doc.get('materials',[]))
        if linked<expected:raise RuntimeError('RAW_TEXTURE_LINK_HOLD')
        info=clean.editable_geometry_proof(meshes,proof,aliases)
        warnings.extend(info.get('warnings',[]))
        journal.adopt_native();journal.check_unknown()
        if not journal.preserved() or not clean.verify_unchanged(before,journal):
            raise RuntimeError('RAW_SCENE_PRESERVATION_HOLD')
        if hashlib.sha256(source.read_bytes()).hexdigest()!=doc['source_sha256']:
            raise RuntimeError('RAW_SOURCE_SHA_HOLD')
        if not proof.get('source_has_normals'):warnings.append('RAW_SOURCE_NORMALS_ABSENT: generated normals are not source fidelity')
        if not proof.get('source_has_uv0'):warnings.append('RAW_SOURCE_UV0_ABSENT: no UV repair or invention')
        if not images:warnings.append('RAW_NO_SOURCE_IMAGE: no available PNG to connect')
        info.update(source_glb_sha256=doc['source_sha256'],original_glb_preserved=True,
            old_scene_snapshot_preserved=True,texture_sha256=[image['sha256'] for image in images],
            source_geometry_names_preserved_in_job_namespace=True)
        job.update(status='done',result='PARTIAL',maya_mode='raw_preserve',
            raw_status='RAW_IMPORTED_WITH_WARNINGS',raw_delivered=True,raw_reason='RAW_OK_WITH_FBX_PBR_LIMITS',
            fbx_fidelity='PARTIAL',raw_maya_receipt=info,maya_namespace=namespace,
            meshes=len(meshes),vertices=sum(cmds.polyEvaluate(m,vertex=True) for m in meshes),
            uv_coordinates=sum(cmds.polyEvaluate(m,uvcoord=True) for m in meshes),
            materials=len(used),images=len(images),linked_images=linked,
            missing_assets=_missing_assets_from_warnings(warnings),warnings=warnings,
            rollback={'status':'NOT_REQUIRED'})
        if job.get('editable_fallback'):
            job['editable_fallback']['pending']=False
        success=True;_set_status('Меш и доступные текстуры импортированы · Замечания: в receipt')
    except Exception as exc:
        reason=str(exc) if re.fullmatch(r'RAW_[A-Z0-9_]+_HOLD',str(exc)) else 'RAW_IMPORT_HOLD'
    finally:
        if not success:
            rollback=journal.rollback() if journal else {'status':'PASS','reason':'NO_SCENE_IMPORT_STARTED'}
            if before is not None:rollback['old_scene_snapshot_preserved']=clean.verify_unchanged(before)
            _raw_failure(job,reason,rollback);_set_status(reason)
        if journal:
            job['transaction_journal']=journal.summary();journal.close()
        receiver.write_receipt(jid);receiver.release(jid)


def _import_maya(jid, fbx, meta):
    """Executed from MTimerMessage / Maya UI thread. Never from HTTP or converter thread."""
    import maya.cmds as cmds
    import maya.mel as mel
    receiver = _STATE['receiver']
    job = receiver.jobs[jid]
    if job.get('maya_mode') == 'raw_preserve':
        return _import_raw_maya(jid,fbx,meta)
    if job.get('clean_maya') is True:
        return _import_clean_maya(jid,fbx,meta)
    doc = json.loads(meta.read_text(encoding='utf-8'))
    warnings = list(job.get('warnings', [])) + list(doc.get('warnings', []))
    if not cmds.pluginInfo('fbxmaya', query=True, loaded=True):
        cmds.loadPlugin('fbxmaya', quiet=True)
    namespace = 'MS_' + jid.replace('-', '')
    from mesh_scout_clean_maya import ImportJournal
    journal=ImportJournal(jid,namespace)
    failed = False
    cmds.undoInfo(openChunk=True, chunkName='Mesh Scout import')
    try:
        journal.phase='import'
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
        journal.phase='legacy'
        for node in objects:
            if cmds.objExists(node):journal.claim(node,'legacy_fbx_return',scoped=False)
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
        used_materials = set()
        for item in doc.get('materials', []):
            name = str(item.get('name', ''))
            # Require a unique material inside this job's namespace.
            # v2 uses stable exporter aliases; v1 can decode Maya's FBXASCddd.
            match = _match_imported_material(mats, namespace, item, used_materials)
            if match:
                used_materials.add(match)
                linked += _add_texture_nodes(match, item.get('textures', {}), texture_dir, warnings,journal)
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
                   linked_images=linked, missing_assets=_missing_assets_from_warnings(warnings),
                   maya_namespace=namespace)
        _set_status(f'Импортировано в Maya: {len(meshes)} мешей, {linked} карт · PARTIAL')
    except Exception:
        failed = True
        raise
    finally:
        try:
            if failed:
                # FBX import is not reliably undoable. Never call undo(), which
                # could revert the artist's preceding action instead of ours.
                job['rollback']=journal.rollback()
        finally:
            journal.close()
            cmds.undoInfo(closeChunk=True)
        receiver.write_receipt(jid)
        receiver.release(jid)


def _tick(_elapsed, _last, _data=None):
    receiver = _STATE['receiver']
    if not receiver:
        return
    from mesh_scout_recovery import collect_machine_witness
    if receiver.service_recovery_witness(lambda challenge:collect_machine_witness(challenge,_STATE,receiver)):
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
            if receiver.jobs[jid].get('clean_maya') is True:
                from mesh_scout_clean_maya import failure_job
                failure_job(receiver.jobs[jid],'CLEAN_ERROR','CLEAN_BUILD_ERROR',
                            {'status':'PASS','reason':'NO_SCENE_IMPORT_STARTED'})
            elif receiver.jobs[jid].get('maya_mode')=='raw_preserve':
                _raw_failure(receiver.jobs[jid],error if re.fullmatch(r'RAW_[A-Z0-9_]+_HOLD',str(error)) else 'RAW_CONVERSION_HOLD',
                    {'status':'PASS','reason':'NO_SCENE_IMPORT_STARTED'})
            else:receiver.jobs[jid].update(status='error', error=error)
            receiver.write_receipt(jid)
            receiver.release(jid)
            _set_status(receiver.jobs[jid]['error'])
        else:
            try:
                _import_maya(jid, fbx, meta)
            except Exception as exc:
                if receiver.jobs[jid].get('clean_maya') is True:
                    from mesh_scout_clean_maya import failure_job
                    failure_job(receiver.jobs[jid],'CLEAN_ERROR','CLEAN_BUILD_ERROR',
                                {'status':'HOLD','reason':'TRANSACTION_HANDLER_INCOMPLETE'})
                elif receiver.jobs[jid].get('maya_mode')=='raw_preserve':
                    _raw_failure(receiver.jobs[jid],'RAW_HANDLER_HOLD',{'status':'HOLD','reason':'TRANSACTION_HANDLER_INCOMPLETE'})
                else:receiver.jobs[jid].update(status='error', error='Maya import failed: ' + str(exc)[:200])
                receiver.write_receipt(jid)
                receiver.release(jid)
                _set_status(receiver.jobs[jid]['error'])
        if receiver.jobs[jid].get('editable_fallback',{}).get('pending') and receiver.jobs[jid].get('status')=='converting':
            return  # The same transaction owns busy until its one conversion completes.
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
        args = (jid, Path(path), out, _STATE['ready'])
        if receiver.jobs[jid].get('clean_maya') is True:
            args += (True,)
        elif receiver.jobs[jid].get('maya_mode')=='raw_preserve':
            args += (False,True)
        threading.Thread(target=_convert_in_worker, args=args, daemon=True).start()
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


def _event(phase, error=None):
    item = {'phase': phase, 'at': time.monotonic()}
    if error is not None:
        # Exception strings can include config values. Record safe fields only.
        item.update(exception=type(error).__name__, errno=getattr(error, 'errno', None),
                    winerror=getattr(error, 'winerror', None))
        _STATE['last_error'] = item.copy()
    _STATE['events'].append(item)
    del _STATE['events'][:-32]


def diagnostics():
    """Read-only, JSON-safe resource snapshot; never expose config or job payloads.

    A stored timer ID is not proof of a currently registered/firing Maya timer.
    ticks/last_tick_age are evidence only after the idle loop dispatches it.
    """
    rec = _STATE['receiver']
    thread = getattr(rec, 'thread', None)
    server = getattr(rec, 'server', None)
    socket_open = server is not None and server.fileno() >= 0
    last = _STATE['last_tick_at']
    return dict(version='0.9.1', generation=_STATE['generation'], status=_STATE['status'],
                receiver_present=rec is not None, socket_open=socket_open,
                http_thread_alive=bool(thread and thread.is_alive()),
                listener=list(server.server_address) if socket_open else None,
                timer_handle_present=_STATE['timer'] is not None,
                timer_callback_owned=_STATE['timer_callback'] is not None,
                dispatch_enabled=_STATE['enabled'], ticks=_STATE['ticks'],
                last_tick_age=None if last is None else max(0, time.monotonic() - last),
                cleanup_pending=_STATE['pending_receiver'] is not None,
                last_error=None if _STATE['last_error'] is None else _STATE['last_error'].copy(),
                events=[item.copy() for item in _STATE['events']])


def _cleanup_resources(om):
    # Invalidate stale callbacks before releasing the socket. Keep failed handles
    # for retry instead of losing the only reference to an outstanding resource.
    _STATE['enabled'] = False
    _STATE['generation'] += 1
    _STATE['ready'] = queue.Queue()
    _STATE['busy'] = None
    clean = True
    if _STATE['timer'] is not None:
        try:
            om.MMessage.removeCallback(_STATE['timer'])
        except Exception as exc:
            _event('timer_remove', exc)
            clean = False
        else:
            _STATE['timer'] = None
            _STATE['timer_callback'] = None
    rec = _STATE['receiver'] or _STATE['pending_receiver']
    _STATE['receiver'] = None
    if rec is not None:
        _STATE['pending_receiver'] = rec
        try:
            rec.close()
        except Exception as exc:
            _event('receiver_close', exc)
            clean = False
        else:
            _STATE['pending_receiver'] = None
    return clean


def _hold():
    error = _STATE['last_error'] or {'phase': 'unknown', 'exception': 'UnknownError'}
    _set_status('Maya Bridge HOLD: ' + error['phase'] + ' / ' + error['exception'])


def start(show_ui=True):
    """Explicit, idempotent startup on Maya's main thread (userSetup defers it).

    Import/reload alone does not start, stop or register anything. Existing owned
    callbacks resolve the current _tick through the retained module dictionary.
    """
    import maya.api.OpenMaya as om
    state = diagnostics()
    if (state['http_thread_alive'] and state['socket_open'] and
            state['timer_handle_present'] and state['timer_callback_owned'] and
            state['dispatch_enabled']):
        return state
    rec = _STATE['receiver']
    if _STATE['busy'] is not None or (rec and any(
            job.get('status') in ('receiving', 'queued', 'importing', 'converting')
            for job in rec.jobs.values())):
        _event('recovery_busy', RuntimeError())
        _hold()
        return diagnostics()
    # Parse and validate first: a bad config must not tear down an old receiver.
    try:
        cfg = json.loads(PAIR.read_text(encoding='utf-8'))
        origin, token = cfg['origin'], cfg['token']
        if (not isinstance(origin, str) or not isinstance(token, str) or
                not re.fullmatch(r'chrome-extension://[a-p]{32}', origin) or
                not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', token)):
            raise ValueError('Invalid pairing configuration')
    except Exception as exc:
        _event('pair_config', exc)
        _hold()
        if show_ui:
            show_panel()
        return diagnostics()
    if not _cleanup_resources(om):
        _hold()
        return diagnostics()
    try:
        rec = Receiver(origin, token, port=PORT, import_root=ORIGINALS)
    except Exception as exc:
        _event('receiver_bind', exc)
        _hold()
        if show_ui:
            show_panel()
        return diagnostics()
    generation = _STATE['generation']
    _STATE.update(receiver=rec, enabled=True, ticks=0, last_tick_at=None)

    def dispatch(elapsed, last, data=None):
        if (not _STATE['enabled'] or _STATE['generation'] != generation or
                _STATE['receiver'] is not rec):
            return
        _STATE['ticks'] += 1
        _STATE['last_tick_at'] = time.monotonic()
        try:
            _tick(elapsed, last, data)
        except Exception as exc:
            _event('timer_tick', exc)
            _hold()

    try:
        timer = om.MTimerMessage.addTimerCallback(0.4, dispatch)
        if timer is None:
            raise RuntimeError('No timer handle returned')
    except Exception as exc:
        _event('timer_register', exc)
        _cleanup_resources(om)
        _hold()
        if show_ui:
            show_panel()
        return diagnostics()
    _STATE.update(timer=timer, timer_callback=dispatch, last_error=None)
    _event('started')
    _set_status('Подключено · готово к приёму в Maya')
    return diagnostics()


def stop(show_ui=True):
    import maya.api.OpenMaya as om
    if _cleanup_resources(om):
        _event('stopped')
        _set_status('Остановлен')
    else:
        _hold()
    if show_ui:
        show_panel()
    return diagnostics()

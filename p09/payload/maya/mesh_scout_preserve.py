"""Operator-only static GLB policy for the QA adapter. No browser mode switch."""
import hashlib
import json
import re
import struct
from pathlib import Path

CLEAN_STRICT = 'CLEAN_STRICT'
PRESERVE_VERIFIED = 'PRESERVE_VERIFIED'
MAX_BYTES = 64 * 1024 * 1024


def require(test, code):
    if not test:
        raise ValueError('HOLD_' + code)


def _keys(obj, allowed):
    require(isinstance(obj, dict) and not obj.keys() - set(allowed.split()), 'UNSUPPORTED_FIELDS')


def _at(items, index):
    require(type(index) is int and 0 <= index < len(items), 'INDEX')
    return items[index]


def strict_json(raw):
    def object_pairs(pairs):
        obj = {}
        for key, value in pairs:
            require(key not in obj, 'DUPLICATE_JSON_KEY')
            obj[key] = value
        return obj

    def invalid_number(_):
        raise ValueError('HOLD_INVALID_JSON_NUMBER')
    return json.loads(raw, object_pairs_hook=object_pairs, parse_constant=invalid_number)


def inspect_glb(path, pin):
    """Decode only one static, embedded, indexed triangle primitive. Reject other semantics."""
    try:
        return _inspect_glb(path, pin)
    except (KeyError, IndexError, TypeError, OSError, OverflowError, ValueError, RecursionError) as exc:
        if isinstance(exc, ValueError) and str(exc).startswith('HOLD_'):
            raise
        raise ValueError('HOLD_INVALID_GLB') from exc


def read_embedded_glb(path, pin):
    return _read_embedded_glb(path, pin, project_sampler=False)


def _read_embedded_glb(path, pin, *, project_sampler):
    import numpy as np
    path = Path(path)
    require(0 < path.stat().st_size <= MAX_BYTES, 'SIZE')
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pin, 'SOURCE_DIGEST')
    require(len(raw) >= 28 and struct.unpack_from('<4sII', raw) == (b'glTF', 2, len(raw)), 'GLB')
    size, kind = struct.unpack_from('<I4s', raw, 12)
    require(kind == b'JSON' and size <= 1024*1024 and size % 4 == 0 and 28+size <= len(raw), 'JSON_CHUNK')
    d = strict_json(raw[20:20+size])
    length, kind = struct.unpack_from('<I4s', raw, 20+size)
    binary = memoryview(raw)[28+size:]
    require(kind == b'BIN\0' and length == len(binary), 'BIN_CHUNK')
    _keys(d['asset'], 'version generator copyright')
    require(d['asset']['version'] == '2.0' and len(d['buffers']) == 1, 'VERSION')
    _keys(d['buffers'][0], 'byteLength')
    limit = d['buffers'][0]['byteLength']
    require(type(limit) is int and 0 <= length-limit <= 3 and (project_sampler or not d.get('samplers')),
            'BUFFER_OR_SAMPLER')
    if project_sampler and d.get('samplers'):
        require(length % 4 == 0 and not any(binary[limit:]), 'DIAGNOSTIC_BIN_PADDING')
    def view(index):
        v = _at(d['bufferViews'],index)
        _keys(v,'buffer byteOffset byteLength byteStride target name')
        off, n = v.get('byteOffset',0), v['byteLength']
        require(v['buffer'] == 0 and type(off) is int and type(n) is int and 0 <= off < off+n <= limit, 'BUFFER_VIEW')
        return binary[off:off+n], v

    def array(index, width, indexed=False):
        a = _at(d['accessors'],index)
        _keys(a, 'bufferView byteOffset componentType count type name min max')
        data, v = view(a['bufferView'])
        dtype = {5121:'u1',5123:'<u2',5125:'<u4'}.get(a['componentType']) if indexed else (
            '<f4' if a['componentType'] == 5126 else None)
        n, off = a['count'], a.get('byteOffset',0)
        require(dtype and a['type'] == ('SCALAR' if indexed else 'VEC'+str(width)) and type(n) is int
                and 0 < n <= (1500000 if indexed else 500000), 'ACCESSOR')
        item = np.dtype(dtype).itemsize
        stride = v.get('byteStride',width*item)
        require(type(stride) is int and width*item <= stride <= 252 and stride%item == 0 and
                type(off) is int and off >= 0 and off+(n-1)*stride+width*item <= len(data), 'ACCESSOR_RANGE')
        return np.ndarray((n,width),dtype=dtype,buffer=data,offset=off,strides=(stride,item)).copy()

    return d, view, array


def _inspect_glb(path, pin):
    import numpy as np
    from mesh_scout_clean_topology import seam_plan
    d, view, array = read_embedded_glb(path, pin)
    _keys(d, 'asset scene scenes nodes meshes materials textures images buffers bufferViews accessors samplers')
    require(d.get('scene',0) == 0 and len(d['scenes']) == len(d['nodes']) == len(d['meshes']) == 1
            and d['scenes'][0] == {'nodes':[0]}, 'HIERARCHY_PROFILE')
    node, mesh = d['nodes'][0], d['meshes'][0]
    _keys(node, 'name mesh rotation translation')
    _keys(mesh, 'name primitives')
    require(node['mesh'] == 0 and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,48}',node['name'])
            and len(mesh['primitives']) == 1, 'NODE_OR_PRIMITIVE')
    q = np.array(node.get('rotation',[0,0,0,1]),dtype=float)
    tr = np.array(node.get('translation',[0,0,0]),dtype=float)
    require(q.shape == (4,) and abs(np.linalg.norm(q)-1) <= 1e-6
            and tr.shape == (3,) and np.isfinite(tr).all(), 'NODE_TRS')
    prim = mesh['primitives'][0]
    _keys(prim, 'attributes indices material mode')
    require(prim.get('mode',4) == 4 and prim['material'] == 0 and len(d['materials']) == 1, 'PRIMITIVE')
    require(set(prim['attributes']) == {'POSITION','NORMAL','TANGENT','TEXCOORD_0'}, 'ATTRIBUTE_PROFILE')

    attrs = {k:array(prim['attributes'][k],n) for k,n in
             [('POSITION',3),('NORMAL',3),('TANGENT',4),('TEXCOORD_0',2)]}
    points, normals, tangent = (attrs[k] for k in ('POSITION','NORMAL','TANGENT'))
    require(all(len(a) == len(points) and np.isfinite(a).all() for a in attrs.values()), 'ATTRIBUTE_VALUES')
    ids = array(prim['indices'],1,True).ravel()
    require(len(ids)%3 == 0 and int(ids.max()) < len(points) and len(np.unique(ids)) == len(points),'INDICES')
    faces = ids.reshape(-1,3)
    # Read-only classification. The candidate remap is never applied.
    _, topology = seam_plan(points.tolist(),faces.tolist())
    require(topology['status']=='PASS' or topology.get('reason')==
            'TOPOLOGY_WELD_HOLD: OPEN_BOUNDARY_WITH_SEAM_CANDIDATES','AMBIGUOUS_TOPOLOGY')
    from collections import defaultdict
    links=defaultdict(lambda:defaultdict(set))
    for a,b,c in faces.tolist():
        for v,x,y in ((a,b,c),(b,c,a),(c,a,b)):
            links[v][x].add(y);links[v][y].add(x)
    for link in links.values():
        ends=sum(len(edges)==1 for edges in link.values())
        require(ends in (0,2) and all(len(edges)<=2 for edges in link.values()),'NONMANIFOLD_VERTEX')
        visited=set();pending=[next(iter(link))]
        while pending:
            v=pending.pop()
            if v not in visited:
                visited.add(v);pending.extend(link[v]-visited)
        require(len(visited)==len(link),'NONMANIFOLD_VERTEX')
    require(np.max(np.abs(np.linalg.norm(normals,axis=1)-1)) < 1e-4 and
            np.max(np.abs(np.linalg.norm(tangent[:,:3],axis=1)-1)) < 1e-4 and
            np.min(np.linalg.norm(np.cross(normals,tangent[:,:3]),axis=1)) > 0 and
            np.isin(tangent[:,3],[-1,1]).all(), 'TANGENT_FRAME')

    material = d['materials'][0]
    _keys(material, 'name pbrMetallicRoughness normalTexture occlusionTexture emissiveTexture emissiveFactor')
    pbr = material['pbrMetallicRoughness']
    _keys(pbr,'baseColorTexture metallicRoughnessTexture')
    inputs = {'baseColor':pbr['baseColorTexture'], 'metallicRoughness':pbr['metallicRoughnessTexture'],
              'normal':material['normalTexture']}
    for key in ('occlusion','emissive'):
        if key+'Texture' in material:
            inputs[key] = material[key+'Texture']
    images = {}; roles = {}
    for role, info in inputs.items():
        _keys(info,'index texCoord')
        require(info.get('texCoord',0) == 0, 'UV_SET')
        tex = _at(d['textures'],info['index'])
        _keys(tex,'source')
        image = _at(d['images'],tex['source'])
        _keys(image,'bufferView mimeType name')
        image_data,v = view(image['bufferView'])
        require(image['mimeType'] == 'image/png' and 'byteStride' not in v and
                bytes(image_data[:8]) == bytes.fromhex('89504e470d0a1a0a'), 'EMBEDDED_PNG')
        digest = hashlib.sha256(image_data).hexdigest()
        roles[role] = digest
        images[digest] = image_data
    require(len(d['textures']) == len({i['index'] for i in inputs.values()}) and
            len(d['images']) == len({t['source'] for t in d['textures']}), 'EXTRA_DEPENDENCY')
    return dict(name=node['name'], rotation=q, translation=tr, faces=faces, attributes=attrs,
                roles=roles, images=images, material=material, source_sha256=pin)


def profile(source):
    reasons = []
    if 'occlusion' in source['roles']: reasons.append('OCCLUSION_INDIRECT_ONLY')
    if 'emissive' in source['roles'] or 'emissiveFactor' in source['material']: reasons.append('EMISSIVE_PROFILE')
    signs = source['attributes']['TANGENT'][source['faces'],3]
    if (signs != signs[:,:1]).any(): reasons.append('MIXED_HANDEDNESS_WITHIN_FACE')
    return reasons


def convert(policy, job, pin, qa, host, blender_pin):
    """Run the existing converter. Preserve classifies seams but never applies its remap."""
    from queue import Queue
    from uuid import UUID
    import os
    import sys
    import maya.cmds as cmds
    import mesh_scout_maya as bridge
    root = Path(os.environ['MESHSCOUT_MAYA_IMPORT_ROOT']).resolve(strict=True)
    qa=Path(qa).resolve(strict=True)
    exe=Path(sys.executable)
    require(root==qa/'imports' and Path(cmds.internalVar(userAppDir=True)).resolve()==qa/'profile'
            and Path(cmds.workspace(q=True,rootDirectory=True)).resolve()==qa/'workspace'
            and Path.cwd().resolve()==qa/'workspace' and exe.name.lower()=='mayapy.exe'
            and cmds.about(batch=True) and cmds.about(apiVersion=True)==20260300 and not cmds.autoSave(q=True,enable=True)
            and hashlib.sha256(exe.read_bytes()).hexdigest()==host['mayapy_sha256']
            and hashlib.sha256(exe.with_name('maya.exe').read_bytes()).hexdigest()==host['maya_exe_sha256'],'QA_HOST')
    job = Path(job)
    require(job.resolve(strict=True).parent == root and str(UUID(job.name)) == job.name, 'JOB_ROOT')
    source = job/'payload.glb'
    require(not source.is_symlink() and source.resolve(strict=True).parent == job.resolve(), 'JOB_SOURCE')
    receipt=job/'receipt.json'
    require(receipt.resolve(strict=True).parent==job.resolve(),'JOB_RECEIPT')
    data=receipt.read_bytes()
    origin=json.loads(data)
    require(origin['job_id']==job.name and origin['payload_sha256']==pin and origin['files']==[
        dict(path='payload.glb',size=source.stat().st_size,sha256=pin)],'JOB_RECEIPT')
    require(hashlib.sha256(Path(bridge.blender_executable()).read_bytes()).hexdigest()==blender_pin,'BLENDER_BINARY')
    require(policy in (CLEAN_STRICT,PRESERVE_VERIFIED), 'POLICY')
    require(origin.get('status')=='queued' and origin.get('clean_maya') is (policy==CLEAN_STRICT),
            'RECEIPT_POLICY_MISMATCH')
    if policy == PRESERVE_VERIFIED:
        parsed = inspect_glb(source,pin)
        reasons = profile(parsed)
        require(not reasons, '_'.join(reasons))
    else:
        require(hashlib.sha256(source.read_bytes()).hexdigest() == pin, 'SOURCE_DIGEST')
    output = job/'maya-adapter'
    require(not output.exists(), 'EXISTING_OUTPUT')
    queue = Queue()
    bridge._convert_in_worker(job.name,source,output,queue,clean_maya=policy == CLEAN_STRICT)
    jid,fbx,manifest,error = queue.get(timeout=5)
    require(not error and jid == job.name, 'CONVERSION')
    require(receipt.read_bytes()==data and hashlib.sha256(source.read_bytes()).hexdigest()==pin,'CHANGED_ORIGIN')
    if policy==PRESERVE_VERIFIED:
        stage=dict(policy=policy,status='CONVERTED_AWAITING_MAYA_VERIFICATION',weld_applied=False,
                   job_id=jid,source_sha256=pin,receipt_sha256=hashlib.sha256(data).hexdigest(),
                   manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                   fbx_sha256=hashlib.sha256(fbx.read_bytes()).hexdigest())
        with (output/'Preserve_Stage.json').open('x',encoding='utf8') as stream:
            json.dump(stage,stream,sort_keys=True,indent=2)
    return fbx,manifest

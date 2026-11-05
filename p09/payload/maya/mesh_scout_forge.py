"""Operator-only FORGE adapter. Neither policy nor host paths are supplied by a website."""
import hashlib
import json
import math
import os
from pathlib import Path, PureWindowsPath
import re
import tempfile
from uuid import UUID
from mesh_scout_local_gltf import _read_local, check_pngs, pack_local_gltf

from mesh_scout_preserve import (CLEAN_STRICT, PRESERVE_VERIFIED, _at, _keys, inspect_glb,
                                 profile as preserve_profile, read_embedded_glb, require, strict_json)

# Canonical LF bytes of the actual files staged for the QA producer.
COHORT = {
    'maya_convert.py': '812a218812a2bb282a13ce161488b60f9664f8c303f14cd2847d43222c2ffcef',
    'mesh_scout_clean_blender.py': '3dc3f0d3039892349ad8af1b4b66be7dc53e1fc7e53c59cb55b342940f9fc185',
    'mesh_scout_clean_maya.py': '28f03ee875e8b4b49a1dd1b097a31f3811e21ed1ab630da6ac061201e2f71f5d',
    'mesh_scout_clean_topology.py': '201b31218cee84dba0d494a62ed467c16e011fd5e5dc7deca7815a349ead8fc4',
    'mesh_scout_maya.py': '05b86ec98c86ba6757abfdba2960fce3b03c607865956a84c90dd154ffdc5232',
    'mesh_scout_receiver.py': '0975c9b47c34cc5ff88a6ba80c1535cf1a5493e43116f0fc295d294d804107b1',
}


def resolve_received_glb(imports_root, job_id, receipt_sha256, source_sha256):
    """Resolve an operator-pinned, completed upload. Caller rechecks source_sha256 on staging."""
    from mesh_scout_receiver import LIMIT
    from maya_toolkit.asset_paths import local_file_path

    try:
        require(isinstance(job_id, str) and str(UUID(job_id)) == job_id, 'JOB_ID')
        root = Path(imports_root).absolute()
        job = root / job_id
        require(local_file_path(str(job), root, literal=True) == job, 'JOB_ROOT')
        receipt_path = job / 'receipt.json'
        payload = job / 'payload.glb'
        raw = _read_local(receipt_path, root, 1024 * 1024)
        require(hashlib.sha256(raw).hexdigest() == receipt_sha256, 'RECEIPT_DIGEST')
        receipt = strict_json(raw)
        require(receipt['job_id'] == job_id and receipt['status'] in ('queued', 'done') and
                receipt['payload_sha256'] == source_sha256, 'RECEIPT_IDENTITY')
        # Treat the receiver's recorded paths as strings to verify, never as read targets.
        require(receipt['originals_dir'] == str(job) and receipt['model_path'] == str(payload),
                'RECEIPT_LOCATION')
        data = _read_local(payload, root, LIMIT)
        require(hashlib.sha256(data).hexdigest() == source_sha256 and
                receipt['files'] == [dict(path='payload.glb', size=len(data), sha256=source_sha256)],
                'RECEIVED_SOURCE')
        return payload
    except (ValueError, TypeError, KeyError, OSError, RecursionError) as exc:
        if str(exc).startswith('HOLD_'):
            raise
        raise ValueError('HOLD_RECEIVER_JOB') from exc


def read_project_glb(path, pin):
    """Read a pinned diagnostic input. Extra properties are inert; this grants no repair or export policy."""
    from mesh_scout_preserve import _read_embedded_glb
    try:
        doc, view, array = _read_embedded_glb(path, pin, project_sampler=True)
        texture = None
        if {'images', 'textures', 'samplers'} & doc.keys():
            texture = _project_texture(doc, view)
        return doc, view, array, texture
    except (KeyError, IndexError, TypeError, OSError, OverflowError, ValueError, RecursionError) as exc:
        if str(exc).startswith('HOLD_'):
            raise
        raise ValueError('HOLD_DIAGNOSTIC_TEXTURE') from exc


def _project_texture(doc, view):
    """One explicit Blender-style BaseColor sampler on UV0 of one indexed, static primitive."""
    _keys(doc, 'asset scene scenes nodes meshes materials textures images buffers bufferViews accessors samplers')
    require(all(isinstance(doc[k], list) and len(doc[k]) == 1 for k in
                ('scenes', 'nodes', 'meshes', 'materials', 'textures', 'images', 'samplers')), 'DIAGNOSTIC_SINGLE_TEXTURE')
    scene, node, mesh = doc['scenes'][0], doc['nodes'][0], doc['meshes'][0]
    _keys(scene, 'name nodes extras')
    _keys(node, 'name mesh translation rotation extras')
    _keys(mesh, 'name primitives extras')
    require(type(doc.get('scene', 0)) is int and doc.get('scene', 0) == 0 and scene['nodes'] == [0]
            and type(scene['nodes'][0]) is int and type(node['mesh']) is int and node['mesh'] == 0
            and len(mesh['primitives']) == 1, 'DIAGNOSTIC_HIERARCHY')
    prim = mesh['primitives'][0]
    _keys(prim, 'attributes indices mode material')
    require(type(prim.get('mode', 4)) is int and prim.get('mode', 4) == 4 and type(prim['material']) is int
            and prim['material'] == 0 and set(prim['attributes']) == {'POSITION','NORMAL','TEXCOORD_0'},
            'DIAGNOSTIC_TEXTURE_PRIMITIVE')
    mat = doc['materials'][0]
    _keys(mat, 'name doubleSided pbrMetallicRoughness alphaMode')
    require(mat.get('alphaMode', 'OPAQUE') == 'OPAQUE' and type(mat.get('doubleSided', False)) is bool,
            'DIAGNOSTIC_OPAQUE_BASECOLOR')
    pbr = mat['pbrMetallicRoughness']
    _keys(pbr, 'baseColorTexture baseColorFactor metallicFactor roughnessFactor')
    factor = pbr.get('baseColorFactor', [1]*4)
    require(isinstance(factor, list) and len(factor)==4 and all(type(v) in (int, float) and v == 1 for v in factor)
            and all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in
                    (pbr.get('roughnessFactor', 1), pbr.get('metallicFactor', 1))), 'DIAGNOSTIC_BASECOLOR_FACTORS')
    info = pbr['baseColorTexture']
    _keys(info, 'index texCoord')
    require(type(info.get('texCoord', 0)) is int and info.get('texCoord', 0) == 0, 'UV_SET')
    tex = _at(doc['textures'], info['index'])
    _keys(tex, 'source sampler')
    sampler = _at(doc['samplers'], tex['sampler'])
    _keys(sampler, 'magFilter minFilter wrapS wrapT')
    modes = dict(magFilter=sampler['magFilter'], minFilter=sampler['minFilter'],
                 wrapS=sampler.get('wrapS', 10497), wrapT=sampler.get('wrapT', 10497))
    require(all(type(v) is int for v in modes.values()) and modes == dict(
            magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497), 'UNSUPPORTED_DIAGNOSTIC_SAMPLER')
    img = _at(doc['images'], tex['source'])
    _keys(img, 'name mimeType bufferView')
    if 'name' in img:
        label = img['name']
        require(isinstance(label,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_ .-]{0,127}', label)
                and not label.endswith((' ','.')) and not PureWindowsPath(label).is_reserved(),
                'DIAGNOSTIC_IMAGE_LABEL')
    image_id = img['bufferView']
    raw, descriptor = view(image_id)
    _keys(descriptor, 'buffer byteOffset byteLength')
    require(img['mimeType'] == 'image/png' and len(raw) >= 33 and raw[25] in (2,6), 'DIAGNOSTIC_RGB_PNG')
    # Each declared accessor and view has one known use. An image must never double as geometry.
    ids = [prim['indices'], *prim['attributes'].values()]
    require(all(type(i) is int for i in ids) and len(doc['accessors']) == 4 and set(ids)==set(range(4)),
            'DIAGNOSTIC_ACCESSOR_CLOSURE')
    owners = [image_id, *(a['bufferView'] for a in doc['accessors'])]
    require(all(type(i) is int for i in owners) and len(doc['bufferViews']) == 5 and set(owners)==set(range(5)),
            'DIAGNOSTIC_VIEW_CLOSURE')
    ranges = []
    for index in owners:
        _, desc = view(index)
        start = desc.get('byteOffset', 0)
        ranges.append((start, start+desc['byteLength']))
    ranges.sort()
    require(all(left[1] <= right[0] for left, right in zip(ranges, ranges[1:])), 'DIAGNOSTIC_SHARED_VIEW_BYTES')
    digest, = check_pngs([raw])
    size = [int.from_bytes(raw[i:i+4], 'big') for i in (16,20)]
    return dict(schema='mesh-scout-project-texture/1', image_sha256=digest, image_view=image_id,
                image_size=size, texcoord=0, color_space='sRGB', sampler=modes, maya_filter='Mipmap',
                sampling_equivalence='NOT_VERIFIED')


def clean_source(path, pin):
    """Bounded BaseColor profile. All material and geometry data come from the original GLB."""
    import numpy as np
    from mesh_scout_clean_topology import seam_plan

    doc, view, array = read_embedded_glb(path, pin)
    _keys(doc, 'asset scene scenes nodes meshes materials textures images buffers bufferViews accessors samplers')
    require(0 < len(doc['nodes']) == len(doc['meshes']) <= 64 and len(doc['scenes']) == 1 and
            doc.get('scene',0) == 0 and doc['scenes'][0] == {'nodes':list(range(len(doc['nodes'])))},
            'FLAT_CLEAN_SCENE_REQUIRED')
    require(0 < len(doc['materials']) <= 64, 'MATERIAL_COUNT')
    materials = []
    used_textures, used_images = set(), set()
    for mat in doc['materials']:
        _keys(mat, 'name pbrMetallicRoughness doubleSided emissiveFactor alphaMode')
        pbr=mat['pbrMetallicRoughness']
        _keys(pbr,'baseColorTexture baseColorFactor metallicFactor roughnessFactor')
        require(mat.get('alphaMode','OPAQUE') == 'OPAQUE' and mat.get('emissiveFactor',[0,0,0])==[0,0,0]
                and pbr.get('baseColorFactor',[1]*4)==[1]*4, 'UNSUPPORTED_MATERIAL_FACTORS')
        info=pbr['baseColorTexture']
        _keys(info,'index texCoord')
        require(info.get('texCoord',0)==0,'UV_SET')
        tex=_at(doc['textures'],info['index'])
        _keys(tex,'source')
        img=_at(doc['images'],tex['source'])
        _keys(img,'bufferView mimeType name')
        raw,meta=view(img['bufferView'])
        require(img['mimeType']=='image/png' and 'byteStride' not in meta and
                bytes(raw[:8])==bytes.fromhex('89504e470d0a1a0a'),'EMBEDDED_PNG')
        used_images.add(tex['source'])
        used_textures.add(info['index'])
        materials.append(dict(sha256=hashlib.sha256(raw).hexdigest(),metallic=pbr.get('metallicFactor',1.),
                              roughness=pbr.get('roughnessFactor',1.),double_sided=mat.get('doubleSided',False),
                              name=mat.get('name')))
    require(len(used_images)==len(doc['images']) and len(used_textures)==len(doc['textures']),'EXTRA_DEPENDENCY')
    require(all(isinstance(m['name'],str) and m['name'] for m in materials) and
            len({m['name'] for m in materials})==len(materials),'MATERIAL_NAMES')
    sources=[]
    used_mats=set()
    vertex_budget=0
    face_budget=0
    for index,node in enumerate(doc['nodes']):
        _keys(node,'name mesh translation')
        require(node['mesh']==index,'INSTANCE_OR_NODE_ORDER')
        offset=np.asarray(node.get('translation',[0,0,0]),dtype=float)
        require(offset.shape==(3,) and np.isfinite(offset).all(),'TRANSLATION')
        mesh=doc['meshes'][index]
        _keys(mesh,'name primitives')
        require(len(mesh['primitives'])==1,'SINGLE_PRIMITIVE_PER_MESH')
        prim=mesh['primitives'][0]
        _keys(prim,'material mode indices attributes')
        a=prim['attributes']
        require(prim.get('mode',4)==4 and set(a)=={'POSITION','NORMAL','TEXCOORD_0'},'CLEAN_ATTRIBUTES')
        material=_at(materials,prim['material'])
        used_mats.add(prim['material'])
        xyz=array(a['POSITION'],3)
        normals=array(a['NORMAL'],3)
        uv=array(a['TEXCOORD_0'],2)
        indices=array(prim['indices'],1,True).ravel()
        vertex_budget+=len(xyz)
        face_budget+=len(indices)
        require(vertex_budget<=100000 and face_budget<=300000,'FORGE_MESH_BUDGET')
        require(len(xyz)==len(normals)==len(uv) and np.isfinite(xyz).all() and np.isfinite(uv).all() and
                np.isfinite(normals).all() and np.max(abs(np.linalg.norm(normals,axis=1)-1))<1e-4,
                'ATTRIBUTE_VALUES')
        require(len(indices)%3==0 and int(indices.max())<len(xyz) and len(np.unique(indices))==len(xyz),'INDICES')
        faces=indices.reshape(-1,3)
        mapping,topology=seam_plan(xyz.tolist(),faces.tolist())
        require(mapping is not None,'CLEAN_TOPOLOGY '+topology.get('reason',''))
        require(topology['merges']==0 and mapping==list(range(len(xyz))),'WELD_REQUIRED')
        sources.append(dict(node=index,points=(xyz.astype(float)+offset)*100,faces=faces,
                            uv=uv[indices],normals=normals[indices],material=material))
    require(len(used_mats)==len(materials),'UNUSED_MATERIAL')
    return sources


def preflight(source, sha256, profile=CLEAN_STRICT):
    """Return JSON-safe route facts. No subprocesses, converter mutations or fallback."""
    from mesh_scout_receiver import validate_glb
    from mesh_scout_preserve import MAX_BYTES
    from maya_toolkit.asset_paths import local_file_path
    source=Path(source)
    require(local_file_path(str(source.absolute()),literal=True) is not None,'SOURCE_LOCATION')
    require(profile in (CLEAN_STRICT,PRESERVE_VERIFIED),'UNKNOWN_POLICY')
    require(source.suffix.lower()=='.glb','USE_SCOUT_EMBEDDED_GLB')
    try:
        require(source.is_file() and source.stat().st_size<=MAX_BYTES,'SIZE')
        if profile==PRESERVE_VERIFIED:
            parsed=inspect_glb(source,sha256)
            reasons=preserve_profile(parsed)
            require(not reasons,'_'.join(reasons))
            summary=dict(meshes=1,triangles=len(parsed['faces']),textures=sorted(parsed['images']))
        else:
            meshes=clean_source(source,sha256)
            summary=dict(meshes=len(meshes),triangles=sum(len(m['faces']) for m in meshes),
                         textures=sorted({m['material']['sha256'] for m in meshes}))
        doc=validate_glb(source)
        # Reuse the Toolkit decoder (CRC, IEND, palette, pixel budget) before
        # Blender receives any bitmap. Bitmap filenames come only from hashes.
        _, view, _ = read_embedded_glb(source,sha256)
        verified=check_pngs(view(image['bufferView'])[0] for image in doc['images'])
        require(verified==set(summary['textures']),'SOURCE_BITMAP')
        require(hashlib.sha256(source.read_bytes()).hexdigest()==sha256,'SOURCE_CHANGED')
        return dict(profile=profile,source_sha256=sha256,status='PREFLIGHT_ONLY',**summary)
    except (KeyError,IndexError,TypeError,OSError,OverflowError,ValueError,RecursionError) as exc:
        if str(exc).startswith('HOLD_'):
            raise
        raise ValueError('HOLD_INVALID_GLB') from exc


def match_clean(sources,record,receipt):
    """A strict oriented-index/attribute comparison rejects reorder or ambiguous mesh identity."""
    import numpy as np
    baseline=record['baseline']
    graphs={g['sg']['uuid']:g for g in baseline['materials'].values()}
    origin=receipt['clean_maya_receipt']
    require(origin['normalization_mode']=='bottom_center_static_cm_Y_up','NORMALIZATION')
    all_points=np.vstack([m['points'] for m in sources])
    lo=all_points.min(axis=0)
    hi=all_points.max(axis=0)
    offset=np.array([(lo[0]+hi[0])/2,lo[1],(lo[2]+hi[2])/2])
    require(np.allclose(offset,origin['normalization_offset_cm'],atol=.001,rtol=0),'NORMALIZATION_OFFSET')
    remaining=dict(baseline['meshes'])
    require(len(remaining)==len(sources),'MESH_COUNT')
    proof=[]
    for source in sources:
        matches=[]
        for uid,mesh in remaining.items():
            coordinates=mesh['coordinates']
            actual=np.asarray(coordinates['world_points'])
            if (coordinates['units']!='cm' or coordinates['up']!='y' or actual.shape!=source['points'].shape
                    or not np.array_equal(mesh['faces'],source['faces'].ravel()) or
                    mesh['face_counts']!=[3]*len(source['faces'])):
                continue
            error=float(abs(actual+offset-source['points']).max())
            if error<=.001:
                matches.append((uid,mesh,error))
        require(len(matches)==1,'SOURCE_MESH_CORRESPONDENCE')
        uid,mesh,err=matches[0]
        remaining.pop(uid)
        sets=mesh['uv']
        require(len(sets)==1 and mesh['active_uv'] in sets,'UV_SET')
        uv=sets[mesh['active_uv']]
        coords=np.column_stack((uv['u'],1-np.asarray(uv['v'])))[uv['corner_indices']]
        require(coords.shape==source['uv'].shape and uv['face_counts']==mesh['face_counts'],'CORNER_UV_COUNT')
        uv_error=float(abs(coords-source['uv']).max())
        ns=np.asarray(mesh['normals'])[mesh['normal_ids']]
        require(ns.shape==source['normals'].shape and np.max(abs(np.linalg.norm(ns,axis=1)-1))<1e-4,
                'CORNER_NORMAL_COUNT')
        dot=float(np.min((ns*source['normals']).sum(axis=1)))
        require(uv_error<=1e-5 and dot>.9999,'CORNER_ATTRIBUTES')
        slots=mesh['face_groups']
        require(len(slots)==len(source['faces']) and len(set(slots))==1,'FACE_MATERIAL')
        graph=graphs[slots[0]]
        m=source['material']
        require(graph['sha256']==m['sha256'] and graph['color_space']=='sRGB' and
                any(r['sg'].lstrip(':')==graph['sg']['name'] and r['source_material']==m['name']
                    for r in origin['materials']),'SOURCE_MATERIAL')
        proof.append(dict(source_node=source['node'],shape_uuid=uid,vertex_ids=len(source['points']),
                          ordered_triangles=len(source['faces']),corner_uv_max_error=uv_error,
                          min_normal_dot=dot,max_world_delta_cm=err,basecolor_sha256=m['sha256'],
                          shader=graph['shader']['name'],shape=mesh['coordinates']['shape'],source_material=m))
    return proof


def verify_clean_materials(cmds, rows):
    """Verify source scalar factors and sidedness in the live reconstructed or reopened scene."""
    import numpy as np
    def fixed(node, settings):
        for attr, expected in settings.items():
            plug=node+'.'+attr
            require(not cmds.listConnections(plug,source=True,destination=False) and
                    np.allclose(np.ravel(cmds.getAttr(plug)),np.ravel(expected),rtol=0,atol=1e-6),
                    'MATERIAL_PARAMETER '+attr)
    require(cmds.colorManagementPrefs(q=True,cmEnabled=True),'MATERIAL_COLOR_MANAGEMENT')
    for row in rows:
        shader=row['shader']
        material=row['source_material']
        shape,=cmds.ls(row['shape_uuid'],long=True) or []
        fixed(shape,{'doubleSided':material['double_sided']})
        fixed(shader,{'base':1,'metalness':material['metallic'],'specularRoughness':material['roughness'],
                      'emission':0,'transmission':0,'coat':0,'opacity':(1,1,1)})
        src=cmds.connectionInfo(shader+'.baseColor',sourceFromDestination=True)
        file,_,attr=src.partition('.')
        require(attr=='outColor' and cmds.nodeType(file)=='file' and cmds.getAttr(file+'.colorSpace')=='sRGB'
                and cmds.getAttr(file+'.colorManagementEnabled'),'MATERIAL_SOURCE_LINK')
        fixed(file,{'colorGain':(1,1,1),'colorOffset':(0,0,0),'invert':False,'uvTilingMode':0,
                    'useFrameExtension':False})
        place,_,attr=cmds.connectionInfo(file+'.uvCoord',sourceFromDestination=True).partition('.')
        require(attr=='outUV' and cmds.nodeType(place)=='place2dTexture' and
                cmds.isConnected(place+'.outUvFilterSize',file+'.uvFilterSize'),'MATERIAL_UV_LINK')
        fixed(place,{'coverage':(1,1),'translateFrame':(0,0),'rotateFrame':0,'mirrorU':False,
                     'mirrorV':False,'stagger':False,'wrapU':True,'wrapV':True,'repeatUV':(1,1),
                     'offset':(0,0),'rotateUV':0,'noiseUV':(0,0)})
        linked=cmds.uvLink(query=True,texture=file) or []
        require(any(plug.endswith('.uvSet[0].uvSetName') and
                    cmds.ls(plug.partition('.uvSet[')[0],long=True)==[shape] for plug in linked),
                'SOURCE_TEXCOORD_0')


def build_clean(source,pin,out,qa,host):
    """Run only inside one initialized, isolated QA mayapy. Write new package and Import.json together."""
    import maya.cmds as cmds
    from maya_toolkit import clean_handoff,portable_clean,shared_asset
    from maya_toolkit.asset_paths import local_file_path
    from maya_toolkit.mirror_texture_transfer.files import read_bound_json,sha256
    from portable_clean_pilot import produce
    source,out,qa=map(Path,(source,out,qa))
    clean_handoff.qa_host(qa,host)
    for var,name in [('MESHSCOUT_MAYA_IMPORT_ROOT','imports'),('BLENDER_USER_RESOURCES','blender')]:
        require(Path(os.environ.get(var,'')).resolve()==qa.resolve()/name,'PRIVATE_QA_'+name.upper())
    require(not out.exists() and local_file_path(str(out.absolute()),literal=True) is not None and
            not any(out.resolve().is_relative_to(qa.resolve()/name) for name in ('imports','profile')),
            'FORGE_DESTINATION')
    facts=preflight(source,pin,CLEAN_STRICT)
    with tempfile.TemporaryDirectory(prefix='.forge-pending-',dir=out.parent) as temp:
        tmp=Path(temp)
        produced=tmp/'producer'
        old=os.environ.get('MESHSCOUT_FORGE_NO_WELD')
        os.environ['MESHSCOUT_FORGE_NO_WELD']='1'
        try:
            produce(cmds,qa,produced,Path(__file__).parent,source,pin,'ForgeAsset',host,cohort=COHORT)
        finally:
            if old is None:
                os.environ.pop('MESHSCOUT_FORGE_NO_WELD',None)
            else:
                os.environ['MESHSCOUT_FORGE_NO_WELD']=old
        staged=tmp/'ready'
        staged.mkdir()
        package=staged/'package'
        (produced/'export').rename(package)
        export=json.loads((produced/'Export.json').read_bytes())
        seal=export['contract_sha256']
        record,_=portable_clean.custody(package,seal)
        base=package/'provenance'
        receipt=read_bound_json(base/'Receipt.json',record['source_files']['Receipt.json'])
        weld=read_bound_json(base/'Weld.json',record['source_files']['Weld.json'])
        require(weld['meshes'] and all(m['forge_weld_policy']=='IDENTITY_ONLY' and m['merges']==0
                                       for m in weld['meshes']),'CONVERTER_WELD_POLICY')
        proof=match_clean(clean_source(base/'Source.glb',pin),record,receipt)
        verify_clean_materials(cmds,proof)
        result=dict(**facts,contract_sha256=seal,job_id=export['job_id'],receipt_sha256=sha256(base/'Receipt.json'),
                    bridge_version=export['bridge'],world_normalization='bottom_center_static_cm_Y_up',
                    source_to_clean=proof,welds=0,process=os.getpid())
        result['status']='VERIFIED_IMPORT_AWAITING_REOPEN'
        require(sha256(source)==pin,'SOURCE_CHANGED')
        shared_asset.write_new(staged/'Import.json',result)
        staged.rename(out)
        return result

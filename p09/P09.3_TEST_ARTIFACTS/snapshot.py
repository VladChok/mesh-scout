"""Manually executed read-only Maya queries. No bridge import/reload or scene edits.
Private UUID fingerprints stay under work/; public evidence contains counts/hashes.
"""
from pathlib import Path
import json,hashlib,sys,os
import maya.cmds as cmds
import maya.api.OpenMaya as om
ROOT=Path(r'C:\Users\vladek\Documents\Codex\2026-11-03\codex-task-mesh-scout-p09-windows')
OUT=ROOT/'outputs/P09.3_TEST_ARTIFACTS'
PRIVATE=ROOT/'work/p093/private'
mode=json.loads((ROOT/'work/p093/control.json').read_text('utf-8-sig'))['mode']
if mode not in ('before_gltf','after_gltf','after_obj'):raise RuntimeError('Invalid snapshot stage')
def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def uuid(node):return cmds.ls(node,uuid=True)[0]
fingerprints={}
material_ids={uuid(m) for m in cmds.ls(materials=True) or []}
for node in cmds.ls(long=True) or []:
    kind=cmds.nodeType(node);item={'type':kind}
    if kind=='transform':item['matrix']=digest(cmds.xform(node,q=True,ws=True,matrix=True))
    elif kind=='mesh':
        selection=om.MSelectionList();selection.add(node)
        path=selection.getDagPath(0);mesh=om.MFnMesh(path)
        item['geometry']=digest({'points':[(p.x,p.y,p.z) for p in mesh.getPoints(om.MSpace.kObject)],'faces':[list(x) for x in mesh.getVertices()]})
        item['uv']=digest({name:[list(x) for x in mesh.getUVs(name)]+[list(x) for x in mesh.getAssignedUVs(name)] for name in mesh.getUVSetNames()})
        shaders,indices=mesh.getConnectedShaders(path.instanceNumber())
        item['assignment']=digest({'shaders':[om.MFnDependencyNode(s).uuid().asString() for s in shaders],'indices':list(indices)})
    elif uuid(node) in material_ids:
        values={}
        for attr in ('color','baseColor','incandescence','specularColor','diffuse','transparency','roughness','metalness','specularRoughness'):
            if cmds.attributeQuery(attr,node=node,exists=True):values[attr]=cmds.getAttr(node+'.'+attr)
        item['material']=digest({'values':values,'inputs':sorted(cmds.listConnections(node,s=True,d=False,c=True,p=True) or [])})
    elif kind=='file':
        p=Path(cmds.getAttr(node+'.fileTextureName'))
        item['image']=digest({'file_path_hash':digest(str(p)),'image_sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None,'colorspace':cmds.getAttr(node+'.colorSpace')})
    fingerprints[uuid(node)]=item
filename=cmds.file(q=True,sceneName=True)
private={'nodes':fingerprints,'scene_path_hash':digest(filename),'scene_has_filename':bool(filename),'scene_modified':cmds.file(q=True,modified=True)}
(PRIVATE/(mode+'.json')).write_text(json.dumps(private,sort_keys=True,indent=2))
module=sys.modules.get('mesh_scout_maya');state=getattr(module,'_STATE',{});rec=state.get('receiver')
result={'mode':mode,'pid':os.getpid(),'module_loaded':module is not None,'receiver':rec is not None,'timer':state.get('timer') is not None,
        'thread_alive':bool(rec and rec.thread.is_alive()),'ticks':state.get('ticks'),'node_count':len(fingerprints),
        'uuid_set_sha256':digest(sorted(fingerprints)),'fingerprint_sha256':digest(fingerprints),
        'scene_modified':private['scene_modified'],'scene_has_filename':bool(filename),'meshes_total':len(cmds.ls(type='mesh') or [])}
if mode!='before_gltf':
    previous='before_gltf' if mode=='after_gltf' else 'after_gltf'
    before=json.loads((PRIVATE/(previous+'.json')).read_text())
    old=before['nodes'];missing=set(old)-set(fingerprints)
    changed=[key for key in old if key in fingerprints and old[key]!=fingerprints[key]]
    result['preservation']={'baseline':previous,'old_nodes':len(old),'old_uuid_missing':len(missing),'old_fingerprints_changed':len(changed),
        'changed_types':[old[k]['type'] for k in changed],'all_old_uuids_preserved':not missing,'all_old_fingerprints_preserved':not changed,
        'same_scene_path':private['scene_path_hash']==before['scene_path_hash'],'new_nodes':len(set(fingerprints)-set(old))}
    format_name='gltf' if mode=='after_gltf' else 'obj'
    job=json.loads((OUT/format_name/'last-job.json').read_text('utf-8'));ns=job.get('maya_namespace')
    result['job_id']=job.get('job_id');result['meshes']=[];result['materials']=[]
    mats=set()
    for shape in cmds.ls(ns+':*',type='mesh',long=True) or [] if ns else []:
        groups=cmds.listConnections(shape,type='shadingEngine') or []
        for sg in groups:mats.update(cmds.listConnections(sg+'.surfaceShader',s=True,d=False) or [])
        result['meshes'].append({'name':shape,'uuid':uuid(shape),'vertices':cmds.polyEvaluate(shape,vertex=True),'triangles':cmds.polyEvaluate(shape,triangle=True),
            'uv_sets':cmds.polyUVSet(shape,q=True,allUVSets=True),'uv_coordinates':cmds.polyEvaluate(shape,uvcoord=True),'bbox_cm':cmds.exactWorldBoundingBox(shape),'shading_groups':groups})
    for mat in sorted(mats):
        item={'name':mat,'type':cmds.nodeType(mat),'inputs':{},'files':[]}
        for attr in ('color','baseColor','incandescence','emissionColor'):
            if cmds.attributeQuery(attr,node=mat,exists=True):item['inputs'][attr]=cmds.listConnections(mat+'.'+attr,s=True,d=False,plugs=True) or []
        for node in sorted(set(cmds.listHistory(mat) or [])):
            if cmds.nodeType(node)!='file':continue
            p=Path(cmds.getAttr(node+'.fileTextureName'))
            item['files'].append({'node':node,'filename':p.name,'exists':p.is_file(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None,
                'colorspace':cmds.getAttr(node+'.colorSpace'),'outputs':cmds.listConnections(node+'.outColor',s=False,d=True,plugs=True) or []})
        result['materials'].append(item)
(OUT/(mode+'-snapshot.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('P09_3_SNAPSHOT',json.dumps(result,ensure_ascii=False))

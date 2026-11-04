"""Opt-in owned fixtures -> real isolated Blender/FBX/Maya QA. Never GUI exec."""
import argparse
import hashlib
import json
import struct
import sys
import time
import uuid
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'p09/payload/maya'))
from mesh_scout_clean_topology import metrics


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')


def glb_metrics(path):
    raw=path.read_bytes();length=struct.unpack_from('<I',raw,12)[0]
    d=json.loads(raw[20:20+length]);binary=raw[28+length:]
    def accessor(i):
        a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
        count={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        kind={5126:'f',5125:'I',5123:'H'}[a['componentType']]
        size=struct.calcsize('<'+kind*count);stride=v.get('byteStride',size)
        at=v.get('byteOffset',0)+a.get('byteOffset',0)
        return [list(struct.unpack_from('<'+kind*count,binary,at+j*stride)) for j in range(a['count'])]
    result=[]
    for mesh in d['meshes']:
        points=[];faces=[];uvs=[];mapv={}
        for p in mesh['primitives']:
            posid=p['attributes']['POSITION'];pos=accessor(posid)
            uv=accessor(p['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in p['attributes'] else None
            ids=[v[0] for v in accessor(p['indices'])]
            for start in range(0,len(ids),3):
                face=[];corners=[]
                for vertex in ids[start:start+3]:
                    key=(posid,vertex)
                    if key not in mapv:
                        mapv[key]=len(points);points.append(pos[vertex])
                    face.append(mapv[key]);corners.append(uv[vertex] if uv else [])
                faces.append(face);uvs.append(corners)
        result.append(metrics(points,faces,uvs if uv else None))
    return result


def blender(root):
    import bpy
    import maya_convert
    from mesh_scout_clean_blender import snapshot
    assert bpy.app.background
    rows=[]
    for source in sorted((root/'fixtures').glob('*.glb')):
        before=sha(source);start=time.perf_counter();out=root/'converted'/source.stem
        sys.argv=['qa','--',str(source),str(out),'--clean-maya']
        maya_convert.main()
        doc=json.loads((out/'material_manifest.json').read_text('utf-8'))
        objs=[]
        for obj in sorted(bpy.data.objects,key=lambda o:o.name):
            if obj.type!='MESH':
                continue
            state=snapshot(obj.data)
            transform=obj.matrix_world;normal=transform.to_3x3().inverted().transposed()
            world=[list(transform@v.co) for v in obj.data.vertices]
            normals=[list((normal@n.vector).normalized()) for n in obj.data.corner_normals]
            objs.append({'name':obj.name,'state':state,'world_blender_m':world,'world_normals_blender':normals,
                         'slots':[mat.name for mat in obj.data.materials]})
        assert sha(source)==before
        assert doc['source_sha256']==before
        weld=json.loads((out/doc['weld_report']).read_text('utf-8'))
        assert weld['source_glb_sha256']==before and weld['status']==doc['clean_maya']['status']
        for image in doc['images']:
            assert sha(out/'textures'/image['name'])==image['sha256']
        rows.append({'case':source.stem,'source_sha256':before,'source_glb_topology':glb_metrics(source),
                     'elapsed_seconds':time.perf_counter()-start,'manifest':doc,'meshes':objs})
    write(root/'blender-qa.json',{'version':bpy.app.version_string,'hash':bpy.app.build_hash.decode(),'cases':rows})
    print('P096_BLENDER_QA_PASS',len(rows))


def scene_snapshot():
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    import mesh_scout_clean_maya as clean
    data={}
    for n in cmds.ls(long=True):
        uid=cmds.ls(n,uuid=True)[0];kind=cmds.nodeType(n);v={'name':n,'type':kind}
        if kind=='transform':
            v.update(local=cmds.xform(n,q=True,objectSpace=True,matrix=True),world=cmds.xform(n,q=True,worldSpace=True,matrix=True),
                     parent=cmds.listRelatives(n,parent=True,fullPath=True) or [])
        if kind=='mesh':
            v['mesh']=clean.mesh_snapshot(n)
            fn=clean._fn(n);sets,ids=fn.getConnectedShaders(0)
            v['assignments']=[om.MFnDependencyNode(sets[i]).name() if i>=0 else None for i in ids]
        if kind in ('standardSurface','phong','lambert'):
            attr='baseColor' if kind=='standardSurface' else 'color'
            v['color']=cmds.getAttr(n+'.'+attr)
            v['inputs']=cmds.listConnections(n+'.'+attr,source=True,destination=False,plugs=True) or []
        if kind=='file':
            p=Path(cmds.getAttr(n+'.fileTextureName'))
            v.update(path=str(p),sha256=sha(p) if p.is_file() else None,colorSpace=cmds.getAttr(n+'.colorSpace'))
        if kind=='camera':v['focalLength']=cmds.getAttr(n+'.focalLength')
        if kind=='shadingEngine':v['members']=sorted(cmds.sets(n,q=True) or [])
        if kind=='materialInfo':
            v['material']=cmds.listConnections(n+'.material',source=True,destination=False,plugs=True) or []
            v['shadingGroup']=cmds.listConnections(n+'.shadingGroup',source=True,destination=False,plugs=True) or []
        data[uid]=v
    return data


def maya(root):
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import maya.mel as mel
    import maya.api.OpenMaya as om
    import mesh_scout_maya as bridge
    import mesh_scout_clean_maya as clean
    from mesh_scout_receiver import Receiver
    cmds.file(new=True,force=True) # separate mayapy executable only
    cube=cmds.polyCube(name='CapturedAsset_GEO')[0]
    cmds.setAttr(cube+'.translate',17,23,31);cmds.setAttr(cube+'.rotate',13,-11,19)
    cmds.setAttr(cube+'.scale',2,3,4)
    cmds.camera(name='QA_SentinelCamera')
    material=cmds.shadingNode('standardSurface',asShader=True,name='CapturedAsset_MAT')
    cmds.setAttr(material+'.baseColor',.13,.27,.51,type='double3')
    sg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name='QA_SentinelSG')
    cmds.connectAttr(material+'.outColor',sg+'.surfaceShader');cmds.sets(cube,edit=True,forceElement=sg)
    cmds.namespace(add='OwnerNamespace')
    cmds.loadPlugin('fbxmaya',quiet=True);mel.eval('FBXImportMode -v "merge";')
    snap=scene_snapshot
    def point_key(p):return tuple(round(x,2) for x in p)
    rec=Receiver('chrome-extension://'+'a'*32,'b'*40,port=0,import_root=root/'receipts')
    bridge._STATE['receiver']=rec
    cases=json.loads((root/'blender-qa.json').read_text('utf-8'))['cases'];results=[]
    try:
        for case in cases:
            name=case['case'];before=snap();old_ids=set(before)
            original_ns=cmds.namespaceInfo(currentNamespace=True)
            if name=='offset':cmds.namespace(set=':OwnerNamespace')
            import_ns=cmds.namespaceInfo(currentNamespace=True)
            jid=str(uuid.uuid4());folder=root/'receipts'/jid;folder.mkdir(parents=True)
            rec.jobs[jid]={'status':'queued','warnings':[],'clean_maya':True,'asset_name':'CapturedAsset','originals_dir':str(folder)}
            out=root/'converted'/name;start=time.perf_counter()
            bridge._import_maya(jid,out/'import.fbx',out/'material_manifest.json')
            receipt=json.loads((folder/'receipt.json').read_text('utf-8'))
            after=snap();assert all(after.get(uid)==v for uid,v in before.items()),name+' OLD_NODE_CHANGED'
            safety={'before_sha256':hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest(),
                    'after_old_subset_sha256':hashlib.sha256(json.dumps({uid:after[uid] for uid in before},sort_keys=True).encode()).hexdigest(),
                    'before_transforms':{uid:{k:v[k] for k in ('name','local','world','parent')} for uid,v in before.items() if v['type']=='transform'},
                    'after_transforms':{uid:{k:after[uid][k] for k in ('name','local','world','parent')} for uid,v in before.items() if v['type']=='transform'}}
            assert mel.eval('FBXImportMode -q;')=='merge'
            assert cmds.namespaceInfo(currentNamespace=True)==import_ns
            cmds.namespace(set=original_ns)
            info=receipt['clean_maya_receipt'];assert info['old_uuid_matrix_preserved'] is True
            if name in ('ambiguous','nonmanifold','missing-image','missing-uv','missing-normals'):
                assert receipt['clean_status']=='CLEAN_HOLD',receipt
                assert receipt['status']=='error' and receipt['clean_delivered'] is False and receipt['linked_images']==0
                assert receipt['rollback']['status']=='PASS',receipt
                assert snap()==before and not cmds.namespace(exists=':'+receipt['maya_namespace'])
                results.append({'case':name,'expected_hold':True,'receipt':receipt,'old_nodes_preserved':True,'scene_safety':safety})
                continue
            assert receipt['clean_status']=='CLEAN_PASS',receipt
            assert receipt['clean_delivered'] is True
            assert info['asset_name'].startswith('CapturedAsset_')
            bbox=info['resulting_bbox']
            assert abs(bbox[1])<.001 and abs(bbox[0]+bbox[3])<.002 and abs(bbox[2]+bbox[5])<.002,bbox
            for k in ('rotatePivot','scalePivot'):
                assert max(map(abs,info[k]))<.001
            assert info['TRS']=={'translate':[0.,0.,0.],'rotate':[0.,0.,0.],'scale':[1.,1.,1.]}
            if name=='offset':
                assert all(abs(a-b)<.001 for a,b in zip(info['original_bbox'],[10,-3,20,12,5,24]))
                assert all(abs(a-b)<.001 for a,b in zip(bbox,[-1,0,-2,1,8,2]))
            new_ids=set(after)-old_ids
            types={uid:after[uid]['type'] for uid in new_ids}
            expected={'mesh':len(info['meshes']),'transform':len(info['meshes'])+(len(info['meshes'])>1),
                      'standardSurface':len(info['materials']),'shadingEngine':len(info['materials']),
                      'file':len(info['materials']),'place2dTexture':len(info['materials']),
                      'materialInfo':len(info['materials'])}
            if name=='face-materials':expected['groupId']=2
            actual={kind:list(types.values()).count(kind) for kind in set(types.values())}
            if actual!=expected:
                write(root/'unexpected-nodes.json',[{'node':after[uid]['name'],'type':kind,
                    'connections':cmds.listConnections(after[uid]['name'],plugs=True,connections=True) or []}
                    for uid,kind in types.items()])
            assert actual==expected,(name,actual,expected)
            assert not cmds.namespace(exists=':'+receipt['maya_namespace'])
            graph_by_sg={g['sg'].lstrip(':'):g for g in info['materials']}
            graph_rows=[]
            for g in info['materials']:
                assert cmds.nodeType(g['shader'])=='standardSurface'
                connections=cmds.listConnections(g['shader']+'.baseColor',source=True,destination=False,plugs=True)
                assert len(connections)==1 and connections[0].endswith('.outColor')
                file=Path(cmds.getAttr(g['file']+'.fileTextureName'))
                assert file.is_file() and sha(file)==g['png_sha256']
                assert cmds.getAttr(g['file']+'.colorSpace')=='sRGB'
                graph_rows.append({'shader':g['shader'],'sg':g['sg'],'file':g['file'],'sha256':sha(file),'exists':True,'colorSpace':'sRGB'})
            # Independent corner reference from Blender: geometry + UV + normal + face material/PNG.
            all_points=[[p[0]*100,p[2]*100,-p[1]*100] for m in case['meshes'] for p in m['world_blender_m']]
            low=[min(p[k] for p in all_points) for k in range(3)];high=[max(p[k] for p in all_points) for k in range(3)]
            offset=[(low[0]+high[0])/2,low[1],(low[2]+high[2])/2];expected_faces={}
            for m in case['meshes']:
                pts=[[p[0]*100-offset[0],p[2]*100-offset[1],-p[1]*100-offset[2]] for p in m['world_blender_m']]
                uv=next(iter(m['state']['uvs'].values()));at=0
                for i,face in enumerate(m['state']['faces']):
                    alias=m['slots'][m['state']['materials'][i]]
                    mat=next(v for v in case['manifest']['materials'] if v['fbx_name']==alias)
                    image=next(v for v in case['manifest']['images'] if v['name']==mat['textures']['baseColor'])
                    corners={}
                    for j,v in enumerate(face):
                        n=m['world_normals_blender'][at+j]
                        color=next(iter(m['state']['colors'].values()),None)
                        value=color['values'][at+j if color['domain']=='CORNER' else v] if color else None
                        corners[point_key(pts[v])]={'uv':uv[at+j],'normal':[n[0],n[2],-n[1]],'color':value}
                    expected_faces[tuple(sorted(corners))]={'corners':corners,'image_sha256':image['sha256']}
                    at+=len(face)
            measured_faces=0;mesh_rows=[]
            for mesh in info['meshes']:
                node=mesh['name'];state=clean.mesh_snapshot(node);fn=clean._fn(node)
                uv=next(iter(state['uvs'].values()));sets,ids=fn.getConnectedShaders(0);at=0
                shells=fn.getUvShellsIds(next(iter(state['uvs'])))
                api_shells=shells[0] if isinstance(shells[0],int) else shells[1]
                assert api_shells==mesh['uv_shells']
                for i,face in enumerate(state['faces']):
                    key=tuple(sorted(point_key(state['points'][v]) for v in face));reference=expected_faces.pop(key)
                    g=graph_by_sg[om.MFnDependencyNode(sets[ids[i]]).name()]
                    assert g['png_sha256']==reference['image_sha256'],name+' WRONG_FACE_MATERIAL'
                    for j,v in enumerate(face):
                        ref=reference['corners'][point_key(state['points'][v])]
                        uv_id=uv['ids'][at+j];actual_uv=[uv['u'][uv_id],uv['v'][uv_id]]
                        assert max(abs(a-b) for a,b in zip(ref['uv'],actual_uv))<1e-5
                        assert sum(a*b for a,b in zip(ref['normal'],state['normals'][at+j]))>.9999
                        if ref['color'] is not None:
                            actual_color=next(iter(state['colors'].values()))['values'][at+j]
                            assert max(abs(a-b) for a,b in zip(ref['color'],actual_color))<1e-5,(name,ref['color'],actual_color)
                    measured_faces+=1;at+=len(face)
                mesh_rows.append({**mesh,'api_uv_shells':api_shells})
            assert not expected_faces
            if name.startswith('cube-') or name in ('with-camera','offset','face-materials'):
                assert len(mesh_rows)==1 and mesh_rows[0]['vertices']==8 and mesh_rows[0]['connected_components']==1 and mesh_rows[0]['uv_shells']==6
                assert mesh_rows[0]['hard_edges']==12,(name,mesh_rows[0])
            if name=='cylinder':assert mesh_rows[0]['connected_components']==1 and mesh_rows[0]['uv_shells']==3 and mesh_rows[0]['hard_edges']==24
            if name in ('touching','two-textures'):assert len(mesh_rows)==2 and all(m['connected_components']==1 for m in mesh_rows)
            if name=='stress-100':assert mesh_rows[0]['connected_components']==100 and mesh_rows[0]['uv_shells']==600
            assert sha(root/'fixtures'/(name+'.glb'))==case['source_sha256']
            assert info['source_glb_sha256']==case['source_sha256']
            results.append({'case':name,'receipt':receipt,'old_nodes_checked':len(before),'old_nodes_preserved':True,
                'scene_safety':safety,
                'new_node_inventory':actual,'graphs':graph_rows,'meshes':mesh_rows,'face_corner_checks':measured_faces,
                'elapsed_seconds':time.perf_counter()-start})
        # Correct filename/role but wrong declared bytes must never be linked.
        import shutil
        tamper=root/'tampered-image-sha'
        shutil.copytree(root/'converted/cube-basic',tamper,dirs_exist_ok=True)
        document=json.loads((tamper/'material_manifest.json').read_text('utf-8'))
        document['images'][0]['sha256']='0'*64;write(tamper/'material_manifest.json',document)
        before=snap();jid=str(uuid.uuid4());rec.jobs[jid]={'status':'queued','warnings':[],'clean_maya':True}
        bridge._import_maya(jid,tamper/'import.fbx',tamper/'material_manifest.json')
        assert rec.jobs[jid]['clean_status']=='CLEAN_HOLD'
        assert rec.jobs[jid]['clean_reason']=='MATERIAL_HOLD'
        assert rec.jobs[jid]['rollback']['status']=='PASS' and rec.jobs[jid]['linked_images']==0
        after=snap();assert all(after.get(uid)==v for uid,v in before.items())
        results.append({'case':'tampered-image-sha','expected_hold':True,'receipt':rec.jobs[jid],'old_nodes_preserved':True})
        # Fail after clean nodes have been created: rollback must preserve prior scene.
        before=snap();func=clean.mesh_snapshot;calls=0
        def fail_after_source(node):
            nonlocal calls
            calls+=1
            if calls==2:raise RuntimeError('QA_INJECTED_CLEAN_VERIFY_FAILURE')
            return func(node)
        clean.mesh_snapshot=fail_after_source;jid=str(uuid.uuid4())
        rec.jobs[jid]={'status':'queued','warnings':[],'clean_maya':True}
        try:
            bridge._import_maya(jid,root/'converted/cube-basic/import.fbx',root/'converted/cube-basic/material_manifest.json')
            assert rec.jobs[jid]['clean_status']=='CLEAN_ERROR',rec.jobs[jid]
            assert rec.jobs[jid]['rollback']['status']=='PASS',rec.jobs[jid]
        finally:clean.mesh_snapshot=func
        assert snap()==before,'Clean failure cleanup altered old scene'
        for unit,axis in (('m','y'),('cm','z')):
            cmds.currentUnit(linear=unit);cmds.upAxis(axis=axis)
            before=snap()
            assert clean.assemble('unused',[],set(),{},'Unused',None)['reason']=='CLEAN_UNITS_HOLD: REQUIRES_CM_Y_UP'
            assert snap()==before
        cmds.currentUnit(linear='cm');cmds.upAxis(axis='y')
        write(root/'maya-qa.json',{'maya':cmds.about(version=True),'api':cmds.about(apiVersion=True),
            'fbx':cmds.pluginInfo('fbxmaya',query=True,version=True),'cases':results,
            'injected_failure_preserves_existing_scene':True,'scene_has_filename':bool(cmds.file(q=True,sceneName=True)),
            'unsupported_scene_units_and_axis_hold':True,'capture_live':'NOT_RUN','full_pbr':'PARTIAL'})
        print('P096_MAYA_QA_PASS',len(results))
    finally:
        rec.close();maya.standalone.uninitialize()


if __name__=='__main__':
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['blender','maya']);p.add_argument('--work',type=Path,required=True)
    args=p.parse_args(argv);globals()[args.stage](args.work.resolve())

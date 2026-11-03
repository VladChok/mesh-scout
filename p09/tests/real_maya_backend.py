from pathlib import Path
import argparse, tempfile
import sys, json, hashlib, uuid
import maya.standalone
maya.standalone.initialize(name='python')
import maya.cmds as cmds
import maya.mel as mel
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--input-dir',type=Path,required=True)
parser.add_argument('--report',type=Path,required=True)
args=parser.parse_args()
temporary=tempfile.TemporaryDirectory(prefix='meshscout-maya-backend-')
receipts=Path(temporary.name)
sys.path.insert(0,str(ROOT/'payload/maya'))
import mesh_scout_maya as bridge
from mesh_scout_receiver import Receiver
cmds.file(new=True,force=True) # only this separate mayapy process, never an open GUI scene
sentinel=cmds.polyCube(name='P09_Triangle')[0]
cmds.setAttr(sentinel+'.translate',17,23,31)
sentinel_matrix=cmds.xform(sentinel,query=True,worldSpace=True,matrix=True)
mat=cmds.shadingNode('phong',asShader=True,name='P09_Albedo')
cmds.setAttr(mat+'.color',0.2,0.3,0.4,type='double3')
sentinel_color=cmds.getAttr(mat+'.color')[0]
baseline=set(cmds.ls(uuid=True))
rec=Receiver('chrome-extension://'+'a'*32,'b'*40,port=0,import_root=receipts)
bridge._STATE['receiver']=rec
reports=[]
try:
    cmds.loadPlugin('fbxmaya',quiet=True)
    mel.eval('FBXImportMode -v "merge";')
    for name in ('p09.glb','p09.gltf','sample-triangle.obj'):
        jid=str(uuid.uuid4());out=args.input_dir/name
        preserved=receipts/jid;preserved.mkdir(parents=True)
        rec.jobs[jid]={'status':'queued','originals_dir':str(preserved),'warnings':[]}
        bridge._import_maya(jid,out/'import.fbx',out/'material_manifest.json')
        receipt=rec.jobs[jid]
        assert mel.eval('FBXImportMode -q;')=='merge','FBX setting not restored'
        assert cmds.xform(sentinel,query=True,worldSpace=True,matrix=True)==sentinel_matrix,'Existing transform changed'
        assert cmds.getAttr(mat+'.color')[0]==sentinel_color,'Existing material changed'
        assert receipt['meshes']==1 and receipt['vertices']==3 and receipt['uv_coordinates']==3,receipt
        assert receipt['linked_images']==1,receipt
        ns=receipt['maya_namespace']
        meshes=cmds.ls(ns+':*',type='mesh',long=True) or []
        textures=[]
        for node in cmds.ls('MeshScout_*',type='file') or []:
            p=Path(cmds.getAttr(node+'.fileTextureName'))
            textures.append({'node':node,'colorspace':cmds.getAttr(node+'.colorSpace'),'sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None,
                'outputs':cmds.listConnections(node+'.outColor',plugs=True,source=False,destination=True) or []})
        reports.append({'source':name,'maya_version':cmds.about(version=True),'units':cmds.currentUnit(query=True,linear=True),
            'up_axis':cmds.upAxis(query=True,axis=True),'baseline_preserved':baseline.issubset(set(cmds.ls(uuid=True))),
            'receipt':receipt,'meshes':[{'name':m,'bbox_cm':cmds.exactWorldBoundingBox(m),'uv_coordinates':cmds.polyEvaluate(m,uvcoord=True)} for m in meshes],
            'texture_nodes':textures})
    before_failure=set(cmds.ls(uuid=True))
    actual_add=bridge._add_texture_nodes
    def fail_texture(*args):raise RuntimeError('QA injected texture failure')
    bridge._add_texture_nodes=fail_texture
    jid=str(uuid.uuid4());out=args.input_dir/'p09.glb'
    rec.jobs[jid]={'status':'queued','warnings':[]}
    failed=False
    try:bridge._import_maya(jid,out/'import.fbx',out/'material_manifest.json')
    except RuntimeError as e:failed=str(e)=='QA injected texture failure'
    finally:bridge._add_texture_nodes=actual_add
    assert failed and set(cmds.ls(uuid=True))==before_failure,'Failed import did not roll back'
    reports.append({'injected_import_failure_rolled_back':True,'same_name_transform_and_material_preserved':True,'fbx_import_setting_restored':True})
    args.report.write_text(json.dumps(reports,indent=2))
    print('P09_MAYA_BACKEND_QA_OK')
finally:
    rec.close()
    maya.standalone.uninitialize()
    temporary.cleanup()

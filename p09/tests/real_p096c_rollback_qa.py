"""Real isolated mayapy fault QA. NEVER run in a live owner's Maya session."""
import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import queue
import shutil
import sys
import uuid
from unittest.mock import patch
from urllib.request import Request,urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'payload/maya'))
from real_p096_clean_qa import scene_snapshot,write,sha


def run(root):
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import maya.mel as mel
    import mesh_scout_maya as bridge
    import mesh_scout_clean_maya as clean
    from mesh_scout_receiver import Receiver
    origin='chrome-extension://'+'a'*32;token='b'*40
    rec=Receiver(origin,token,port=0,import_root=root/'fault-receipts')
    bridge._STATE.update(receiver=rec,ready=queue.Queue(),busy=None)
    rows=[]
    protected={p:sha(p) for p in (root/'fixtures').glob('*.glb')}
    protected.update({p:sha(p) for p in (root/'converted').rglob('*.png')})
    cases=[('after-fbx','after_fbx_import','CLEAN_ERROR'),
        ('after-shader','after_shader','CLEAN_ERROR'),('after-sg','after_sg','CLEAN_ERROR'),
        ('after-file','after_file','CLEAN_ERROR'),('partial-source-cleanup','source_cleanup_delete','CLEAN_ERROR'),
        ('face-material-native-fault','after_rename','CLEAN_ERROR'),
        ('after-rename','after_rename','CLEAN_ERROR'),('rename-exception','rename','CLEAN_ERROR'),
        ('rollback-fault','after_shader','CLEAN_ROLLBACK_HOLD'),
        ('partial-rollback-fault','after_shader','CLEAN_ROLLBACK_HOLD'),
        ('foreign-independent','after_shader','CLEAN_ERROR'),
        ('foreign-namespace','after_shader','CLEAN_ROLLBACK_HOLD'),
        ('foreign-dependent','after_shader','CLEAN_ROLLBACK_HOLD'),
        ('foreign-native-dependent','after_shader','CLEAN_ROLLBACK_HOLD'),
        ('foreign-history','after_fbx_import','CLEAN_ROLLBACK_HOLD'),
        ('foreign-child','after_fbx_import','CLEAN_ROLLBACK_HOLD'),
        ('shared-shader','after_fbx_import','CLEAN_ROLLBACK_HOLD'),
        ('wrong-material-owner','after_fbx_import','CLEAN_HOLD'),
        ('locked-owned','after_shader','CLEAN_ROLLBACK_HOLD'),
        ('partial-import-exception','import','CLEAN_ROLLBACK_HOLD'),
        ('unclaimed-constructor','constructor','CLEAN_ROLLBACK_HOLD'),
        ('wrong-namespace-constructor','constructor','CLEAN_ROLLBACK_HOLD'),
        ('modified-flag-not-reset','after_shader','CLEAN_ERROR'),
        ('namespace-collision','none','CLEAN_HOLD'),('units-m','none','CLEAN_HOLD'),
        ('axis-z','none','CLEAN_HOLD'),('conversion-error','none','CLEAN_ERROR'),
        ('hold-then-good','none','CLEAN_HOLD')]
    try:
        cmds.loadPlugin('fbxmaya',quiet=True)
        for name,stage,expected in cases:
            # Test setup only; source transaction itself must NEVER reset/save.
            cmds.file(new=True,force=True);cmds.currentUnit(linear='cm');cmds.upAxis(axis='y')
            cube=cmds.polyCube(name='CapturedAsset_GEO')[0]
            cmds.setAttr(cube+'.translate',13,21,-9);cmds.setAttr(cube+'.rotate',5,11,17)
            mat=cmds.shadingNode('standardSurface',asShader=True,name='CapturedAsset_MAT')
            sg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name='SentinelSG')
            file=cmds.shadingNode('file',asTexture=True,name='SentinelFile')
            cmds.setAttr(file+'.fileTextureName',str(root/'converted/cube-basic/textures/f98da5e423d2134c6aefb635.png'),type='string')
            cmds.setAttr(file+'.colorSpace','sRGB',type='string')
            cmds.connectAttr(file+'.outColor',mat+'.baseColor');cmds.connectAttr(mat+'.outColor',sg+'.surfaceShader')
            cmds.sets(cube,edit=True,forceElement=sg);cmds.camera(name='SentinelCamera')
            cmds.namespace(add='OwnerNamespace');cmds.namespace(set=':OwnerNamespace')
            jid=str(uuid.uuid4());namespace='MS_'+jid.replace('-','')
            if name=='namespace-collision':
                cmds.namespace(add=':'+namespace);cmds.createNode('transform',name=':'+namespace+':ExistingOwnerNode')
            if name=='units-m':cmds.currentUnit(linear='m')
            if name=='axis-z':cmds.upAxis(axis='z')
            if name=='modified-flag-not-reset':cmds.file(modified=False) # synthetic test setup only
            mel.eval('FBXImportMode -v "merge";')
            before=scene_snapshot();reference=dict(before);foreign={};journals=[];fired=[];native_before_fault=[]
            folder=root/'fault-receipts'/jid;folder.mkdir(parents=True)
            shutil.copyfile(root/'fixtures/cube-basic.glb',folder/'source.glb')
            rec.jobs[jid]={'status':'queued','clean_maya':True,'asset_name':'CapturedAsset','warnings':[],
                'originals_dir':str(folder),'model_path':str(folder/'source.glb')}
            original_init=clean.ImportJournal.__init__;original_file=cmds.file
            original_rename=cmds.rename;original_shader=cmds.shadingNode;original_delete=cmds.delete
            def init(self,*a,**k):original_init(self,*a,**k);journals.append(self)
            def foreign_reference():
                current=scene_snapshot()
                for u,old in before.items():
                    if current[u]==old:continue
                    # Only the membership deliberately changed by this fault
                    # may differ; never rebaseline unrelated import damage.
                    allowed=(name=='shared-shader' and old['name'].lstrip(':')=='SentinelSG') or (
                        name=='foreign-independent' and old['name'].lstrip(':')=='initialShadingGroup')
                    assert allowed and old['type']=='shadingEngine',(name,old,current[u])
                    assert {k:v for k,v in old.items() if k!='members'}=={k:v for k,v in current[u].items() if k!='members'}
                    assert set(old['members']).issubset(current[u]['members']) and len(current[u]['members'])==len(old['members'])+1
                    reference[u]=current[u]
                foreign.update({u:v for u,v in current.items() if u not in before and u not in journals[0].owned})
            def fault(at,journal):
                if at=='rollback_delete' and name=='partial-rollback-fault':
                    fired.append(at);raise RuntimeError('TEST_PRIVATE_PATH_TOKEN_NEVER_PUBLISH')
                if at!=stage or fired:return
                fired.append(at)
                native_before_fault.extend({'uuid':u,'type':cmds.nodeType(clean._node(u))} for u in journal.owned
                    if clean._node(u) and cmds.nodeType(clean._node(u)) in ('materialInfo','groupId'))
                if name=='face-material-native-fault':
                    assert sum(x['type']=='groupId' for x in native_before_fault)==2
                if name=='foreign-independent':
                    n=cmds.polyCube(name=':ConcurrentForeignCube')[0];cmds.setAttr(n+'.translate',7,8,9)
                    foreign_reference()
                if name=='foreign-namespace':
                    cmds.createNode('transform',name=':'+namespace+':ForeignUnknown')
                    foreign_reference()
                if name=='foreign-dependent':
                    n=cmds.shadingNode('lambert',asShader=True,name=':ConcurrentForeignMaterial')
                    shader=next(clean._node(u) for u in journal.owned if clean._node(u) and cmds.nodeType(clean._node(u))=='standardSurface')
                    cmds.connectAttr(shader+'.outColor',n+'.color');foreign_reference()
                if name=='foreign-native-dependent':
                    n=cmds.createNode('materialInfo',name=':ForeignMaterialInfo')
                    shader=next(clean._node(u) for u in journal.owned if clean._node(u) and cmds.nodeType(clean._node(u))=='standardSurface')
                    cmds.connectAttr(shader+'.message',n+'.material');foreign_reference()
                if name=='foreign-child':
                    parent=next(clean._node(u) for u in journal.owned if clean._node(u) and cmds.nodeType(clean._node(u))=='transform')
                    cmds.createNode('transform',name=':ForeignChild',parent=parent);foreign_reference()
                if name=='foreign-history':
                    shape=next(clean._node(u) for u in journal.owned if clean._node(u) and cmds.nodeType(clean._node(u))=='mesh')
                    history=cmds.createNode('polyCube',name=':ForeignConstructionHistory')
                    cmds.connectAttr(history+'.output',shape+'.inMesh');foreign_reference()
                if name=='shared-shader':
                    shape=next(clean._node(u) for u in journal.owned if clean._node(u) and cmds.nodeType(clean._node(u))=='mesh')
                    cmds.sets(shape,edit=True,forceElement=':SentinelSG');foreign_reference()
                    return # let validation detect the external SG
                if name=='wrong-material-owner':return
                if name=='locked-owned':
                    node=next(clean._node(u) for u in journal.owned if cmds.nodeType(clean._node(u))=='standardSurface')
                    cmds.lockNode(node,lock=True)
                raise RuntimeError('TEST_PRIVATE_PATH_TOKEN_NEVER_PUBLISH')
            def importing(*a,**k):
                assert not k.get('new') and not k.get('save'),'source reset/saved scene'
                assert not ('modified' in k and not (k.get('q') or k.get('query'))),'source reset modified flag'
                result=original_file(*a,**k)
                if name=='partial-import-exception' and k.get('i'):
                    fired.append('import');raise RuntimeError('TEST_PRIVATE_PATH_TOKEN_NEVER_PUBLISH')
                return result
            def renaming(node,target,*a,**k):
                if name=='rename-exception' and target.startswith(':CapturedAsset_'):
                    fired.append('rename');raise RuntimeError('TEST_PRIVATE_PATH_TOKEN_NEVER_PUBLISH')
                return original_rename(node,target,*a,**k)
            def shading(kind,*a,**k):
                result=original_shader(kind,*a,**k)
                if name=='unclaimed-constructor' and kind=='standardSurface':
                    fired.append('constructor');raise RuntimeError('TEST_PRIVATE_PATH_TOKEN_NEVER_PUBLISH')
                if name=='wrong-namespace-constructor' and kind=='standardSurface':
                    fired.append('constructor')
                    foreign_node=original_shader(kind,asShader=True,name=':ForeignConstructorReturn')
                    foreign_reference()
                    return foreign_node
                return result
            def deleting(*a,**k):
                if name=='rollback-fault':raise RuntimeError('TEST_PRIVATE_PATH_TOKEN_NEVER_PUBLISH')
                return original_delete(*a,**k)
            with ExitStack() as stack:
                for target,attr,value in ((clean.ImportJournal,'__init__',init),(clean,'checkpoint',fault),
                    (cmds,'file',importing),(cmds,'rename',renaming),(cmds,'shadingNode',shading),(cmds,'delete',deleting)):
                    stack.enter_context(patch.object(target,attr,value))
                if name=='wrong-material-owner':
                    stack.enter_context(patch.object(bridge,'_match_imported_material',return_value='CapturedAsset_MAT'))
                if name=='conversion-error':
                    bridge._STATE['ready'].put((jid,None,None,'TEST_PRIVATE_PATH_TOKEN_NEVER_PUBLISH'))
                    bridge._tick(0,0)
                else:
                    fixture='ambiguous' if name=='hold-then-good' else 'face-materials' if name=='face-material-native-fault' else 'cube-basic'
                    out=root/'converted'/fixture
                    bridge._import_maya(jid,out/'import.fbx',out/'material_manifest.json')
            job=rec.jobs[jid];after=scene_snapshot()
            assert job['clean_status']==expected,(name,job)
            assert job['status']=='error' and job['clean_delivered'] is False and job['linked_images']==0,(name,job)
            assert all(after.get(u)==v for u,v in reference.items()),name+' OLD_NODE_MUTATED'
            assert all(after.get(u)==v for u,v in foreign.items()),name+' FOREIGN_NODE_MUTATED'
            assert cmds.namespaceInfo(currentNamespace=True)=='OwnerNamespace'
            assert mel.eval('FBXImportMode -q;')=='merge'
            assert not cmds.file(q=True,sceneName=True)
            assert all(j.callback is None for j in journals)
            if name=='modified-flag-not-reset':
                assert job['rollback']['scene_modified_before'] is False and job['rollback']['scene_modified_after'] is True
            if expected!='CLEAN_ROLLBACK_HOLD':
                assert job['rollback']['status']=='PASS'
                assert not set(after)-set(before)-set(foreign),name+' OWNED_DEBRIS'
                if name!='namespace-collision':assert not cmds.namespace(exists=':'+namespace)
            else:
                assert job['rollback']['status']=='HOLD' and job['rollback']['quarantine_mode']=='in_place_no_further_mutation'
                assert job['rollback']['remaining_owned_uuids'] or job['rollback']['unattributed_namespace_count']
            request=Request('http://127.0.0.1:'+str(rec.server.server_port)+'/v1/jobs/'+jid,data=b'',
                headers={'Origin':origin,'Authorization':'Bearer '+token})
            with urlopen(request,timeout=4) as response:
                assert response.status==200
                http_receipt=json.load(response)
            disk=json.loads((folder/'receipt.json').read_text('utf-8'))
            assert disk==http_receipt==job
            assert 'TEST_PRIVATE_PATH_TOKEN_NEVER_PUBLISH' not in json.dumps(job)
            assert sha(folder/'source.glb')==protected[root/'fixtures/cube-basic.glb']
            second=None
            if name=='hold-then-good':
                second_id=str(uuid.uuid4());rec.jobs[second_id]={'status':'queued','clean_maya':True,'asset_name':'CapturedAsset','warnings':[]}
                out=root/'converted/cube-basic';bridge._import_maya(second_id,out/'import.fbx',out/'material_manifest.json')
                second=rec.jobs[second_id];assert second['clean_status']=='CLEAN_PASS',second
                assert second['clean_maya_receipt']['asset_name']=='CapturedAsset_002'
            rows.append({'case':name,'expected':expected,'receipt':disk,'http_receipt_matches_disk':True,
                'before':before,'after_old':{u:after[u] for u in before},'after_inventory':{u:{'name':v['name'],'type':v['type']} for u,v in after.items()},
                'injected_reference_old':reference,'foreign_before':foreign,
                'foreign_after':{u:after[u] for u in foreign},'foreign_preserved':True,
                'faults':fired,'native_before_fault':native_before_fault,'callbacks_removed':True,'second_attempt':second})
        assert all(sha(p)==digest for p,digest in protected.items())
        write(root/'rollback-qa.json',{'maya_api':cmds.about(apiVersion=True),'fbx':cmds.pluginInfo('fbxmaya',q=True,version=True),
            'cases':rows,'source_glb_png_sha_unchanged':True,'source_file_count':len(protected),'gui':'NOT_RUN','product_release':'HOLD'})
        print('P096C_ROLLBACK_MAYA_PASS',len(rows))
    finally:
        rec.close();maya.standalone.uninitialize()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--work',type=Path,required=True)
    run(parser.parse_args().work.resolve())

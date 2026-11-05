"""Disposable mayapy only. No receiver constructor/listener, no live scene."""
import copy
import json
import os
import shutil
import queue
from pathlib import Path
import sys
from types import SimpleNamespace
import uuid
from unittest.mock import patch

from p02_dcc_driver import PAYLOAD, load_json, sha, write_json, read_glb
sys.path.insert(0,str(PAYLOAD))
from p02_maya_capture_qa import make_sentinel
from real_p096_clean_qa import scene_snapshot


def main():
    work=Path(sys.argv[1]).resolve()
    assert Path(os.environ['MESHSCOUT_P02_QA_ROOT']).resolve()==work
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import maya.mel as mel
    import mesh_scout_clean_maya as clean
    import mesh_scout_maya as bridge
    from mesh_scout_receiver import Receiver,import_options
    assert cmds.about(batch=True)
    make_sentinel(work)
    # Exercise the production preservation and receipt methods without invoking
    # Receiver.__init__, which would bind an HTTP listener.
    rec=Receiver.__new__(Receiver)
    rec.jobs={};rec.root=work/'receiving';rec.root.mkdir()
    rec.uploads={};rec.queue=queue.Queue()
    rec.import_root=work/'receipts';rec.import_root.mkdir(exist_ok=True)
    def make_job(source,mode):
        jid=str(uuid.uuid4());folder=rec.root/jid;folder.mkdir()
        original=folder/'payload.glb';shutil.copyfile(source,original)
        saved=rec.preserve(jid,original,sha(source),'owned-fixture')
        doc,_,images=read_glb(source)
        count=len(doc['meshes'])
        triangles=sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
        provenance={'schema':'mesh-scout-review/v1','session_id':str(uuid.uuid4()),
            'engine':'webglripper-1.3.2','selected_indices':list(range(count)),
            'selected_names':['Owned selection '+str(i) for i in range(count)],
            'selected_count':count,'triangles':triangles,'texture_count':len(images)}
        meta={'kind':'glb','clean_maya':mode=='clean','review_provenance':provenance}
        if mode=='raw':meta['maya_mode']='raw_preserve'
        rec.jobs[jid]={'status':'queued','warnings':[],'asset_name':'P03Owned',**saved,**import_options(meta)}
        return jid
    bridge._STATE['receiver']=rec
    rows=[]
    original_proof=clean.raw_geometry_proof
    def proof(meshes,report,aliases):
        try:return original_proof(meshes,report,aliases)
        except Exception:
            print('P03_RAW_PROOF_COUNTS',json.dumps({'expected':[(m['vertices'],len(m['triangles'])) for m in report['meshes']],
                'actual':[(clean._fn(m).numVertices,clean._fn(m).numPolygons) for m in meshes]}))
            raise
    clean.raw_geometry_proof=proof
    for row in load_json(work/'cases.json'):
        name,mode=row['case'],row['mode'];source=work/'fixtures'/(name+'.glb')
        out=work/'converted'/(name+'-'+mode);before=scene_snapshot()
        jid=make_job(source,mode)
        if row.get('conversion_error'):
            bridge._STATE['ready'].put((jid,None,None,row['conversion_error']))
            bridge._STATE['busy']=jid
            bridge._tick(0,0)
            assert rec.jobs[jid]['raw_status']==row['conversion_error'] and not rec.jobs[jid]['raw_delivered']
            assert rec.jobs[jid]['rollback']['reason']=='NO_SCENE_IMPORT_STARTED'
            assert scene_snapshot()==before
            rows.append({**row,'old_scene_preserved':True,'raw_status':rec.jobs[jid]['raw_status']})
            continue
        bridge._import_maya(jid,out/'import.fbx',out/'material_manifest.json')
        receipt=rec.jobs[jid];after=scene_snapshot()
        disk=load_json(Path(receipt['originals_dir'])/'receipt.json')
        assert disk==receipt and not (rec.root/jid).exists()
        assert sha(Path(receipt['model_path']))==row['source_sha256']
        assert disk['review_provenance']==receipt['review_provenance']
        assert all(after.get(uid)==record for uid,record in before.items()), name+' old scene changed'
        assert sha(source)==row['source_sha256']
        assert mel.eval('FBXImportMode -q;')=='merge'
        if mode=='clean':
            expected='CLEAN_PASS' if name in ('cube-basic','gpu-cube') else 'CLEAN_HOLD'
            assert receipt['clean_status']==expected, receipt
        else:
            assert receipt.get('raw_status')=='RAW_IMPORTED_WITH_WARNINGS', receipt
            assert receipt['raw_delivered'] and not receipt.get('clean_delivered')
            assert receipt['raw_maya_receipt']['old_scene_snapshot_preserved']
            if name=='missing-uv':assert receipt['raw_maya_receipt']['uv_preserved']=='SOURCE_UV0_ABSENT'
            if name=='missing-image':assert receipt['images']==0
            if name=='missing-normals':assert receipt['raw_maya_receipt']['normals_preserved']=='SOURCE_NORMALS_ABSENT_NOT_PROVEN'
            if name=='node-placement':
                assert receipt['raw_maya_receipt']['source_placement'][0]['translation']==[1,2,3]
                assert receipt['raw_maya_receipt']['source_placement'][0]['scale']==[2,3,4]
        # Private full graphs are not exported; only sanitized receipt/counters.
        public=copy.deepcopy(receipt)
        public.pop('model_path',None)
        public.pop('originals_dir',None)
        public.pop('transaction_journal',None)
        rows.append({**row,'old_scene_preserved':True,'receipt':public})
    # Tampered image must hold before scene mutation and preserve original.
    source=work/'fixtures/cube-basic.glb';out=work/'converted/cube-basic-raw'
    original=load_json(out/'material_manifest.json');bad=copy.deepcopy(original)
    bad['images'][0]['sha256']='0'*64
    test=out/'tampered.json';write_json(test,bad);before=scene_snapshot();jid=make_job(source,'raw')
    bridge._import_maya(jid,out/'import.fbx',test)
    assert rec.jobs[jid]['raw_status']=='RAW_TEXTURE_SHA_HOLD'
    assert rec.jobs[jid]['rollback']['status']=='PASS' and scene_snapshot()==before
    rows.append({'case':'tampered-image-sha','raw_status':rec.jobs[jid]['raw_status'],'old_scene_preserved':True})
    # Failure after FBX creation must delete only witnessed import-owned nodes.
    before=scene_snapshot();jid=make_job(source,'raw')
    with patch.object(clean,'raw_geometry_proof',side_effect=RuntimeError('RAW_INJECTED_QA_HOLD')):
        bridge._import_maya(jid,out/'import.fbx',out/'material_manifest.json')
    assert rec.jobs[jid]['raw_status']=='RAW_INJECTED_QA_HOLD',rec.jobs[jid]
    assert rec.jobs[jid]['rollback']['status']=='PASS',rec.jobs[jid]
    assert scene_snapshot()==before
    rows.append({'case':'after-fbx-proof-fault','raw_status':rec.jobs[jid]['raw_status'],
                 'rollback':rec.jobs[jid]['rollback'],'old_scene_preserved':True})
    before=scene_snapshot();jid=make_job(source,'raw');reverse=copy.deepcopy(original)
    for mesh in reverse['raw_preserve']['meshes']:
        for face in mesh['triangles']:face['corners'].reverse()
    test=out/'reversed-winding.json';write_json(test,reverse)
    bridge._import_maya(jid,out/'import.fbx',test)
    assert rec.jobs[jid]['raw_status']=='RAW_GEOMETRY_UV_NORMAL_MATERIAL_HOLD',rec.jobs[jid]
    assert rec.jobs[jid]['rollback']['status']=='PASS' and scene_snapshot()==before
    rows.append({'case':'reversed-winding-proof','raw_status':rec.jobs[jid]['raw_status'],
                 'rollback':rec.jobs[jid]['rollback'],'old_scene_preserved':True})
    write_json(work/'evidence/maya.json',{'maya_api':cmds.about(apiVersion=True),
        'fbx_version':cmds.pluginInfo('fbxmaya',q=True,version=True),'listener_started':False,
        'scene_named':bool(cmds.file(q=True,sceneName=True)),'cases':rows})
    print('P03_MAYA_QA_PASS',len(rows))
    maya.standalone.uninitialize()


if __name__=='__main__':main()

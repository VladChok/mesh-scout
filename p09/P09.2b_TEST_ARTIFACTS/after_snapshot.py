"""Run manually in the existing Maya AFTER the one Chrome send completes.
Queries only; no bridge import/reload/start/stop, saves, scene edits or callbacks.
"""
from pathlib import Path
import sys, os, json, hashlib
import maya.cmds as cmds

OUT = Path(r'C:\Users\vladek\Documents\Codex\2026-11-03\codex-task-mesh-scout-p09-windows\outputs\P09.2b_TEST_ARTIFACTS')
job = json.loads((OUT/'last-job.json').read_text('utf-8'))
ns = job.get('maya_namespace')
if job.get('status') != 'done' or not ns:
    raise RuntimeError('No completed fixture job; do not retry Send')
module = sys.modules.get('mesh_scout_maya')
state = getattr(module, '_STATE', {})
rec = state.get('receiver')
result = {'pid': os.getpid(), 'module_loaded': module is not None,
          'receiver': rec is not None, 'timer': state.get('timer') is not None,
          'thread_alive': bool(rec and rec.thread.is_alive()),
          'ticks': state.get('ticks'), 'scene_modified': cmds.file(q=True, modified=True),
          'meshes_total': len(cmds.ls(type='mesh') or []),
          'scene_has_filename': bool(cmds.file(q=True, sceneName=True)),
          'job_id': job.get('job_id'), 'namespace': ns, 'meshes': [], 'materials': []}
materials=set()
for shape in cmds.ls(ns+':*',type='mesh',long=True) or []:
    groups=cmds.listConnections(shape,type='shadingEngine') or []
    for sg in groups:
        materials.update(cmds.listConnections(sg+'.surfaceShader',s=True,d=False) or [])
    result['meshes'].append({'name':shape,'uuid':cmds.ls(shape,uuid=True)[0],
        'vertices':cmds.polyEvaluate(shape,vertex=True),'triangles':cmds.polyEvaluate(shape,triangle=True),
        'uv_sets':cmds.polyUVSet(shape,q=True,allUVSets=True),
        'uv_coordinates':cmds.polyEvaluate(shape,uvcoord=True),
        'bbox_cm':cmds.exactWorldBoundingBox(shape),'shading_groups':groups})
for mat in sorted(materials):
    item={'name':mat,'type':cmds.nodeType(mat),'inputs':{},'files':[]}
    for attr in ('color','baseColor','incandescence','emissionColor'):
        if cmds.attributeQuery(attr,node=mat,exists=True):
            item['inputs'][attr]=cmds.listConnections(mat+'.'+attr,s=True,d=False,plugs=True) or []
    for node in sorted(set(cmds.listHistory(mat) or [])):
        if cmds.nodeType(node)!='file':continue
        path=Path(cmds.getAttr(node+'.fileTextureName'))
        item['files'].append({'node':node,'filename':path.name,'exists':path.is_file(),
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None,
            'colorspace':cmds.getAttr(node+'.colorSpace'),
            'outputs':cmds.listConnections(node+'.outColor',s=False,d=True,plugs=True) or []})
    result['materials'].append(item)
(OUT/'maya-after-snapshot.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('P09_2B_AFTER',json.dumps(result,ensure_ascii=False))

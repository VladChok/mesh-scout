"""Bounded QA-only viewport diagnostic. No Bridge reload, scene save or import."""
import os,json,sys,time,hashlib,types,traceback
from pathlib import Path
_qa=Path(r'$QA_ROOT')
assert os.getpid()==34592,'This is not the verified R1 QA Maya'
assert Path(os.environ['MAYA_APP_DIR']).resolve()==_qa/'maya-profile'
assert Path(os.environ['LOCALAPPDATA']).resolve()==_qa/'local'
_run=_qa/'r1/cold-b'
import maya.cmds as _c
import mesh_scout_maya as _b
from real_p096_clean_qa import scene_snapshot as _scene
from PySide6 import QtCore as _QtCore,QtGui as _QtGui
assert Path(_b.__file__).resolve()==_qa/'local/MeshScout/maya/mesh_scout_maya.py'
assert not _b._STATE['busy'] and _b._STATE['ready'].empty()
_panel='modelPanel4'
_keys=('rendererName','useDefaultMaterial','displayTextures','displayAppearance','displayLights','textureDisplay')
def _r1inspect(label):
    flags={k:_c.modelEditor(_panel,q=True,**{k:True}) for k in _keys}
    files=[]
    for node in _c.ls(type='file') or []:
        path=Path(_c.getAttr(node+'.fileTextureName'));im=_QtGui.QImage(str(path))
        files.append({'node':node,'path_private':str(path),'exists':path.is_file(),
          'sha256':hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None,
          'colorspace':_c.getAttr(node+'.colorSpace'),'outColor':_c.getAttr(node+'.outColor'),
          'rgba':im.pixelColor(0,0).getRgb() if not im.isNull() else None,
          'uv_links':_c.uvLink(q=True,texture=node) or [],'outputs':_c.listConnections(node+'.outColor',plugs=True,source=False,destination=True) or []})
    workspace=Path(_c.workspace(q=True,rootDirectory=True)).resolve()
    data={'pid':os.getpid(),'time':time.time(),'flags':flags,'files':files,
          'autosave_enabled':_c.autoSave(q=True,enable=True),'workspace_is_qa':workspace.is_relative_to(_qa),
          'workspace_private':str(workspace)}
    (_run/(label+'.json')).write_text(json.dumps(data,indent=2),encoding='utf-8')
    return data
_result=_r1inspect('viewport-probe-initial')
print('R1_VIEWPORT_PROBE',json.dumps({'pid':os.getpid(),'flags':_result['flags'],'png_count':len(_result['files'])}))

# A small fixed diagnostic gateway avoids repeated manual Script Editor input.
# The only changing operations affect this QA viewport; model data is compared.
assert 'meshscout_r1_view_probe' not in sys.modules,'Probe already active; do not run twice'
_module=types.ModuleType('meshscout_r1_view_probe');_module.last=None
def _r1poll():
    try:
        path=_run/'viewport-command.json'
        if not path.exists():return
        command=json.loads(path.read_text('utf-8'))
        if command['id']==_module.last:return
        _module.last=command['id'];action=command['action']
        assert not _b._STATE['busy'] and _b._STATE['ready'].empty()
        before=_scene();allowed=set()
        if action=='inspect':_r1inspect('viewport-'+command['id'])
        elif action=='textured':
            _c.modelEditor(_panel,e=True,rendererName='vp2Renderer',useDefaultMaterial=False,displayTextures=True,displayAppearance='smoothShaded')
            _c.refresh(force=True);_r1inspect('viewport-'+command['id'])
        elif action=='refresh_gpu':
            _c.ogs(reset=True);_c.refresh(force=True);_r1inspect('viewport-'+command['id'])
        elif action=='frame_assets':
            camera=_c.modelPanel(_panel,q=True,camera=True)
            if _c.nodeType(camera)=='camera':camera=_c.listRelatives(camera,parent=True,fullPath=True)[0]
            assert camera.rsplit('|',1)[-1].startswith('QA_CAPTURE_CAMERA')
            allowed.add(_c.ls(camera,uuid=True)[0])
            _c.lookThru(_panel,camera)
            _c.xform(camera,worldSpace=True,translation=(450,300,450),rotation=(-25,45,0))
            _c.refresh(force=True);_r1inspect('viewport-'+command['id'])
        elif action=='capture':
            _c.refresh(force=True)
            _c.playblast(editorPanelName=_panel,format='image',compression='png',completeFilename=str(_run/(command['id']+'-viewport.png')),
                frame=_c.currentTime(q=True),viewer=False,forceOverwrite=True,offScreen=True,offScreenViewportUpdate=True,widthHeight=(1000,700),percent=100)
        else:raise ValueError('Unsupported fixed diagnostic action')
        after=_scene()
        assert all(after.get(k)==v for k,v in before.items() if k not in allowed),'Viewport operation changed unrelated existing scene data'
        (_run/('viewport-result-'+command['id']+'.json')).write_text(json.dumps({'ok':True,'pid':os.getpid(),'unrelated_scene_preserved':True,'added_native_nodes':len(set(after)-set(before)),
          'intentional_capture_camera_delta':[{'before':before[k],'after':after[k]} for k in allowed]}),encoding='utf-8')
    except Exception:
        (_run/'viewport-probe-error.txt').write_text(traceback.format_exc(),encoding='utf-8')
_module.timer=_QtCore.QTimer();_module.timer.setInterval(750);_module.timer.timeout.connect(_r1poll);_module.timer.start()
sys.modules['meshscout_r1_view_probe']=_module

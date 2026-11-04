"""R1 trusted controller. Only an explicitly launched, isolated disposable Maya."""
import hashlib,json,os,sys,time,traceback
from pathlib import Path
QA=Path(os.environ['MESHSCOUT_QA_ROOT']).resolve()
RUN=Path(os.environ['MESHSCOUT_QA_RUN']).resolve()
assert RUN.is_relative_to(QA/'r1')
assert Path(os.environ['MAYA_APP_DIR']).resolve()==QA/'maya-profile'
assert Path(os.environ['LOCALAPPDATA']).resolve()==QA/'local'
assert Path(os.environ['MESHSCOUT_MAYA_IMPORT_ROOT']).resolve()==QA/'imports'
sys.path.insert(0,str(QA/'local/MeshScout/maya'))
REPO=Path(os.environ['MESHSCOUT_QA_REPO']).resolve()
sys.path.insert(1,str(REPO/'p09/tests'))
import maya.cmds as cmds
import maya.utils
from PySide6 import QtCore

def write(name,value):
    path=RUN/name;temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    os.replace(temp,path)

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,default=str).encode()).hexdigest()

def current_scene():
    from real_p096_clean_qa import scene_snapshot
    return scene_snapshot()

def initialize():
    global bridge,baseline,settle_candidate,timer,last,seen,panel
    try:
        assert not cmds.about(batch=True),'GUI Maya required'
        assert not cmds.file(q=True,sceneName=True) and not cmds.file(q=True,reference=True)
        assert not cmds.ls(type='mesh') and not cmds.ls(type='unknown')
        cmds.window('MayaWindow',e=True,title='Mesh Scout R1 OWNED QA PID '+str(os.getpid()))
        cmds.loadPlugin('fbxmaya',quiet=True)
        cmds.currentUnit(linear='cm');cmds.upAxis(axis='y')
        sentinel=cmds.polyCube(name='QA_EXISTING_SENTINEL')[0]
        cmds.setAttr(sentinel+'.translate',-400,10,-100,type='double3')
        cmds.setAttr(sentinel+'.rotateY',17)
        material=cmds.shadingNode('standardSurface',asShader=True,name='QA_EXISTING_MAT')
        sg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name='QA_EXISTING_SG')
        cmds.connectAttr(material+'.outColor',sg+'.surfaceShader',force=True)
        cmds.sets(sentinel,e=True,forceElement=sg)
        camera=cmds.camera(name='QA_CAPTURE_CAMERA')[0]
        cmds.setAttr(camera+'.translate',450,300,450,type='double3')
        cmds.setAttr(camera+'.rotate',-25,45,0,type='double3')
        panels=cmds.getPanel(type='modelPanel') or []
        assert panels
        panel='modelPanel4' if 'modelPanel4' in panels else panels[0]
        cmds.lookThru(panel,camera)
        cmds.modelEditor(panel,e=True,displayAppearance='smoothShaded',displayTextures=True,displayLights='default')
        cmds.select(clear=True)
        baseline=None;settle_candidate=None;last=None;seen=set()
        import mesh_scout_maya as bridge
        result=bridge.start(show_ui=False)
        write('startup.json',{'pid':os.getpid(),'time':time.time(),'gui':True,'root_checks':True,'diagnostics':result,
             'modules':{name:hashlib.sha256(Path(__import__(name).__file__).read_bytes()).hexdigest() for name in
               ('mesh_scout_maya','mesh_scout_receiver','maya_convert','mesh_scout_clean_topology','mesh_scout_clean_blender','mesh_scout_clean_maya')}})
        assert result['receiver_present'] and result['timer_handle_present']
        timer=QtCore.QTimer();timer.setInterval(750);timer.timeout.connect(observe);timer.start()
    except Exception:write('startup-error.json',{'error':traceback.format_exc()})

def snapshot(label):
    import mesh_scout_clean_maya as clean
    scene=current_scene()
    checks={} if baseline is None else {u:scene.get(u)==v for u,v in baseline.items()}
    meshes=[]
    for name in cmds.ls(type='mesh',long=True) or []:
        state=clean.mesh_snapshot(name)
        parent=cmds.listRelatives(name,parent=True,fullPath=True)[0]
        meshes.append({'name':name,'uuid':cmds.ls(name,uuid=True)[0],'state':state,'metrics':state['metrics'],
            'bbox':cmds.exactWorldBoundingBox(name),'transform':{'name':parent,
             'translate':cmds.getAttr(parent+'.translate'),'rotate':cmds.getAttr(parent+'.rotate'),'scale':cmds.getAttr(parent+'.scale'),
             'rotate_pivot_world':cmds.xform(parent,q=True,worldSpace=True,rotatePivot=True),
             'scale_pivot_world':cmds.xform(parent,q=True,worldSpace=True,scalePivot=True)}})
    data={'pid':os.getpid(),'time':time.time(),'label':label,'diagnostics':bridge.diagnostics(),
          'scene_named':bool(cmds.file(q=True,sceneName=True)),'scene_modified':bool(cmds.file(q=True,modified=True)),
          'scene':scene,'fingerprint':fingerprint(scene),'baseline_set':baseline is not None,
          'baseline_preserved':None if baseline is None else all(checks.values()),
          'changed_baseline_ids':[u for u,v in checks.items() if not v],'meshes':meshes,
          'jobs':dict(bridge._STATE['receiver'].jobs)}
    write(label+'.json',data)
    return data

def capture(label):
    before=current_scene()
    cmds.refresh(force=True)
    image=RUN/(label+'-viewport.png')
    returned=cmds.playblast(editorPanelName=panel,format='image',compression='png',completeFilename=str(image),
        frame=cmds.currentTime(q=True),viewer=False,forceOverwrite=True,offScreen=True,offScreenViewportUpdate=True,
        widthHeight=(1000,700),percent=100,showOrnaments=True)
    assert image.is_file() and image.read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
    outliner=False
    try:
        from maya import OpenMayaUI
        from shiboken6 import wrapInstance
        from PySide6 import QtWidgets
        panels=cmds.getPanel(type='outlinerPanel') or []
        if panels:
            editor=cmds.outlinerPanel(panels[0],q=True,outlinerEditor=True)
            pointer=OpenMayaUI.MQtUtil.findControl(editor)
            if pointer:outliner=wrapInstance(int(pointer),QtWidgets.QWidget).grab().save(str(RUN/(label+'-outliner.png')),'PNG')
    except Exception:pass
    after=current_scene()
    write(label+'-capture.json',{'method':'actual GUI Maya playblast offscreen viewport; native Qt Outliner grab',
        'pid':os.getpid(),'viewport_png':image.name,'viewport_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),
        'outliner_captured':outliner,'scene_unchanged_by_capture':before==after,'returned_private':returned})
    assert before==after,'Capture changed scene data'

def observe():
    global last,baseline,settle_candidate
    try:
        write('heartbeat.json',{'pid':os.getpid(),'time':time.time(),'diagnostics':bridge.diagnostics()})
        rec=bridge._STATE['receiver']
        for jid,job in list(rec.jobs.items()):
            if job.get('status') in ('done','error','cancelled') and jid not in seen:
                snapshot('job-'+jid);seen.add(jid)
        path=RUN/'command.json'
        if not path.is_file():return
        command=json.loads(path.read_text('utf-8'))
        if command['id']==last:return
        last=command['id'];action=command['action']
        if action=='snapshot':snapshot('snapshot-'+last)
        elif action=='baseline_a':
            assert not rec.jobs and not bridge._STATE['busy']
            settle_candidate=current_scene();write('baseline-a.json',{'time':time.time(),'scene':settle_candidate,'fingerprint':fingerprint(settle_candidate)})
        elif action=='baseline_b':
            assert not rec.jobs and not bridge._STATE['busy'] and settle_candidate is not None
            now=current_scene();assert now==settle_candidate,'Baseline not stable; no import allowed'
            baseline=now;write('baseline-b.json',{'time':time.time(),'scene':now,'fingerprint':fingerprint(now)})
            snapshot('baseline-accepted')
        elif action=='capture':capture(last)
        elif action=='quit':
            assert baseline is not None and current_scene()==baseline,'Only unchanged pre-import sentinel scene may quit'
            assert not cmds.file(q=True,sceneName=True) and not cmds.file(q=True,reference=True)
            assert not rec.jobs and not bridge._STATE['busy'] and bridge._STATE['ready'].empty()
            snapshot('before-quit')
            result=bridge.stop(show_ui=False)
            assert not result['receiver_present'] and not result['timer_handle_present']
            write('quit-request.json',{'pid':os.getpid(),'time':time.time(),'diagnostics':result,
                  'mechanism':'Maya executeDeferred after Qt timer disconnect/stop; no OS terminate'})
            timer.stop();timer.timeout.disconnect(observe);timer.deleteLater()
            maya.utils.executeDeferred('import maya.cmds as _r1_cmds; _r1_cmds.quit(force=True)')
        else:raise ValueError('unsupported QA command')
    except Exception:write('controller-error-'+str(last)+'.json',{'error':traceback.format_exc()})

maya.utils.executeDeferred(initialize)

"""Session-scoped primary Maya diagnostics. No Bridge start/stop/reload or prefs writes."""
import ctypes,datetime,hashlib,json,os,sys,time,traceback,types
from pathlib import Path
from ctypes import wintypes
BASE=Path(__B_WORKSPACE__);RUN=BASE/'work/p097b';CFG=json.loads((RUN/'private/controller-config.json').read_text('utf-8'))
assert os.getpid()==CFG['pid'],'Wrong primary process'
k=ctypes.WinDLL('kernel32',use_last_error=True);k.GetCurrentProcess.restype=wintypes.HANDLE
k.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
ft=[wintypes.FILETIME() for _ in range(4)];assert k.GetProcessTimes(k.GetCurrentProcess(),*[ctypes.byref(x) for x in ft])
created=((ft[0].dwHighDateTime<<32)|ft[0].dwLowDateTime)/10000000-11644473600
assert abs(created-CFG['created_unix'])<.01,'Process creation changed'
import maya.cmds as c
import maya.utils
from PySide6 import QtCore
USER=Path(c.internalVar(userScriptDir=True)).resolve();APP=Path(CFG['app_maya']).resolve()
assert USER==Path(CFG['user_scripts']).resolve()
assert Path(os.environ['LOCALAPPDATA']).resolve()==APP.parent.parent
assert not Path(c.internalVar(userAppDir=True)).resolve().is_relative_to(BASE/'work/final/private/live-qa')
NAMES=('mesh_scout_maya','mesh_scout_receiver','maya_convert','mesh_scout_clean_topology','mesh_scout_clean_blender','mesh_scout_clean_maya')
BR=sys.modules.get('mesh_scout_maya');assert BR is not None,'Bridge not autoloaded; do not recover automatically'
assert Path(BR.__file__).resolve().parent==USER
PHASE=CFG['phase'];OUT=RUN/PHASE;OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(name,obj):
    p=OUT/name;t=p.with_suffix('.tmp');t.write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str),encoding='utf-8');os.replace(t,p)
def scene():
    import maya.api.OpenMaya as om
    data={}
    for n in c.ls(long=True):
        uid=c.ls(n,uuid=True)[0];kind=c.nodeType(n);v={'name':n,'type':kind}
        if kind=='transform':v.update(local=c.xform(n,q=True,objectSpace=True,matrix=True),world=c.xform(n,q=True,worldSpace=True,matrix=True),parent=c.listRelatives(n,parent=True,fullPath=True) or [])
        if kind=='mesh':
            assert PHASE=='new','Unexpected user geometry before cutover'
            import mesh_scout_clean_maya as clean
            v['mesh']=clean.mesh_snapshot(n);fn=clean._fn(n);sets,ids=fn.getConnectedShaders(0)
            v['assignments']=[om.MFnDependencyNode(sets[i]).name() if i>=0 else None for i in ids]
        if kind in ('standardSurface','phong','lambert'):
            attr='baseColor' if kind=='standardSurface' else 'color';v['color']=c.getAttr(n+'.'+attr);v['inputs']=c.listConnections(n+'.'+attr,source=True,destination=False,plugs=True) or []
        if kind=='file':
            p=Path(c.getAttr(n+'.fileTextureName'));v.update(path=str(p),sha256=sha(p) if p.is_file() else None,colorSpace=c.getAttr(n+'.colorSpace'))
        if kind=='camera':v['focalLength']=c.getAttr(n+'.focalLength')
        if kind=='shadingEngine':v['members']=sorted(c.sets(n,q=True) or [])
        if kind=='materialInfo':v.update(material=c.listConnections(n+'.material',source=True,destination=False,plugs=True) or [],shadingGroup=c.listConnections(n+'.shadingGroup',source=True,destination=False,plugs=True) or [])
        data[uid]=v
    return data
def highlevel():
    st=BR._STATE;r=st.get('receiver');srv=getattr(r,'server',None);thread=getattr(r,'thread',None)
    return {'pid':os.getpid(),'time':time.time(),'profile':'PRIMARY','user_scripts_match':True,'phase':PHASE,
      'named':bool(c.file(q=True,sceneName=True)),'modified':bool(c.file(q=True,modified=True)),
      'meshes':len(c.ls(type='mesh') or []),'refs':len(c.file(q=True,reference=True) or []),'unknown':len(c.ls(type='unknown') or []),'nodes':len(c.ls() or []),
      'receiver':r is not None,'port':getattr(srv,'server_port',None),'thread_alive':thread.is_alive() if thread else None,'timer':st.get('timer') is not None,
      'ticks':st.get('ticks'),'busy':bool(st.get('busy')),'queue':r.queue.qsize() if r else None,'ready':st['ready'].qsize(),'uploads':len(getattr(r,'uploads',{})),
      'jobs':dict(getattr(r,'jobs',{})),'autosave_enabled':c.autoSave(q=True,enable=True),'plugins':sorted(c.pluginInfo(q=True,listPlugins=True) or []),
      'module_shas':{n:sha(sys.modules[n].__file__) for n in NAMES if n in sys.modules and Path(sys.modules[n].__file__).is_file()}}
def idle_empty_guard():
    h=highlevel();assert not h['named'] and not h['modified'] and h['meshes']==h['refs']==h['unknown']==0,'SCENE_OR_RUNTIME_CHANGED'
    assert not h['busy'] and h['queue']==h['ready']==h['uploads']==0 and not h['jobs'],'ACTIVE_WORK'
    assert h['receiver'] and h['port']==17556 and h['thread_alive'] and h['timer'],'BRIDGE_STARTUP_HOLD'
    assert set(c.ls(assemblies=True,long=True) or [])=={'|persp','|top','|front','|side'},'NONDEFAULT_DAG_PRESENT'
    if PHASE=='old':assert h['nodes']==56 and len(h['plugins'])==65,'PROFILE_OR_SCENE_CHANGED'
    return h
def snapshot(label):
    h=highlevel();h['scene']=scene();write(label+'.json',h);return h
def native_capture(label):
    h=highlevel();assert PHASE=='new' and len(h['jobs'])==1
    receipt=next(iter(h['jobs'].values()));assert receipt['clean_status']=='CLEAN_PASS' and receipt['clean_delivered']
    before=scene();panel='modelPanel4';original=c.modelPanel(panel,q=True,camera=True);selection=c.ls(selection=True,long=True) or []
    keys=('useDefaultMaterial','displayTextures','displayAppearance','displayLights');flags={key:c.modelEditor(panel,q=True,**{key:True}) for key in keys}
    assert not c.objExists('MeshScout_P097B_CAPTURE_TEMP')
    camera=None;owned=[]
    try:
        camera,shape=c.camera(name='MeshScout_P097B_CAPTURE_TEMP');owned=c.ls([camera,shape],uuid=True)
        assert len(owned)==2 and all(u not in before for u in owned)
        c.setAttr(camera+'.translate',450,300,450,type='double3');c.setAttr(camera+'.rotate',-25,45,0,type='double3')
        c.lookThru(panel,camera);c.modelEditor(panel,e=True,useDefaultMaterial=False,displayTextures=True,displayAppearance='smoothShaded',displayLights='default');c.refresh(force=True)
        c.playblast(editorPanelName=panel,format='image',compression='png',completeFilename=str(OUT/(label+'-viewport.png')),frame=c.currentTime(q=True),viewer=False,forceOverwrite=True,offScreen=True,offScreenViewportUpdate=True,widthHeight=(1000,700),percent=100)
    finally:
        c.lookThru(panel,original);c.modelEditor(panel,e=True,**flags)
        if camera:
            assert set(c.ls([camera,shape],uuid=True))==set(owned);c.delete(camera)
        c.select(selection,replace=True) if selection else c.select(clear=True)
    assert scene()==before,'CAPTURE_CHANGED_EXISTING_SCENE'
    from maya import OpenMayaUI
    from shiboken6 import wrapInstance
    from PySide6 import QtWidgets
    outliner=False
    panels=c.getPanel(type='outlinerPanel') or []
    if panels:
        editor=c.outlinerPanel(panels[0],q=True,outlinerEditor=True);ptr=OpenMayaUI.MQtUtil.findControl(editor)
        if ptr:outliner=wrapInstance(int(ptr),QtWidgets.QWidget).grab().save(str(OUT/(label+'-outliner.png')),'PNG')
    write(label+'-capture.json',{'pid':os.getpid(),'method':'actual GUI Maya playblast and native Qt Outliner, not OS screenshot','existing_scene_preserved':scene()==before,
       'temporary_own_camera_nodes_created_removed':2,'original_camera_restored':True,'viewport_flags_restored':True,'selection_restored':True,'outliner':outliner,
       'viewport_sha256':sha(OUT/(label+'-viewport.png'))})
assert 'meshscout_primary_cutover_controller' not in sys.modules,'Do not execute twice'
idle_empty_guard()
if PHASE=='new':
    for name in NAMES:
        p=USER/(name+'.py');assert sha(p)==CFG['candidate_shas'][name+'.py']
        __import__(name);assert Path(sys.modules[name].__file__).resolve()==p
baseline=scene();initial=highlevel();write('initial.json',initial);write('initial-scene-private.json',baseline)
write('launch-env-private.json',{'cwd_private':os.getcwd(),'user_app_dir_private':c.internalVar(userAppDir=True),'user_pref_dir_private':c.internalVar(userPrefDir=True),'workspace_private':c.workspace(q=True,rootDirectory=True),
    'environment_private':{key:os.environ.get(key) for key in ('MAYA_APP_DIR','LOCALAPPDATA','MAYA_SCRIPT_PATH','MAYA_MODULE_PATH','PYTHONPATH','MAYA_SKIP_USERSETUP_PY','MESHSCOUT_MAYA_IMPORT_ROOT','MESHSCOUT_BLENDER_EXE')}})
mod=types.ModuleType('meshscout_primary_cutover_controller');mod.last=None;mod.candidate=None;mod.accepted=None;mod.seen=set()
def poll():
    try:
        h=highlevel();write('heartbeat.json',{k:v for k,v in h.items() if k not in ('jobs','plugins')})
        for jid,job in h['jobs'].items():
            if job.get('status') in ('done','error','cancelled') and jid not in mod.seen:snapshot('job-'+jid);mod.seen.add(jid)
        path=OUT/'command.json'
        if not path.exists():return
        cmd=json.loads(path.read_text('utf-8'))
        if cmd['id']==mod.last:return
        mod.last=cmd['id'];action=cmd['action']
        if action=='snapshot':snapshot('snapshot-'+mod.last)
        elif action in ('baseline_a','baseline_b'):
            assert PHASE=='new';idle_empty_guard();s=scene()
            if action=='baseline_a':mod.candidate=s
            else:assert s==mod.candidate,'STARTUP_NOT_SETTLED';mod.accepted=s
            snapshot(action)
        elif action=='capture':native_capture(mod.last)
        elif action=='quit':
            assert PHASE=='old';idle_empty_guard();assert scene()==baseline,'SCENE_OR_RUNTIME_CHANGED'
            arm=json.loads((RUN/'private/close-arm.json').read_text('utf-8'));assert arm['pid']==os.getpid() and arm['backup_verified'] and arm['extension_path_verified']
            assert time.time()-arm['at']<90,'Stale close arm'
            for row in arm['files']:
                p=Path(row['source_private']);assert sha(p)==row['sha256'] if row['exists'] else not p.exists()
            write('quit-request.json',{'pid':os.getpid(),'at':time.time(),'guard_pass':True,'mechanism':'Maya executeDeferred cmds.quit(force=False); no force, no Bridge stop/reload'})
            mod.timer.stop();mod.timer.timeout.disconnect(poll);mod.timer.deleteLater()
            maya.utils.executeDeferred('import maya.cmds as _p097b_cmds; _p097b_cmds.quit(force=False)')
        else:raise ValueError('Unsupported fixed controller action')
    except Exception:write('error-'+str(mod.last)+'.json',{'error':traceback.format_exc()})
mod.timer=QtCore.QTimer();mod.timer.setInterval(750);mod.timer.timeout.connect(poll);mod.timer.start();sys.modules[mod.__name__]=mod
print('P097B_PRIMARY_GUARD',json.dumps({k:initial[k] for k in ('pid','phase','profile','named','modified','meshes','refs','nodes','queue','ready','uploads','receiver','thread_alive','timer','ticks')}))

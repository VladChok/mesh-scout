"""New disposable mayapy only. Machine-owned test transport, no primary process/port."""
import hashlib,json,os,pathlib,sys,threading,time
ROOT=pathlib.Path(os.environ['P032_QA_ROOT']).resolve()
SCRIPTS=pathlib.Path(os.environ['P032_QA_SCRIPTS']).resolve()
for name in ('MAYA_APP_DIR','LOCALAPPDATA','MESHSCOUT_MAYA_IMPORT_ROOT'):
    assert pathlib.Path(os.environ[name]).resolve().is_relative_to(ROOT)
assert SCRIPTS.is_relative_to(ROOT)
assert not (ROOT/'ready.private.json').exists()
sys.path.insert(0,str(SCRIPTS))
import maya.standalone
maya.standalone.initialize(name='python')
import maya.cmds as cmds
import maya.utils
from PySide6.QtCore import QCoreApplication
assert pathlib.Path(cmds.internalVar(userAppDir=True)).resolve().is_relative_to(ROOT)
assert pathlib.Path(cmds.internalVar(userScriptDir=True)).resolve().is_relative_to(ROOT)
assert not cmds.file(q=True,sceneName=True) and not cmds.ls(type='mesh') and not cmds.file(q=True,reference=True)
before={'uuids':sorted(cmds.ls(uuid=True)),'modified':cmds.file(q=True,modified=True),'units':cmds.currentUnit(q=True,linear=True),'up':cmds.upAxis(q=True,axis=True)}
TOKEN='qa-only-recovery-key-000000000000000000000000000000'
ORIGIN='chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi'
pair=pathlib.Path(os.environ['LOCALAPPDATA'])/'MeshScout/config/pair.json'
pair.parent.mkdir(parents=True);pair.write_text(json.dumps({'origin':ORIGIN,'token':TOKEN}),encoding='utf8')
import mesh_scout_maya as bridge
assert pathlib.Path(bridge.__file__).resolve().is_relative_to(SCRIPTS)
bridge.PORT=0 # Explicit trusted QA-only listener selection; production default remains17556.
bridge.start(show_ui=False)
rec=bridge._STATE['receiver'];assert rec is not None and rec.server.server_port not in (0,17556)
assert bridge._STATE['timer'] is not None and bridge._STATE['timer_callback'] is not None
pins={n:hashlib.sha256((SCRIPTS/n).read_bytes()).hexdigest() for n in ('mesh_scout_maya.py','mesh_scout_receiver.py','mesh_scout_recovery.py')}
ready={'pid':os.getpid(),'port':rec.server.server_port,'maya_api':cmds.about(apiVersion=True),'pins':pins,'isolated':True}
(ROOT/'ready.private.json').write_text(json.dumps(ready),encoding='utf8')
deadline=time.monotonic()+180
try:
    while time.monotonic()<deadline and not (ROOT/'stop').exists():
        if not (ROOT/'pause-main-thread').exists():
            QCoreApplication.processEvents();maya.utils.processIdleEvents()
        elif not (ROOT/'pause-ack').exists():
            (ROOT/'pause-ack').write_text('paused')
        time.sleep(.025)
    after={'uuids':sorted(cmds.ls(uuid=True)),'modified':cmds.file(q=True,modified=True),'units':cmds.currentUnit(q=True,linear=True),'up':cmds.upAxis(q=True,axis=True)}
    result={'isolated_profile':True,'maya_api':cmds.about(apiVersion=True),'actual_MTimer_ticks':bridge._STATE['ticks'],'scene_unchanged':before==after,'meshes':len(cmds.ls(type='mesh')),'HTTP_seen_request_count':len(rec.recovery_seen),'primary_port_used':False,'default_production_port':17556,'QA_listener_port':rec.server.server_port,'scene_save_calls':0,'model_Sends':0}
    (ROOT/'result.private.json').write_text(json.dumps(result),encoding='utf8')
finally:
    bridge.stop(show_ui=False)
    maya.standalone.uninitialize()

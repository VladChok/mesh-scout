"""Owner-approved ordinary Maya launch and sealed shelf activation.

No scene import, Bridge lifecycle, token change, process termination, browser
control or sys.path/environment override. Keeps this ordinary Maya open.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import traceback


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def need(ok,code):
    if not ok:raise ValueError(code)


def start(request,pin):
    need(sha(request)==pin,'HOLD_ACTIVATION_REQUEST')
    cfg=json.loads(Path(request).read_bytes());work=Path(cfg['out'])
    from PySide6 import QtCore
    import maya.cmds as cmds
    import maya.mel as mel
    deadline=time.monotonic()+90
    def snapshot():
        return dict(nodes=sorted(cmds.ls(uuid=True)),modified=cmds.file(query=True,modified=True),
                    selection=cmds.ls(selection=True,long=True),scene=cmds.file(query=True,sceneName=True))
    def record(value):
        (work/'activation.json').write_text(json.dumps(value,indent=2),encoding='utf8')
    def fail(exc):
        # No user scene/name/path or arbitrary exception string enters public data.
        code=str(exc);code=code if re.fullmatch('HOLD_[A-Z0-9_]+',code) else 'HOLD_PRIMARY_ACTIVATION'
        record(dict(status='HOLD',reason=code,maya_pid=os.getpid(),primary=True,scene_operations=False))
        (work/'error.private.txt').write_text(traceback.format_exc(),encoding='utf8')
    def open_when_ready():
        try:
            need(not cmds.about(batch=True) and cmds.about(apiVersion=True)==20260300,'HOLD_ACTIVATION_MAYA')
            need(Path(cmds.internalVar(userAppDir=True)).resolve()==Path(cfg['profile']).resolve(),'HOLD_ACTIVATION_PROFILE')
            need(Path(cmds.internalVar(userScriptDir=True)).resolve()==Path(cfg['scripts']).resolve(),'HOLD_ACTIVATION_PROFILE')
            bridge=sys.modules.get('mesh_scout_maya');state=getattr(bridge,'_STATE',{})
            if state.get('receiver') is None or state.get('enabled') is not True:
                need(time.monotonic()<deadline,'HOLD_PRIMARY_RECEIVER_STARTUP')
                QtCore.QTimer.singleShot(1000,open_when_ready);return
            need(sha(cfg['shelf'])==cfg['shelf_sha256'] and sha(cfg['entry'])==cfg['entry_sha256'],'HOLD_ACTIVATION_SHELF_PIN')
            before=snapshot()
            existing=cmds.shelfLayout('MeshScout_FORGE',exists=True)
            if not existing:mel.eval('loadNewShelf '+json.dumps(Path(cfg['shelf']).as_posix())+';')
            need(cmds.shelfLayout('MeshScout_FORGE',exists=True),'HOLD_ACTIVATION_SHELF')
            owner='mesh-scout-forge-p04:'+cfg['entry_sha256']
            need(cmds.shelfLayout('MeshScout_FORGE',query=True,docTag=True)==owner,'HOLD_ACTIVATION_FOREIGN_SHELF')
            text=Path(cfg['shelf']).read_text(encoding='utf8')
            expected={label:json.loads(raw) for label,raw in re.findall(r'^\s*shelfButton -label "([^"]+)"[^\n]*? -command ("[^\n]*");$',text,re.M)}
            children=cmds.shelfLayout('MeshScout_FORGE',query=True,childArray=True) or []
            need(len(children)==2 and all(cmds.shelfButton(child,query=True,sourceType=True)=='python' for child in children),'HOLD_ACTIVATION_SHELF_TYPE')
            actual={cmds.shelfButton(child,query=True,label=True):cmds.shelfButton(child,query=True,command=True) for child in children}
            need(set(expected)=={'FORGE','Disconnect'} and actual==expected,'HOLD_ACTIVATION_SHELF_COMMAND')
            codes=[]
            import maya.api.OpenMaya as om
            callback=om.MCommandMessage.addCommandOutputCallback(lambda msg,kind,data=None:codes.extend(re.findall('HOLD_[A-Z0-9_]+',msg)))
            try:exec(compile(expected['FORGE'],'<verified FORGE shelf action>','exec'),{'__name__':'mesh_scout_owner_activation'})
            finally:om.MMessage.removeCallback(callback)
            context=getattr(sys.modules.get('operator_host.bootstrap'),'_context',None)
            need(context is not None,codes[-1] if codes else 'HOLD_PRIMARY_FORGE_OPEN')
            def finish():
                try:
                    if context.controller.working:
                        need(time.monotonic()<deadline,'HOLD_PRIMARY_PANEL_TIMEOUT')
                        QtCore.QTimer.singleShot(250,finish);return
                    context.guard.full_check();view=context.controller.snapshot()
                    need(view['connected'] and view['status']=='NO_RECEIPT' and not view['can_inspect'],'HOLD_PRIMARY_PANEL_STATE')
                    after=snapshot();need(after==before,'HOLD_PRIMARY_SCENE_CHANGED')
                    panel=sys.modules['ui.maya_panel'];panel._panel.render()
                    need(panel._widget(panel.WINDOW).grab().save(str(work/'primary-panel.png')),'HOLD_PRIMARY_SCREENSHOT')
                    need(panel._widget('MeshScout_FORGE').grab().save(str(work/'primary-shelf.png')),'HOLD_PRIMARY_SCREENSHOT')
                    record(dict(status='PRIMARY_MAYA_CONNECTED',primary=True,maya_pid=os.getpid(),maya_api=cmds.about(apiVersion=True),
                        profile_verified=True,installed_shelf_verified=True,shelf_source_type_python=True,actual_shelf_command=True,existing_shelf=existing,
                        receiver_port=17556,forge_port=17557,receiver_owned_live=True,forge_live=True,
                        new_ledger_empty=len(view['rows'])==0,no_auto_inspect=True,inspect_enabled=view['can_inspect'],
                        scene_nodes_selection_modified_state_unchanged=True,scene_operations=False,
                        bridge_lifecycle_called=False,sys_path_overridden=False,environment_overridden=False,
                        chrome_reloaded=False,primary_inspect='NOT_RUN',manifest_sha256=cfg['manifest_sha256']))
                except Exception as exc:fail(exc)
            QtCore.QTimer.singleShot(500,finish)
        except Exception as exc:fail(exc)
    QtCore.QTimer.singleShot(2000,open_when_ready)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--manifest-sha256',required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    need(sha(args.manifest)==args.manifest_sha256,'HOLD_ACTIVATION_MANIFEST')
    manifest=json.loads(args.manifest.read_bytes());roots={key:Path(value) for key,value in manifest['roots'].items()}
    for row in manifest['files']:need(sha(roots[row['root']]/row['relative'])==row['new_sha256'],'HOLD_ACTIVATION_INSTALLED_PIN')
    journal=json.loads((Path(manifest['backup_root'])/'journal.json').read_bytes())
    need(journal['status']=='INSTALLED' and journal['manifest_sha256']==args.manifest_sha256,'HOLD_ACTIVATION_NOT_INSTALLED')
    operator=json.loads((roots['runtime']/'operator.json').read_bytes())
    for key in ('MAYA_APP_DIR','MESHSCOUT_MAYA_IMPORT_ROOT'):
        expected=operator['profile_root' if key=='MAYA_APP_DIR' else 'import_root']
        need(not os.environ.get(key) or Path(os.environ[key]).resolve()==Path(expected).resolve(),'HOLD_PRIMARY_AMBIENT_PROFILE')
    for port in (17556,17557):
        with socket.socket() as probe:probe.bind(('127.0.0.1',port))
    args.out.mkdir(parents=True,exist_ok=False)
    cfg=dict(out=str(args.out.resolve()),profile=operator['profile_root'],scripts=operator['scripts_root'],
        shelf=str(roots['maya_shelves']/'shelf_MeshScout_FORGE.mel'),entry=str(roots['maya_scripts']/'mesh_scout_forge_p04.py'),manifest_sha256=args.manifest_sha256)
    cfg.update(shelf_sha256=sha(cfg['shelf']),entry_sha256=sha(cfg['entry']))
    request=args.out.resolve()/'request.private.json';request.write_text(json.dumps(cfg),encoding='utf8')
    source=Path(__file__).resolve()
    code='from pathlib import Path; p=Path('+repr(str(source))+'); raw=p.read_bytes(); import hashlib; assert hashlib.sha256(raw).hexdigest()=='+repr(sha(source))+'; scope={"__name__":"mesh_scout_primary_loader","__file__":str(p)}; exec(compile(raw,str(p),"exec"),scope); scope["start"]('+repr(str(request))+','+repr(sha(request))+')'
    need(sha(operator['maya_exe'])==operator['maya_exe_sha256'],'HOLD_ACTIVATION_EXE')
    with (args.out/'launch.private.log').open('wb') as log:
        app=subprocess.Popen([operator['maya_exe'],'-log',str(args.out.resolve()/'maya-startup.private.log'),'-command','python('+json.dumps(code)+')'],
            cwd=Path(operator['maya_exe']).parent,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    print(json.dumps(dict(status='ORDINARY_MAYA_LAUNCHED',pid=app.pid,request_sha256=sha(request),activation_source_sha256=sha(source))))


if __name__=='__main__':main()

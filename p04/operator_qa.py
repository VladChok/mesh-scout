"""Native operator-bootstrap QA in one NEW disposable Maya, never primary.

Uses the ordinary operator entry unchanged. Only this QA harness starts a P03
receiver, with a task-local pairing file/profile and owned test-cube import.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import time
import traceback
from uuid import uuid4


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scene_snapshot():
    """Read-only scene fingerprint; no older QA module/sys.path side effects."""
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    import mesh_scout_clean_maya as clean
    data={}
    for node in cmds.ls(long=True):
        uid=cmds.ls(node,uuid=True)[0];kind=cmds.nodeType(node);value=dict(name=node,type=kind)
        if kind=='transform':
            value.update(local=cmds.xform(node,q=True,objectSpace=True,matrix=True),world=cmds.xform(node,q=True,worldSpace=True,matrix=True),parent=cmds.listRelatives(node,parent=True,fullPath=True) or [])
        if kind=='mesh':
            value['mesh']=clean.mesh_snapshot(node);sets,ids=clean._fn(node).getConnectedShaders(0)
            value['assignments']=[om.MFnDependencyNode(sets[i]).name() if i>=0 else None for i in ids]
        if kind in ('standardSurface','phong','lambert'):
            attr='baseColor' if kind=='standardSurface' else 'color'
            value.update(color=cmds.getAttr(node+'.'+attr),inputs=cmds.listConnections(node+'.'+attr,source=True,destination=False,plugs=True) or [])
        if kind=='file':
            path=Path(cmds.getAttr(node+'.fileTextureName'));value.update(path=str(path),sha256=sha(path) if path.is_file() else None,colorSpace=cmds.getAttr(node+'.colorSpace'))
        if kind=='camera':value['focalLength']=cmds.getAttr(node+'.focalLength')
        if kind=='shadingEngine':value['members']=sorted(cmds.sets(node,q=True) or [])
        if kind=='materialInfo':
            value.update(material=cmds.listConnections(node+'.material',source=True,destination=False,plugs=True) or [],shadingGroup=cmds.listConnections(node+'.shadingGroup',source=True,destination=False,plugs=True) or [])
        data[uid]=value
    return data


def prepare(cfg,work,repo):
    from operator_host.config import RUNTIME_FILES,RECEIVER_LF_PINS,SCHEMA
    from operator_host.prepare import render
    # Do not contact or replace an existing receiver/companion.
    for port in (17556,17557):
        with socket.socket() as probe:probe.bind(('127.0.0.1',port))
    scripts=work/'profile/2026/scripts';scripts.mkdir(parents=True)
    runtime=work/'operator-runtime'
    for relative in RUNTIME_FILES:
        target=runtime/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(repo/'p04'/relative,target)
    for name in RECEIVER_LF_PINS:shutil.copyfile(repo/'p09/payload/maya'/name,scripts/name)
    for source in (repo/'p09/candidates/p033-image16/integration/maya').glob('*.py'):shutil.copyfile(source,scripts/source.name)
    for source in (repo/'p09/candidates/p033-degenerate/source').glob('*.py'):shutil.copyfile(source,scripts/source.name)
    pair=work/'local/MeshScout/config/pair.json';pair.parent.mkdir(parents=True)
    pair.write_text(json.dumps(dict(origin='chrome-extension://'+'a'*32,token=uuid4().hex+uuid4().hex)))
    operator=dict(schema=SCHEMA,mode='PRIMARY_PROFILE',profile_root=str(work/'profile'),scripts_root=str(scripts),
        import_root=str(work/'originals'),runtime_root=str(runtime),runtime_code={p:sha(runtime/p) for p in RUNTIME_FILES},
        receiver_code={p:sha(scripts/p) for p in RECEIVER_LF_PINS},receiver_cohort='P03_3_IMAGE16_AND_789e0b',
        pair_path=str(pair),pair_sha256=sha(pair),extension_origin='chrome-extension://'+'a'*32,receiver_port=17556,forge_port=17557,
        release_root=cfg['release'],forge_config=str(work/'host.json'),forge_config_sha256=sha(work/'host.json'),
        output_root=str(work/'forge'),jobs_root=str(work/'forge/jobs'),python=sys.executable,python_sha256=sha(sys.executable),
        maya_exe=str(Path(cfg['mayapy']).with_name('maya.exe')),
        **{key:cfg[key] for key in ['mayapy','mayapy_sha256','maya_exe_sha256','blender','blender_sha256','dependencies']})
    config=work/'operator.json';config.write_text(json.dumps(operator,indent=2))
    for name,raw in render(config,sha(config),runtime,operator['runtime_code']).items():
        (scripts/name).write_bytes(raw)
    return operator


_qa=None
def start(path,pin):
    global _qa
    assert sha(path)==pin
    cfg=json.loads(Path(path).read_bytes())
    assert Path(os.environ['MAYA_APP_DIR'])==Path(cfg['work'])/'profile'
    from PySide6 import QtCore
    _qa=NativeQA(cfg);QtCore.QTimer.singleShot(2500,_qa.setup)


class NativeQA:
    def __init__(self,cfg):
        self.cfg,self.work=cfg,Path(cfg['work']);self.phase='setup';self.panel=None;self.beats=0
        self.deadline=time.monotonic()+180

    def setup(self):
        try:
            from PySide6 import QtCore
            import maya.cmds as cmds
            import maya.OpenMayaUI as mui
            from PySide6 import QtWidgets
            from shiboken6 import wrapInstance
            assert not cmds.about(batch=True) and cmds.about(apiVersion=True)==20260300
            cmds.autoSave(enable=False);cmds.workspace(str(self.work/'workspace'),openWorkspace=True)
            sys.path.insert(0,str(self.work/'profile/2026/scripts'))
            import mesh_scout_maya as bridge
            self.cmds,self.bridge=cmds,bridge
            bridge.start(show_ui=False)  # This newly launched isolated QA only.
            # The tool's hidden parent process may hide this new Maya's main
            # window. Expose only this own QA process for a real visibility test.
            main=wrapInstance(int(mui.MQtUtil.mainWindow()),QtWidgets.QWidget)
            main.showNormal();main.raise_();main.activateWindow()
            self.entry=ShelfActions(cmds,self.work)
            self.phase='shelf-start'
            self.shelf_deadline=time.monotonic()+15
            self.timer=QtCore.QTimer();self.timer.timeout.connect(self.tick);self.timer.start(250)
        except Exception:self.fail()

    def tick(self):
        try:
            self.beats+=1;assert time.monotonic()<self.deadline,'OPERATOR_NATIVE_TIMEOUT'
            if self.phase=='shelf-start':
                if not self.entry.verify_visible():
                    assert time.monotonic()<self.shelf_deadline,'QA_SHELF_LABEL_NOT_VISIBLE_AFTER_NATIVE_IDLE'
                    return
                self.panel=self.entry.show();assert self.panel is not None,'OPERATOR_NATIVE_OPEN_HOLD'
                self.controller=self.panel.controller;self.phase='empty'
                return
            if self.controller.working:return
            state=self.controller.snapshot();self.panel.render()
            if self.phase=='empty':
                assert state['connected'] and state['status']=='NO_RECEIPT' and not state['can_inspect'],state
                self.receiver=self.bridge._STATE['receiver']
                self.writer_before=sys.modules['operator_host.bootstrap']._context.original_writer
                self.import_fixture();self.controller.refresh();self.phase='ready'
            elif self.phase=='ready':
                if state['status']!='READY':return
                assert state['selected']==self.jid and state['can_inspect']
                assert self.cmds.button(self.panel.controls['inspect'],query=True,enable=True)
                assert scene_snapshot()==self.scene
                assert sha(self.work/'originals'/self.jid/'payload.glb')==self.source_pin
                assert sha(self.work/'originals'/self.jid/'receipt.json')==self.receipt_pin
                panel=sys.modules['ui.maya_panel']
                assert panel._widget(panel.WINDOW).grab().save(str(self.work/'operator-ready.png'))
                self.entry.screenshot(self.work/'operator-shelf.png')
                self.entry.disconnect();assert not hasattr(self.receiver,'_p04_companion')
                assert self.receiver.write_receipt==self.writer_before
                warnings=[];warn=self.cmds.warning
                def capture(*args,**kwargs):warnings.extend(map(str,args));return warn(*args,**kwargs)
                self.cmds.warning=capture
                try:self.panel=self.entry.show()
                finally:self.cmds.warning=warn
                assert self.panel is not None,'; '.join(warnings)
                self.controller=self.panel.controller;self.phase='reattached'
            elif self.phase=='reattached':
                assert state['connected'] and state['status']=='NO_RECEIPT' and state['rows']==[]
                self.receiver.write_receipt(self.jid);self.controller.refresh();self.phase='old-callback'
            elif self.phase=='old-callback':
                assert state['status']=='NO_RECEIPT' and not state['can_inspect'] and state['rows']==[]
                self.entry.disconnect();assert self.receiver.write_receipt==self.writer_before
                assert scene_snapshot()==self.scene
                result=dict(schema='mesh-scout-p04-operator-native-qa/v1',status='PASS',isolated=True,primary_modified=False,
                    actual_generated_entry=True,actual_maya_api=self.cmds.about(apiVersion=True),actual_p03_image16_cohort=True,
                    actual_generated_shelf=True,shelf_loaded_via_mel=True,ordinary_entry_imported=False,
                    shelf_button_labels=sorted(self.entry.buttons),forge_shelf_clicks=self.entry.clicked.count('FORGE'),
                    shelf_buttons_visible=True,shelf_style='textOnly',shelf_button_size=[100,32],
                    disconnect_shelf_clicks=self.entry.clicked.count('Disconnect'),
                    shelf_sha256=self.entry.shelf_sha256,entry_sha256=self.entry.entry_sha256,
                    fixed_ports=[17556,17557],new_terminal_ready=True,no_auto_inspect=True,
                    disconnect_restored_writer=True,reattach_dropped_ledger=True,old_callback_not_adopted=True,
                    source_sha256=self.source_pin,receipt_sha256=self.receipt_pin,scene_unchanged_by_operator=True,heartbeats=self.beats,
                    runtime_code=json.loads((self.work/'operator.json').read_bytes())['runtime_code'])
                (self.work/'gui-result.json').write_text(json.dumps(result,indent=2));self.close()
        except Exception:self.fail()

    def import_fixture(self):
        from mesh_scout_receiver import import_options
        jid,sid=str(uuid4()),str(uuid4());source=self.work/'fixture.glb'
        folder=self.receiver.root/jid;folder.mkdir();shutil.copyfile(source,folder/'payload.glb')
        preserved=self.receiver.preserve(jid,folder/'payload.glb',sha(source),'owned-p04-operator-fixture')
        provenance=dict(schema='mesh-scout-review/v1',session_id=sid,engine='webglripper-1.3.2',selected_indices=[0],
            selected_names=['P04OwnedCube'],selected_count=1,triangles=12,texture_count=1)
        options=import_options(dict(kind='glb',maya_mode='raw_preserve',review_provenance=provenance))
        self.receiver.jobs[jid]=dict(job_id=jid,status='queued',warnings=[],asset_name='P04OwnedOperator',payload_sha256=sha(source),**preserved,**options)
        self.bridge._import_maya(jid,self.work/'converted/import.fbx',self.work/'converted/material_manifest.json')
        assert self.receiver.jobs[jid]['raw_status']=='RAW_IMPORTED_WITH_WARNINGS'
        self.scene=scene_snapshot();self.jid=jid
        self.source_pin=sha(self.work/'originals'/jid/'payload.glb');self.receipt_pin=sha(self.work/'originals'/jid/'receipt.json')

    def fail(self):
        (self.work/'gui-error.txt').write_text(traceback.format_exc())
        if hasattr(self,'entry'):
            self.entry.diagnostic(self.work/'shelf-diagnostic.json')
        (self.work/'gui-result.json').write_text(json.dumps(dict(status='HOLD',phase=self.phase,isolated=True)))
        self.close()

    def close(self):
        if hasattr(self,'timer'):self.timer.stop()
        try:
            if hasattr(self,'entry'):self.entry.disconnect()
            if hasattr(self,'bridge'):self.bridge.stop(show_ui=False)
        finally:
            import maya.cmds as cmds
            from PySide6 import QtCore
            QtCore.QTimer.singleShot(100,lambda:cmds.quit(force=True))  # Only this newly launched disposable QA Maya.


class ShelfActions:
    """Exercise the generated shelf as Maya loads it, using actual Qt mouse events.

    This QA adapter replaces only the old entry.show/disconnect test plumbing.
    It never imports/executes the outer entry itself or calls bootstrap methods.
    """
    def __init__(self,cmds,work):
        import maya.mel as mel
        self.cmds,self.work=cmds,work
        self.buttons,self.clicked={},[]
        shelf_file=work/'profile/2026/scripts/shelf_MeshScout_FORGE.mel'
        entry_file=shelf_file.with_name('mesh_scout_forge_p04.py')
        self.shelf_sha256,self.entry_sha256=sha(shelf_file),sha(entry_file)
        assert 'mesh_scout_forge_p04' not in sys.modules,'OUTER_ENTRY_ALREADY_IMPORTED'
        self.top=mel.eval('global string $gShelfTopLevel; $p04ShelfRoot=$gShelfTopLevel;')
        assert not cmds.shelfLayout('MeshScout_FORGE',exists=True),'UNEXPECTED_EXISTING_QA_SHELF'
        self.before=cmds.shelfTabLayout(self.top,query=True,childArray=True) or []
        mel.eval('loadNewShelf '+json.dumps(shelf_file.as_posix())+';')
        assert cmds.shelfLayout('MeshScout_FORGE',exists=True),'GENERATED_SHELF_NOT_CREATED'
        self.shelf='MeshScout_FORGE'
        after=cmds.shelfTabLayout(self.top,query=True,childArray=True) or []
        assert len(after)==len(self.before)+1 and all(item in after for item in self.before),'QA_NEIGHBOR_SHELVES_CHANGED'
        children=cmds.shelfLayout(self.shelf,query=True,childArray=True) or []
        for child in children:
            label=cmds.shelfButton(child,query=True,label=True)
            command=cmds.shelfButton(child,query=True,command=True)
            assert cmds.shelfButton(child,query=True,sourceType=True)=='python'
            assert self.entry_sha256 in command and 'HOLD_OPERATOR_ENTRY_PIN' in command,'UNPINNED_SHELF_ACTION'
            self.buttons[label]=child
        assert set(self.buttons)=={'FORGE','Disconnect'} and len(children)==2,'GENERATED_SHELF_BUTTONS_MISSING'
        cmds.shelfTabLayout(self.top,edit=True,selectTab=self.shelf)
        # Only this new owned QA Maya; make its native shelf visible for the test.
        mel.eval('setShelfVisible 1;')

    def verify_visible(self):
        for child in self.buttons.values():
            if (self.cmds.shelfButton(child,query=True,style=True)!='textOnly'
                    or self.cmds.shelfButton(child,query=True,width=True)!=100
                    or self.cmds.shelfButton(child,query=True,height=True)!=32
                    or not self._widget(child).isVisible()):return False
        return True

    def _widget(self,name):
        import maya.OpenMayaUI as mui
        from PySide6 import QtWidgets
        from shiboken6 import wrapInstance
        pointer=mui.MQtUtil.findControl(name) or mui.MQtUtil.findLayout(name)
        assert pointer,'QA_SHELF_WIDGET_NOT_FOUND'
        return wrapInstance(int(pointer),QtWidgets.QWidget)

    def click(self,label):
        from PySide6 import QtCore,QtTest
        assert self.cmds.shelfButton(self.buttons[label],query=True,enable=True),'QA_SHELF_BUTTON_DISABLED'
        widget=self._widget(self.buttons[label]);assert widget.isEnabled() and widget.isVisible(),'QA_SHELF_BUTTON_NOT_VISIBLE'
        QtTest.QTest.mouseClick(widget,QtCore.Qt.MouseButton.LeftButton)
        self.clicked.append(label)
        assert 'mesh_scout_forge_p04' not in sys.modules,'SHELF_USED_ORDINARY_OUTER_IMPORT'

    def show(self):
        self.click('FORGE')
        panel=sys.modules.get('ui.maya_panel')
        return getattr(panel,'_panel',None) if panel is not None else None

    def disconnect(self):
        self.click('Disconnect')

    def screenshot(self,path):
        from PySide6 import QtCore
        first=self._widget(self.buttons['FORGE']);second=self._widget(self.buttons['Disconnect'])
        parent=first.parentWidget()
        rect=QtCore.QRect(first.mapTo(parent,QtCore.QPoint(0,0)),first.size()).united(QtCore.QRect(second.mapTo(parent,QtCore.QPoint(0,0)),second.size())).adjusted(-2,-2,2,2)
        assert first.isVisible() and second.isVisible() and parent.grab(rect).save(str(path)),'QA_SHELF_SCREENSHOT_FAILED'

    def diagnostic(self,path):
        data={}
        for label,child in self.buttons.items():
            widget=self._widget(child)
            data[label]=dict(style=self.cmds.shelfButton(child,query=True,style=True),
                            width=self.cmds.shelfButton(child,query=True,width=True),height=self.cmds.shelfButton(child,query=True,height=True),
                            visible=widget.isVisible(),qt_width=widget.width(),qt_height=widget.height(),
                            layout_style=self.cmds.shelfLayout(self.shelf,query=True,style=True),
                            doc_tag=self.cmds.shelfLayout(self.shelf,query=True,docTag=True))
            widget.grab().save(str(path.with_name('shelf-debug-'+label+'.png')))
        path.write_text(json.dumps(data,indent=2))

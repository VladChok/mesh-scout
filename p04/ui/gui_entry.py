"""Owned GUI QA entry, invoked only in a newly launched isolated Maya profile."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback
from uuid import uuid4

_qa = None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def start(request_path, request_sha):
    global _qa
    raw = Path(request_path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == request_sha
    cfg = json.loads(raw)
    assert Path(os.environ['MAYA_APP_DIR']).resolve() == Path(cfg['work'])/'profile'
    from PySide6 import QtCore
    _qa = GUIQA(cfg)
    QtCore.QTimer.singleShot(2500, _qa.setup)


class GUIQA:
    def __init__(self, cfg):
        self.cfg, self.work = cfg, Path(cfg['work'])
        self.phase, self.heartbeats = 'starting', 0
        self.controller = self.panel = self.receiver = None
        self.deadline = time.monotonic() + 1050

    def screenshot(self, name, widget):
        from .maya_panel import _widget
        target = _widget(widget)
        assert target is not None and target.grab().save(str(self.work/(name+'.png')))

    def click(self, control):
        from PySide6 import QtCore, QtTest
        from .maya_panel import _widget
        widget = _widget(control)
        assert widget is not None and widget.isEnabled()
        QtTest.QTest.mouseClick(widget, QtCore.Qt.MouseButton.LeftButton)

    def setup(self):
        try:
            from PySide6 import QtCore
            import maya.cmds as cmds
            assert not cmds.about(batch=True) and cmds.about(apiVersion=True) == 20260300
            cmds.autoSave(enable=False)
            cmds.workspace(str(self.work/'workspace'), openWorkspace=True)
            cmds.createNode('transform', name='P04OwnedGUISentinel')
            repo = Path(self.cfg['repo'])
            sys.path[:0] = [str(repo/'p09/payload/maya'),str(repo/'p09/tests')]
            import mesh_scout_maya as bridge
            from mesh_scout_receiver import Receiver
            from .launcher import launch_isolated
            self.cmds, self.bridge = cmds, bridge
            self.receiver = Receiver('chrome-extension://'+'a'*32, 'p04-isolated-'+uuid4().hex, port=0,
                                     import_root=self.work/'originals')
            bridge._STATE['receiver'] = self.receiver
            self.controller, self.panel = launch_isolated(self.receiver,self.work/'ui-host.json',
                                                        sha(self.work/'ui-host.json'),allow_isolated=True)
            self.phase = 'empty'
            self.timer = QtCore.QTimer()
            self.timer.timeout.connect(self.tick)
            self.timer.start(250)
        except Exception:
            self.fail()

    def import_fixture(self):
        from mesh_scout_receiver import import_options
        from real_p096_clean_qa import scene_snapshot
        jid, sid = str(uuid4()), str(uuid4())
        source = self.work/'fixture.glb'
        folder = self.receiver.root/jid; folder.mkdir()
        shutil.copyfile(source,folder/'payload.glb')
        preserved = self.receiver.preserve(jid,folder/'payload.glb',sha(source),'owned-p04-gui-fixture')
        provenance = dict(schema='mesh-scout-review/v1',session_id=sid,engine='webglripper-1.3.2',
                          selected_indices=[0],selected_names=['P04OwnedCube'],selected_count=1,triangles=12,texture_count=1)
        options = import_options(dict(kind='glb',maya_mode='raw_preserve',review_provenance=provenance))
        self.receiver.jobs[jid] = dict(job_id=jid,status='queued',warnings=[],asset_name='P04OwnedGUI',
                                      payload_sha256=sha(source),**preserved,**options)
        self.bridge._import_maya(jid,self.work/'converted/import.fbx',self.work/'converted/material_manifest.json')
        assert self.receiver.jobs[jid]['raw_status'] == 'RAW_IMPORTED_WITH_WARNINGS'
        self.after_import = scene_snapshot()
        self.jid, self.sid = jid, sid
        self.original_sha = sha(self.work/'originals'/jid/'payload.glb')
        self.receipt_sha = sha(self.work/'originals'/jid/'receipt.json')

    def tick(self):
        try:
            from . import maya_panel, launcher
            from real_p096_clean_qa import scene_snapshot
            self.heartbeats += 1
            assert self.cfg.get('demo') or time.monotonic() < self.deadline, 'GUI_QA_TIMEOUT'
            state = self.controller.snapshot()
            if state['working']:
                return
            self.panel.render()
            if self.phase == 'empty':
                assert state['connected'] and state['status']=='NO_RECEIPT' and not state['can_inspect']
                assert not self.cmds.button(self.panel.controls['inspect'],query=True,enable=True)
                self.screenshot('01-empty',maya_panel.WINDOW)
                self.import_fixture()
                self.controller.refresh(); self.phase='ready'
            elif self.phase == 'ready':
                if state['status']!='READY':return
                assert state['selected']==self.jid and state['can_inspect']
                self.screenshot('02-ready',maya_panel.WINDOW)
                (self.work/'gui-ready.json').write_text(json.dumps(dict(status='READY',maya_pid=os.getpid(),
                    window_title='Mesh Scout → FORGE · P04 ISOLATED QA',demo=self.cfg.get('demo',False),
                    fixture_owned=True,source_sha256=self.original_sha)),encoding='utf8')
                if self.cfg.get('demo'):
                    self.phase='demo';return
                self.before_run_beats = self.heartbeats
                self.click(self.panel.controls['inspect'])
                self.phase='running'
            elif self.phase == 'running':
                if state['status']=='RUNNING':
                    assert not state['can_inspect'] and state['can_cancel']
                    self.screenshot('03-running',maya_panel.WINDOW)
                    self.phase='result'
                elif state['status']=='HOLD':raise AssertionError(state.get('reason'))
            elif self.phase == 'result':
                if state['status']=='RUNNING':return
                assert state['status']=='PASS',state.get('reason')
                assert state['can_report'] and not state['can_inspect'] and not state['can_cancel']
                assert self.heartbeats-self.before_run_beats>=3, 'GUI_HEARTBEAT_BLOCKED'
                assert scene_snapshot()==self.after_import
                assert sha(self.work/'originals'/self.jid/'payload.glb')==self.original_sha
                assert sha(self.work/'originals'/self.jid/'receipt.json')==self.receipt_sha
                assert state['result']['summary']['source']==dict(vertices=24,triangles=12,texture_count=1)
                assert 'Вершины: 24' in self.cmds.scrollField(self.panel.controls['summary'],query=True,text=True)
                self.screenshot('04-pass',maya_panel.WINDOW)
                self.click(self.panel.controls['report'])
                self.screenshot('05-report',maya_panel.REPORT)
                # Close/reopen via the real session shelf button; work is retained.
                old_panel=self.panel
                self.cmds.deleteUI(maya_panel.WINDOW)
                assert old_panel.timer is None
                self.click(maya_panel._entry_button)
                self.panel=maya_panel._panel
                self.panel.render()
                assert self.controller.snapshot()['result']['forge_job_id']==state['result']['forge_job_id']
                self.screenshot('06-reopened',maya_panel.WINDOW)
                self.report=dict(schema='mesh-scout-p04-native-gui-qa/v1',status='PASS',maya_api=self.cmds.about(apiVersion=True),
                    source_sha256=self.original_sha,receipt_sha256=self.receipt_sha,forge=state['result'],
                    gui_heartbeats_during_inspect=self.heartbeats-self.before_run_beats,
                    no_receipt_disabled=True,explicit_native_button_clicked=True,report_button_clicked=True,
                    session_entry_reopened_same_job=True,scene_unchanged_by_panel=True,
                    primary_modified=False,persistent_shelf_writes=False)
                (self.work/'gui-result.json').write_text(json.dumps(self.report,indent=2),encoding='utf8')
                self.phase='hold-open'; self.finish_at=time.monotonic()+self.cfg.get('hold_seconds',15)
            elif self.phase=='hold-open' and time.monotonic()>=self.finish_at:
                if self.controller.working:return
                launcher.shutdown()
                assert not self.cmds.toolBar(maya_panel.TOOLBAR,exists=True)
                self.timer.stop()
                self.receiver.server.shutdown();self.receiver.server.server_close()
                self.cmds.quit(force=True)
        except Exception:
            self.fail()

    def fail(self):
        (self.work/'gui-error.txt').write_text(traceback.format_exc(),encoding='utf8')
        (self.work/'gui-result.json').write_text(json.dumps(dict(status='HOLD',phase=self.phase)),encoding='utf8')
        if self.controller and self.controller.companion.active is not None:
            self.controller.companion.active['cancel'].set()
        if hasattr(self,'timer'):self.timer.stop()
        # The driver bounds this newly spawned Maya tree; no existing app is targeted.
        from PySide6 import QtCore
        QtCore.QTimer.singleShot(500,self.close_failed)

    def close_failed(self):
        from PySide6 import QtCore
        if self.controller and (self.controller.working or self.controller.companion.active is not None):
            QtCore.QTimer.singleShot(500,self.close_failed);return
        try:
            from .launcher import shutdown
            shutdown()
            if self.receiver:
                self.receiver.server.shutdown();self.receiver.server.server_close()
        finally:
            import maya.cmds as cmds
            cmds.quit(force=True)

"""Explicit working-profile attachment to an existing, verified P03 receiver.

No Bridge start, scene operation, token rotation, old receipt adoption or fallback.
"""
import hmac
import types
import os
from pathlib import Path
import sys
import threading

from adapter import attach, local, read_file, require, strict_json, digest, WIRE
from runner import PinnedForge
from ui.controller import Controller
from . import config as policy

_context = None
TITLE = 'Mesh Scout → FORGE · Рабочий профиль'


def require_idle(state,receiver):
    require(state.get('busy') is None and state.get('pending_receiver') is None
            and not receiver.uploads and receiver.queue.empty() and state['ready'].empty()
            and all(job.get('status') in ('done','error','cancelled') for job in receiver.jobs.values()),'HOLD_OPERATOR_RECEIVER_BUSY')


def maya_facts():
    require(threading.current_thread() is threading.main_thread(), 'HOLD_OPERATOR_MAIN_THREAD')
    import maya.cmds as cmds
    import ctypes
    from ctypes import wintypes
    require(os.name == 'nt' and not cmds.about(batch=True) and cmds.about(apiVersion=True) == 20260300, 'HOLD_OPERATOR_MAYA')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetModuleFileNameW.argtypes=[wintypes.HMODULE,wintypes.LPWSTR,wintypes.DWORD]
    kernel.GetModuleFileNameW.restype=wintypes.DWORD
    text=ctypes.create_unicode_buffer(32768)
    require(0<kernel.GetModuleFileNameW(None,text,len(text))<len(text),'HOLD_OPERATOR_MAYA')
    return dict(profile=local(cmds.internalVar(userAppDir=True)),scripts=local(cmds.internalVar(userScriptDir=True)),exe=local(text.value))


def verified_helper(cfg):
    name='mesh_scout_recovery';path=Path(cfg['scripts_root'])/(name+'.py')
    raw=read_file(path,4*1024*1024)
    require(digest(raw)==cfg['receiver_code'][path.name]
            and digest(raw.replace(b'\r\n',b'\n'))==policy.RECEIVER_COHORTS[cfg['receiver_cohort']][path.name],'HOLD_OPERATOR_P03_PIN')
    module=sys.modules.get(name)
    if module is None:
        module=types.ModuleType(name);module.__file__=str(path)
        sys.modules[name]=module
        try:exec(compile(raw,str(path),'exec',dont_inherit=True,optimize=0),module.__dict__)
        except BaseException:
            if sys.modules.get(name) is module:del sys.modules[name]
            raise
    require(local(module.__file__)==path,'HOLD_OPERATOR_P03_MODULE')
    policy.verify_module_code(module,raw,path,name)
    return module


class LiveGuard:
    def __init__(self,cfg,bridge,receiver,helper):
        self.cfg,self.bridge,self.receiver,self.helper=cfg,bridge,receiver,helper
        self.generation=bridge._STATE.get('generation')
        self.instance=receiver.recovery_instance
        self.origin,self.token=receiver.origin,receiver.token
        self.socket=receiver.server.socket
        self.fileno=self.socket.fileno()
        self.writer=receiver.write_receipt
        self.observer=None

    def check(self):
        state=self.bridge._STATE;rec=self.receiver
        require(state.get('receiver') is rec and state.get('generation')==self.generation
                and rec.recovery_instance==self.instance and state.get('pending_receiver') is None,
                'HOLD_OPERATOR_RECEIVER_RESTARTED')
        require(state.get('enabled') is True and state.get('timer') is not None
                and callable(state.get('timer_callback')) and rec.thread.is_alive()
                and rec.server.socket is self.socket and self.socket.fileno()==self.fileno and self.fileno>=0
                and rec.server.server_port==17556 and self.socket.getsockname()[:2]==('127.0.0.1',17556),
                'HOLD_OPERATOR_RECEIVER_UNAVAILABLE')
        require(local(rec.import_root)==Path(self.cfg['import_root'])
                and local(self.bridge.PAIR)==Path(self.cfg['pair_path'])
                and rec.origin==self.cfg['extension_origin']==self.origin
                and hmac.compare_digest(rec.token,self.token), 'HOLD_OPERATOR_RECEIVER_IDENTITY')
        current=rec.write_receipt
        require(current is self.observer if self.observer is not None else current==self.writer,'HOLD_OPERATOR_WRITER_CHANGED')
        raw=read_file(self.cfg['pair_path'],4096)
        require(digest(raw)==self.cfg['pair_sha256'],'HOLD_OPERATOR_PAIR_PIN')
        pair=strict_json(raw)
        require(pair.get('origin')==self.origin and hmac.compare_digest(pair.get('token',''),self.token),'HOLD_OPERATOR_PAIR')
        return True

    def full_check(self):
        self.check()
        policy.verify_files(self.cfg)
        policy.verify_loaded_runtime(self.cfg)
        require(verified_helper(self.cfg) is self.helper,'HOLD_OPERATOR_HELPER_REPLACED')
        self.helper._verify_loaded_code(self.bridge._STATE,self.receiver)
        return True

    def live(self):
        try:return self.check()
        except Exception:return False


def validate_existing(cfg,facts):
    require(facts['profile']==Path(cfg['profile_root']) and facts['scripts']==Path(cfg['scripts_root'])
            and facts['exe']==Path(cfg['maya_exe']),'HOLD_OPERATOR_PROFILE')
    if os.environ.get('MAYA_APP_DIR'):
        require(local(os.environ['MAYA_APP_DIR'])==facts['profile'],'HOLD_OPERATOR_PROFILE')
    bridge=sys.modules.get('mesh_scout_maya');receiver_module=sys.modules.get('mesh_scout_receiver')
    require(bridge is not None and receiver_module is not None,'HOLD_OPERATOR_START_EXISTING_RECEIVER')
    require(local(bridge.__file__)==Path(cfg['scripts_root'])/'mesh_scout_maya.py'
            and local(receiver_module.__file__)==Path(cfg['scripts_root'])/'mesh_scout_receiver.py','HOLD_OPERATOR_P03_MODULE')
    state=bridge._STATE;receiver=state.get('receiver')
    require(receiver is not None and type(receiver) is receiver_module.Receiver,'HOLD_OPERATOR_START_EXISTING_RECEIVER')
    require(getattr(receiver.write_receipt,'__func__',None) is receiver_module.Receiver.write_receipt
            and getattr(receiver.write_receipt,'__self__',None) is receiver,'HOLD_OPERATOR_WRITER_CHANGED')
    helper=verified_helper(cfg)
    helper._verify_loaded_code(state,receiver)
    helper._listener_owner(17556)  # Existing live listener must belong to this exact Maya PID.
    with receiver.lock:
        require_idle(state,receiver)
    guard=LiveGuard(cfg,bridge,receiver,helper);guard.check()
    return guard


class Context:
    def __init__(self,cfg,guard,runner):
        self.cfg,self.guard=cfg,guard
        rec=guard.receiver
        with rec.lock:
            guard.check();require_idle(guard.bridge._STATE,rec)
            # Every preactivation job is permanently excluded, even if someone
            # calls write_receipt(old_id) again after this observer is installed.
            self.previous_ids=frozenset(rec.jobs)
            self.original_writer=rec.write_receipt
            def guarded_runner(binding,cancel):
                guard.full_check()
                proof=runner(binding,cancel)
                guard.full_check()
                return proof
            self.service=attach(rec,guarded_runner,port=17557)  # Occupied means HOLD; never choose another port.
            self.companion=self.service.companion
            self.inner_writer=rec.write_receipt
            def write_receipt(jid):
                if jid in self.previous_ids or not guard.live():
                    self.original_writer(jid)
                else:
                    self.inner_writer(jid)
            self.writer=write_receipt
            rec.write_receipt=self.writer
            guard.observer=self.writer
        self.original_handle=self.companion.handle
        def handle(operation,request):
            active=self.companion.active
            active_request=active is not None and isinstance(request,dict) and all(request.get(k)==active['binding'][k] for k in WIRE)
            if not (active_request and operation in ('cancel','status')):
                guard.check()
            return self.original_handle(operation,request)
        self.handle=handle;self.companion.handle=self.handle
        self.controller=Controller(self.companion,receiver_live=guard.live)
        self.closed=False

    def show(self):
        self.guard.check()
        from ui.maya_panel import show
        return show(self.controller,title=TITLE,context_label='Рабочий профиль',connection_label='Локальный приёмник')

    def close(self):
        with self.controller.lock:
            require(not self.controller.working and self.companion.active is None,'HOLD_UI_BUSY')
            rec=self.guard.receiver
            if rec.write_receipt is self.writer:rec.write_receipt=self.inner_writer
            self.service.close()
            self.controller.close()
            if self.companion.handle is self.handle:self.companion.handle=self.original_handle
            from ui.maya_panel import close_all
            close_all()
            self.closed=True

    def abort_setup(self):
        # Only bootstrap-created passive refresh may be pending. Never auto-cancel
        # an inspect operation to make a failed GUI attachment look successful.
        with self.controller.lock:
            require(self.companion.active is None,'HOLD_UI_BUSY')
            self.controller.closed=True
            rec=self.guard.receiver
            if rec.write_receipt is self.writer:rec.write_receipt=self.inner_writer
            self.service.close()
            if self.companion.handle is self.handle:self.companion.handle=self.original_handle
            from ui.maya_panel import close_all
            close_all();self.closed=True


def open_panel(config_path,config_sha256):
    global _context
    try:
        cfg=policy.load(config_path,config_sha256)
        if _context is not None:
            require(_context.cfg==cfg and not _context.closed,'HOLD_OPERATOR_ALREADY_CONNECTED')
            _context.guard.full_check()
            return _context.show()
        policy.verify_files(cfg);policy.verify_loaded_runtime(cfg)
        guard=validate_existing(cfg,maya_facts())
        runner=PinnedForge(release_root=cfg['release_root'],import_root=cfg['import_root'],config=cfg['forge_config'],
                           config_sha256=cfg['forge_config_sha256'],python=cfg['python'],python_sha256=cfg['python_sha256'],qa_output=cfg['output_root'])
        context=Context(cfg,guard,runner)
        try:panel=context.show()
        except BaseException:
            context.abort_setup()
            raise
        _context=context
        return panel
    except (ValueError,OSError,KeyError,TypeError) as exc:
        code=str(exc)
        text='Запусти обычный приёмник Mesh Scout, затем открой FORGE до нового импорта.' if code=='HOLD_OPERATOR_START_EXISTING_RECEIVER' else 'HOLD · Подключение FORGE не подтверждено: '+(code if code.startswith('HOLD_') else 'HOLD_OPERATOR_UNCONFIRMED')
        import maya.cmds as cmds
        cmds.warning(text)
        return None


def disconnect():
    global _context
    if _context is not None:
        _context.close();_context=None

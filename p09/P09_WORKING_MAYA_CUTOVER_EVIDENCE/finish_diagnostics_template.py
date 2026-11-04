"""Detach only this session's diagnostic observer. Never stop/reload Mesh Scout."""
import ctypes,hashlib,json,os,sys,time
from ctypes import wintypes
from pathlib import Path
BASE=Path(__FINISH_WORKSPACE__);ROOT=BASE/'work/p097b'
cfg=json.loads((ROOT/'private/controller-config.json').read_text('utf-8'))
assert cfg['phase']=='new' and os.getpid()==cfg['pid']==116340,'Wrong primary process; stop'
k=ctypes.WinDLL('kernel32',use_last_error=True);k.GetCurrentProcess.restype=wintypes.HANDLE;k.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
ft=[wintypes.FILETIME() for _ in range(4)];assert k.GetProcessTimes(k.GetCurrentProcess(),*[ctypes.byref(x) for x in ft])
created=((ft[0].dwHighDateTime<<32)|ft[0].dwLowDateTime)/10000000-11644473600;assert abs(created-cfg['created_unix'])<.01
bridge=sys.modules.get('mesh_scout_maya');assert bridge is not None and Path(bridge.__file__).resolve().parent==Path(cfg['user_scripts']).resolve()
assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest()==cfg['candidate_shas']['mesh_scout_maya.py']
state=bridge._STATE;receiver=state['receiver'];timer_handle=state['timer'];assert receiver is not None and timer_handle is not None
assert not state['busy'] and state['ready'].empty() and receiver.queue.empty()
name='meshscout_primary_cutover_controller';observer=sys.modules.get(name);assert observer is not None,'Observer not active; no need to execute again'
observer.timer.stop();observer.timer.timeout.disconnect();observer.timer.deleteLater();del sys.modules[name]
assert state['receiver'] is receiver and state['timer']==timer_handle and receiver.thread.is_alive()
first=state['ticks']
result={'pid':os.getpid(),'at':time.time(),'diagnostic_observer_stopped':True,'diagnostic_module_removed':name not in sys.modules,
    'bridge_receiver_unchanged':True,'bridge_timer_handle_unchanged':True,'bridge_thread_alive':True,'ticks_before':first,
    'bridge_lifecycle_calls':0,'scene_modified_or_saved_by_cleanup':False}
(ROOT/'diagnostics-detached.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
from PySide6 import QtCore
def _finish_p097b_tick_check():
    later={**result,'at':time.time(),'ticks_after':state['ticks'],'ticks_increased_after_detach':state['ticks']>first,
        'receiver_still_same':state['receiver'] is receiver,'timer_still_same':state['timer']==timer_handle,'thread_alive':receiver.thread.is_alive()}
    (ROOT/'diagnostics-detached-confirmed.json').write_text(json.dumps(later,indent=2),encoding='utf-8')
QtCore.QTimer.singleShot(1500,_finish_p097b_tick_check)
print('P097B_DIAGNOSTICS_DETACHED',json.dumps({'pid':os.getpid(),'diagnostic_observer_stopped':True,'Bridge_keeps_running':True}))

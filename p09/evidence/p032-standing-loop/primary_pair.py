"""ONE owner-authorized capture-first read-only pair in the pinned primary Maya.
No Bridge lifecycle, scene writes, HTTP, signing, idle pumping, sleep or MTimer.
The only scheduled work is this probe's own single-shot Qt timer, at most twice.
"""
from pathlib import Path
import ctypes,hashlib,json,math,os,sys,threading,time

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'private/primary-pair'
AUTHORITY=6686170955
EXPECTED_PINS={
 'mesh_scout_maya.py':'300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c',
 'mesh_scout_receiver.py':'1b9be5f3ba9490ed54bd5b670e4e53967bdce4293b79c1c93b1a558e5064cbda',
 'mesh_scout_recovery.py':'200c1858a62f205c519ea3f11f56cc7dce860e952ff23e727526cae2e87c5809'}
KNOWN_CODES={'PROCESS_IDENTITY_UNAVAILABLE','CRITICAL_IDENTITY_HOLD','MODULE_UNLOADED','MODULE_ROOT_CHANGED','SOURCE_PIN_CHANGED','PROCESS_CREATION_CHANGED','LISTENER_OWNER_CHANGED','WRONG_PROCESS_HOLD','NOT_MAIN_THREAD','WRONG_LOCAL_PROFILE','WRONG_USER_PROFILE','WRONG_APP_PROFILE','WRONG_MAYA_API','BRIDGE_NOT_ALREADY_LOADED','WRONG_LOADED_BRIDGE_ROOT','WRONG_LOADED_MODULE_ROOT','UNSAVED_SCENE_HOLD','MACHINE_RUNTIME_SOURCE_HOLD','LISTENER_OWNER_HOLD','TCP_OWNER_PROBE_HOLD','PROCESS_TIME_HOLD','EXISTING_QT_APPLICATION_REQUIRED'}

def _error(e):
    code=e.args[0] if len(e.args)==1 and isinstance(e.args[0],str) else None
    return {'exception_type':type(e).__name__,'reason_code':code if code in KNOWN_CODES else 'UNCLASSIFIED_EXCEPTION_NO_MESSAGE_EXPORTED'}

def _created():
    class FT(ctypes.Structure):_fields_=[('lo',ctypes.c_uint32),('hi',ctypes.c_uint32)]
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.GetCurrentProcess.restype=ctypes.c_void_p
    k.GetProcessTimes.argtypes=[ctypes.c_void_p]+[ctypes.POINTER(FT)]*4
    values=[FT() for _ in range(4)]
    if not k.GetProcessTimes(k.GetCurrentProcess(),*[ctypes.byref(x) for x in values]):raise RuntimeError('PROCESS_IDENTITY_UNAVAILABLE')
    return str((values[0].hi<<32)|values[0].lo)

def _persist(name,value):
    before=time.monotonic()
    with (OUT/name).open('x',encoding='utf8') as f:
        json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())
    return {'file':name,'start_monotonic':before,'end_monotonic':time.monotonic(),'fsync':True}

def _safe_event(value):
    if value is None:return None
    if not isinstance(value,dict):return {'unexpected_type':type(value).__name__}
    return {k:(v[:160] if isinstance(v,str) else v) for k,v in value.items() if k in ('phase','at','exception','errno','winerror') and (v is None or isinstance(v,(str,int,float,bool)))}

def _raw_number(value):
    if isinstance(value,(int,float)) and not isinstance(value,bool):
        return value if math.isfinite(value) else {'nonfinite':str(value)}
    return value[:160] if isinstance(value,str) else None

def _scene():
    return {'named':bool(cmds.file(q=True,sceneName=True)),
            'modified':bool(cmds.file(q=True,modified=True)),
            'meshes':len(cmds.ls(type='mesh') or []),
            'references':len(cmds.file(q=True,reference=True) or [])}

def _capture(index,entry):
    # Raw state is read BEFORE disk hashing, compilation, or any predicate.
    observed=time.monotonic();state=bridge._STATE
    ticks=state.get('ticks');last=state.get('last_tick_at')
    callback=state.get('timer_callback');rec=state.get('receiver')
    age=observed-last if isinstance(last,(int,float)) and not isinstance(last,bool) and math.isfinite(last) else None
    value={'sample_id':index,'monotonic_time':observed,'wall_time':time.time(),
      'scheduled_monotonic':scheduled[index],'requested_delay_seconds':0.0 if index==0 else 1.5,
      'callback_entry_monotonic':entry,'tick_count':_raw_number(ticks),'tick_raw_type':type(ticks).__name__,'last_tick_at':_raw_number(last),'last_tick_raw_type':type(last).__name__,'last_tick_age':age,
      'generation':state.get('generation'),'timer_enabled':state.get('enabled'),
      'callback_state':{'stored_handle_present':state.get('timer') is not None,'stored_callback_present':callback is not None,'callable':callable(callback),'code_name':getattr(getattr(callback,'__code__',None),'co_name',None),'registration_proven_by_handle':False},
      'main_thread_state':{'is_main_thread':threading.current_thread() is threading.main_thread(),'inside_probe_Qt_callback':True,'idle_queue_state':'NOT_INSTRUMENTED'},
      'last_error':_safe_event(state.get('last_error')),'events':[_safe_event(v) for v in list(state.get('events') or [])[-32:]],
      'receiver_present':rec is not None,'receiver_same_as_bootstrap':rec is initial_receiver,
      'busy':state.get('busy') is not None,'pending_receiver':state.get('pending_receiver') is not None,
      'source_identity':{n:{'loaded':sys.modules.get(n[:-3]) is not None,'loaded_path':getattr(sys.modules.get(n[:-3]),'__file__',None)} for n in EXPECTED_PINS},
      'previous_callback_exit_monotonic':exit_marks.get(index-1),
      'previous_raw_persist':io_records.get(index-1)}
    # Keep unknowns; do not block on another thread's Receiver lock.
    value.update(receiver_lock_acquired=False,queue=None,ready=None,uploads=None,active_jobs=None,http_thread_alive=None,server_port=None)
    if rec is not None:
        value['http_thread_alive']=bool(getattr(rec,'thread',None) and rec.thread.is_alive())
        value['server_port']=getattr(getattr(rec,'server',None),'server_port',None)
        acquired=rec.lock.acquire(False);value['receiver_lock_acquired']=acquired
        if acquired:
            try:
                value.update(queue=rec.queue.qsize(),ready=state['ready'].qsize(),uploads=len(rec.uploads),active_jobs=sum(j.get('status') not in ('done','error','cancelled') for j in rec.jobs.values()))
            finally:rec.lock.release()
    try:
        d=bridge.diagnostics()
        value['diagnostics']={k:d.get(k) for k in ('ticks','last_tick_age','generation','timer_callback_owned','dispatch_enabled','timer_handle_present','http_thread_alive','cleanup_pending')}
        value['diagnostics_error']=None
    except Exception as e:value['diagnostics_error']=type(e).__name__
    try:value['scene']=_scene()
    except Exception as e:value.update(scene=None,scene_read_error=type(e).__name__)
    value['capture_end_monotonic']=time.monotonic()
    return value

def _stop_own_timer():
    timer.stop()
    try:timer.timeout.disconnect(_on_timeout)
    except (RuntimeError,TypeError):pass
    timer.deleteLater()

def _verify_after_capture():
    # Both raw files exist before this function can run, even if sample0 is stale.
    assert (OUT/'sample-0.raw.private.json').is_file() and (OUT/'sample-1.raw.private.json').is_file()
    start=time.monotonic();checks={};reason=[]
    for value in samples:
        index=value['sample_id'];age=value['last_tick_age']
        fresh=isinstance(age,(int,float)) and math.isfinite(age) and 0<=age<2
        ready=(value['timer_enabled'] is True and value['callback_state']['stored_handle_present'] and value['callback_state']['callable'] and value['main_thread_state']['is_main_thread'] and value['receiver_same_as_bootstrap'] and value['http_thread_alive'] is True and value['server_port']==17556 and value['receiver_lock_acquired'] is True and not value['busy'] and not value['pending_receiver'] and all(value[k]==0 for k in ('queue','ready','uploads','active_jobs')))
        checks[str(index)]={'fresh_under_2_seconds':fresh,'resource_fields_ready':ready,'scene_unmodified':value.get('scene') is not None and value['scene']['modified'] is False}
        if not fresh:reason.append('TIMER_NOT_RECENT_SAMPLE_'+str(index))
        if not ready:reason.append('RESOURCE_READINESS_SAMPLE_'+str(index))
        if not checks[str(index)]['scene_unmodified']:reason.append('SCENE_MODIFIED_OR_UNKNOWN_SAMPLE_'+str(index))
        if value.get('diagnostics_error') is not None:reason.append('DIAGNOSTICS_FAILED_SAMPLE_'+str(index))
        if value.get('last_error') is not None:reason.append('LAST_ERROR_RECORDED_SAMPLE_'+str(index))
    generation_stable=(all(type(v['generation']) is int and v['generation']>=0 for v in samples) and samples[0]['generation']==samples[1]['generation'])
    if not generation_stable:reason.append('GENERATION_CHANGED_OR_UNKNOWN')
    prior_events={json.dumps(v,sort_keys=True) for v in samples[0]['events']}
    new_error_events=[v for v in samples[1]['events'] if isinstance(v,dict) and v.get('exception') is not None and json.dumps(v,sort_keys=True) not in prior_events]
    if new_error_events:reason.append('NEW_ERROR_EVENTS_BETWEEN_SAMPLES')
    advancing=(all(type(v['tick_count']) is int and v['tick_count']>=0 for v in samples) and samples[1]['tick_count']>samples[0]['tick_count'])
    if not advancing:reason.append('TIMER_ADVANCEMENT_NOT_PROVEN')
    if not (scene_before==samples[0].get('scene')==samples[1].get('scene')):reason.append('SCENE_AGGREGATE_CHANGED_OR_UNKNOWN')
    guard_begin=time.monotonic();guard={'status':'NOT_RUN'}
    try:
        actual={}
        for name,pin in cfg['pins'].items():
            mod=sys.modules.get(name[:-3]);assert mod is not None,'MODULE_UNLOADED'
            path=Path(mod.__file__).resolve();assert path.parent==Path(cfg['user_scripts']).resolve(),'MODULE_ROOT_CHANGED'
            actual[name]=hashlib.sha256(path.read_bytes()).hexdigest();assert actual[name]==pin,'SOURCE_PIN_CHANGED'
        recovery=sys.modules['mesh_scout_recovery']
        recovery._verify_loaded_code(bridge._STATE,initial_receiver)
        assert recovery._process_created()==cfg['process_created_filetime'],'PROCESS_CREATION_CHANGED'
        assert recovery._listener_owner(17556)==os.getpid(),'LISTENER_OWNER_CHANGED'
        guard={'status':'PASS','source_pins':actual,'code_linetable_physical_source':True,'listener17556_owner_PID':os.getpid()}
    except Exception as e:
        guard={'status':'HOLD',**_error(e)};reason.append('SOURCE_OR_RUNTIME_GUARD_HOLD')
    guard_end=time.monotonic()
    return {'status':'PASS_TWO_POINT_READONLY' if not reason else 'HOLD_TWO_POINT_READONLY','hold_reasons':reason,'checks':checks,'timer_advanced':advancing,'generation_stable':generation_stable,'new_error_events':new_error_events,'raw_capture_before_verification':True,'verification_start_monotonic':start,'guard_start_monotonic':guard_begin,'guard_end_monotonic':guard_end,'guard_duration_seconds':guard_end-guard_begin,'guard':guard,'signatures_HTTP_archive_Send_Bridge_lifecycle_scene_writes':0}

def _on_timeout():
    global next_index
    index=next_index;entry=time.monotonic()
    try:
        # Critical identity gates only; no resource/freshness assertion before save.
        if os.getpid()!=cfg['pid'] or threading.current_thread() is not threading.main_thread():raise RuntimeError('CRITICAL_IDENTITY_HOLD')
        value=_capture(index,entry)
        io_records[index]=_persist('sample-'+str(index)+'.raw.private.json',value)
        samples.append(value)
        if index==0:
            next_index=1;scheduled[1]=time.monotonic();timer.start(1500)
            exit_marks[0]=time.monotonic() # Last work before return; raw1 persists this.
            return
        _stop_own_timer()
        verdict=_verify_after_capture()
        verdict.update(pid=os.getpid(),process_created_filetime=cfg['process_created_filetime'],authority=AUTHORITY,probe_SHA256=probe_sha,config_SHA256=config_sha,io_records=io_records,callback0_exit_monotonic=exit_marks[0],callback1_entry_monotonic=entry,callback1_exit_mark_monotonic=time.monotonic(),completion_write_follows_exit_mark=True,new_diagnostic_timers_remaining=0,no_automatic_retry=True)
        _persist('result.private.json',verdict)
        print('P032_TIMER_READONLY_PAIR '+json.dumps({'status':verdict['status'],'hold_reasons':verdict['hold_reasons'],'ticks':[v['tick_count'] for v in samples],'ages':[v['last_tick_age'] for v in samples],'observer_stopped':True}))
    except Exception as e:
        _stop_own_timer()
        _persist('stopped-on-error.private.json',{'pid':os.getpid(),'sample_id':index,**_error(e),'raw_samples_completed':len(samples),'io_records':io_records,'scheduled_monotonic':scheduled,'callback_exit_marks':exit_marks,'probe_SHA256':probe_sha,'config_SHA256':config_sha,'new_diagnostic_timers_remaining':0,'automatic_retry':False,'callback_exit_mark_monotonic':time.monotonic(),'completion_write_follows_exit_mark':True})
        print('P032_TIMER_READONLY_PAIR HOLD_CAPTURE_ERROR; no retry')

# Bootstrap is single-use. It never starts/imports Mesh Scout modules.
cfg=json.loads((OUT/'config.private.json').read_text('utf8'))
probe_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
config_sha=hashlib.sha256((OUT/'config.private.json').read_bytes()).hexdigest()
assert cfg['probe_SHA256']==probe_sha,'PROBE_SOURCE_CHANGED_HOLD'
assert cfg['authority']==AUTHORITY and cfg['pins']==EXPECTED_PINS,'WRONG_AUTHORITY_OR_PINS'
assert cfg['pid']==116564 and cfg['process_created_filetime']=='134384430084648976','UNAPPROVED_PROCESS_CONFIG'
assert cfg['expected_maya_api']==20260300,'WRONG_API_CONFIG'
_persist('attempt-started.private.json',{'authority':AUTHORITY,'pid':os.getpid(),'monotonic_time':time.monotonic(),'probe_SHA256':probe_sha,'config_SHA256':config_sha})
timer=None
try:
    assert os.getpid()==cfg['pid'] and _created()==cfg['process_created_filetime'],'WRONG_PROCESS_HOLD'
    assert threading.current_thread() is threading.main_thread(),'NOT_MAIN_THREAD'
    assert Path(os.environ['LOCALAPPDATA']).resolve()==Path(cfg['local_appdata']).resolve(),'WRONG_LOCAL_PROFILE'
    import maya.cmds as cmds
    assert Path(cmds.internalVar(userScriptDir=True)).resolve()==Path(cfg['user_scripts']).resolve(),'WRONG_USER_PROFILE'
    assert Path(cmds.internalVar(userAppDir=True)).resolve()==Path(cfg['user_app_dir']).resolve(),'WRONG_APP_PROFILE'
    assert cmds.about(apiVersion=True)==cfg['expected_maya_api'],'WRONG_MAYA_API'
    bridge=sys.modules.get('mesh_scout_maya');assert bridge is not None,'BRIDGE_NOT_ALREADY_LOADED'
    assert Path(bridge.__file__).resolve().parent==Path(cfg['user_scripts']).resolve(),'WRONG_LOADED_BRIDGE_ROOT'
    for name in EXPECTED_PINS:
        mod=sys.modules.get(name[:-3]);assert mod is not None,'MODULE_UNLOADED'
        assert Path(mod.__file__).resolve().parent==Path(cfg['user_scripts']).resolve(),'WRONG_LOADED_MODULE_ROOT'
    scene_before=_scene();_persist('scene-before.private.json',scene_before)
    assert scene_before['modified'] is False,'UNSAVED_SCENE_HOLD'
    initial_receiver=bridge._STATE.get('receiver')
    from PySide6 import QtCore
    samples=[];io_records={};exit_marks={};next_index=0;scheduled={0:time.monotonic()}
    app=QtCore.QCoreApplication.instance();assert app is not None,'EXISTING_QT_APPLICATION_REQUIRED'
    timer=QtCore.QTimer(app);timer.setSingleShot(True);timer.timeout.connect(_on_timeout);timer.start(0)
    print('P032_TIMER_READONLY_PAIR ARMED_ONCE; two points; no scene/Bridge actions')
except Exception as e:
    if timer is not None:_stop_own_timer()
    _persist('bootstrap-hold.private.json',{'pid':os.getpid(),**_error(e),'new_diagnostic_timers_remaining':0,'automatic_retry':False})
    raise

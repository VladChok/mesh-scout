"""One closed recovery idle witness, collected only by the existing Maya main-thread tick.
No scene, filesystem-write, pairing, lifecycle, expiry, upload or arbitrary-script action.
A signed snapshot is not a Receiver lease; the owner must exclude other clients/restarts.
"""
import ctypes,hashlib,hmac,json,os,re,socket,sys,threading,time,types,uuid
from pathlib import Path
TARGET='fc90f416-1e6f-4eb9-a528-48b7774ccc6f'
PAYLOAD='c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911'
ROW='9554f71e5dc9af39acaceee14c83767ec78d159511b7c33561e7c03e98baf645'
DB='bed0b826278f80fb9399000cc7538514461546eeb8eda8d1f27360485bcae9de'
BACKUP='4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b'
PINS=('mesh_scout_maya.py','mesh_scout_receiver.py','mesh_scout_recovery.py')
FIELDS={'format','requestId','nonce','attemptId','operation','phase','sessionId','payloadSHA','rowSHA','dbSHA','backupSHA','preparedDBSHA','originalControlSHA','candidateSHA','currentStatusSHA','statusOwnProperty','receiverPins','created','expires'}
def validate_challenge(c,now=None):
    if isinstance(c,dict) and c.get('format') in ('mesh-scout-review-retirement-idle-challenge/v1','mesh-scout-review-retirement-idle-challenge/v2','mesh-scout-review-retirement-idle-challenge/v3'):return validate_retirement_challenge(c,now)
    now=int(time.time()*1000) if now is None else now
    if not isinstance(c,dict) or set(c)!=FIELDS or c['format']!='mesh-scout-machine-idle-challenge/v1':raise ValueError('MACHINE_CHALLENGE_HOLD')
    for name in ('requestId','nonce','attemptId','operation'):
        if not isinstance(c[name],str) or str(uuid.UUID(c[name]))!=c[name]:raise ValueError('MACHINE_CHALLENGE_HOLD')
    if c['phase'] not in ('initial','final') or c['sessionId']!=TARGET or c['payloadSHA']!=PAYLOAD or c['rowSHA']!=ROW or c['dbSHA']!=DB or c['backupSHA']!=BACKUP or type(c['statusOwnProperty']) is not bool:raise ValueError('MACHINE_CHALLENGE_HOLD')
    for name in ('preparedDBSHA','originalControlSHA','candidateSHA','currentStatusSHA'):
        if not isinstance(c[name],str) or not re.fullmatch('[a-f0-9]{64}',c[name]):raise ValueError('MACHINE_CHALLENGE_HOLD')
    if not isinstance(c['receiverPins'],dict) or set(c['receiverPins'])!=set(PINS) or any(not isinstance(v,str) or not re.fullmatch('[a-f0-9]{64}',v) for v in c['receiverPins'].values()):raise ValueError('MACHINE_SOURCE_PIN_HOLD')
    if type(c['created']) is not int or type(c['expires']) is not int or not 0<=c['created']<=9007199254740991 or c['expires']-c['created']!=15000 or not c['created']<=now<=c['expires']:raise ValueError('MACHINE_WITNESS_EXPIRED_HOLD')
    return c
# Separate capability: preserve an unknown Review in place, never certify its outcome.
RETIREMENT_TARGET='1b1555f2-95d5-4916-b56f-f2b1f83145bd'
RETIREMENT_JOB='f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235'
def validate_retirement_challenge(c,now=None):
    now=int(time.time()*1000) if now is None else now
    if not isinstance(c,dict) or set(c)!=FIELDS|{'jobId'} or c['format'] not in ('mesh-scout-review-retirement-idle-challenge/v1','mesh-scout-review-retirement-idle-challenge/v2','mesh-scout-review-retirement-idle-challenge/v3'):raise ValueError('MACHINE_CHALLENGE_HOLD')
    for name in ('requestId','nonce','attemptId','operation'):
        if not isinstance(c[name],str) or str(uuid.UUID(c[name]))!=c[name]:raise ValueError('MACHINE_CHALLENGE_HOLD')
    if c['phase'] not in ('initial','final') or type(c['statusOwnProperty']) is not bool:raise ValueError('MACHINE_CHALLENGE_HOLD')
    if c['format'].endswith('/v1'):
        if c['sessionId']!=RETIREMENT_TARGET or c['jobId']!=RETIREMENT_JOB:raise ValueError('MACHINE_CHALLENGE_HOLD')
    else:
        if c['format'].endswith('/v3') and c['jobId'] is not None:raise ValueError('MACHINE_CHALLENGE_HOLD')
        for name in (('sessionId',) if c['format'].endswith('/v3') else ('sessionId','jobId')):
            value=c[name]
            if not isinstance(value,str) or not re.fullmatch('[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}',value):raise ValueError('MACHINE_CHALLENGE_HOLD')
    for name in ('payloadSHA','rowSHA','dbSHA','backupSHA','preparedDBSHA','originalControlSHA','candidateSHA','currentStatusSHA'):
        if not isinstance(c[name],str) or not re.fullmatch('[a-f0-9]{64}',c[name]):raise ValueError('MACHINE_CHALLENGE_HOLD')
    # Alias binds retained in-place row, not a separate backup file or import outcome.
    if c['backupSHA']!=c['rowSHA'] or c['preparedDBSHA']!=c['dbSHA']:raise ValueError('MACHINE_CHALLENGE_HOLD')
    if not isinstance(c['receiverPins'],dict) or set(c['receiverPins'])!=set(PINS) or any(not isinstance(v,str) or not re.fullmatch('[a-f0-9]{64}',v) for v in c['receiverPins'].values()):raise ValueError('MACHINE_SOURCE_PIN_HOLD')
    if type(c['created']) is not int or type(c['expires']) is not int or not 0<=c['created']<=c['expires']<=9007199254740991 or c['expires']-c['created']!=15000 or not c['created']<=now<=c['expires']:raise ValueError('MACHINE_WITNESS_EXPIRED_HOLD')
    return c

def _listener_owner(port):
    if os.name!='nt':raise RuntimeError('WINDOWS_REQUIRED')
    size=ctypes.c_ulong(0)
    api=ctypes.windll.iphlpapi.GetExtendedTcpTable
    api.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong),ctypes.c_int,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32]
    api.restype=ctypes.c_uint32
    api(None,ctypes.byref(size),False,2,3,0)
    buf=ctypes.create_string_buffer(size.value)
    if api(buf,ctypes.byref(size),False,2,3,0)!=0:raise RuntimeError('TCP_OWNER_PROBE_HOLD')
    words=ctypes.cast(buf,ctypes.POINTER(ctypes.c_uint32));found=[]
    for i in range(words[0]):
        row=[words[1+i*6+k] for k in range(6)]
        if row[0]==2 and socket.ntohs(row[2]&65535)==port and socket.inet_ntoa(row[1].to_bytes(4,'little'))=='127.0.0.1':found.append(row[5])
    if found!=[os.getpid()]:raise RuntimeError('LISTENER_OWNER_HOLD')
    return found[0]
def _process_created():
    class FILETIME(ctypes.Structure):_fields_=[('low',ctypes.c_uint32),('high',ctypes.c_uint32)]
    creation,exit_time,kernel,user=FILETIME(),FILETIME(),FILETIME(),FILETIME()
    current=ctypes.windll.kernel32.GetCurrentProcess
    current.restype=ctypes.c_void_p
    api=ctypes.windll.kernel32.GetProcessTimes
    api.argtypes=[ctypes.c_void_p]+[ctypes.POINTER(FILETIME)]*4
    api.restype=ctypes.c_int
    if not api(current(),ctypes.byref(creation),ctypes.byref(exit_time),ctypes.byref(kernel),ctypes.byref(user)):raise RuntimeError('PROCESS_TIME_HOLD')
    return str((creation.high<<32)|creation.low)

def _code_at(root,names):
    code=root
    for name in names:
        matches=[v for v in code.co_consts if isinstance(v,types.CodeType) and v.co_name==name]
        if len(matches)!=1:raise ValueError('MACHINE_RUNTIME_SOURCE_HOLD')
        code=matches[0]
    return code

def _verify_loaded_code(state,receiver):
    maya=sys.modules['mesh_scout_maya'];rec=sys.modules['mesh_scout_receiver'];own=sys.modules['mesh_scout_recovery']
    if type(receiver) is not rec.Receiver or receiver.request_recovery_witness.__func__ is not rec.Receiver.request_recovery_witness or receiver.service_recovery_witness.__func__ is not rec.Receiver.service_recovery_witness:raise ValueError('MACHINE_RUNTIME_SOURCE_HOLD')
    handler=receiver.server.RequestHandlerClass
    anchors=[(rec,('Receiver','__init__','Handler','dispatch'),handler.dispatch),(rec,('Receiver','__init__','Handler','dispatch'),handler.do_POST),(rec,('Receiver','__init__','Handler','dispatch'),handler.do_GET),(rec,('Receiver','__init__','Handler','dispatch'),handler.do_PUT),(rec,('Receiver','__init__','Handler','body'),handler.body),(rec,('Receiver','__init__','Handler','do_OPTIONS'),handler.do_OPTIONS),(maya,('_tick',),maya._tick),(maya,('start',),maya.start),(maya,('start','dispatch'),state.get('timer_callback')),
             (rec,('Receiver','__init__'),rec.Receiver.__init__),(rec,('Receiver','request_recovery_witness'),rec.Receiver.request_recovery_witness),(rec,('Receiver','service_recovery_witness'),rec.Receiver.service_recovery_witness),
             (own,('validate_challenge',),own.validate_challenge),(own,('validate_retirement_challenge',),own.validate_retirement_challenge),(own,('collect_machine_witness',),own.collect_machine_witness),(own,('_verify_loaded_code',),own._verify_loaded_code),(own,('_process_created',),own._process_created),(own,('_listener_owner',),own._listener_owner)]
    compiled={}
    for module,names,fn in anchors:
        path=str(Path(module.__file__).resolve())
        if path not in compiled:compiled[path]=compile(Path(path).read_bytes(),path,'exec',dont_inherit=True,optimize=0)
        expected=_code_at(compiled[path],names)
        if not callable(fn) or not hasattr(fn,'__code__'):raise ValueError('MACHINE_RUNTIME_SOURCE_HOLD')
        actual=fn.__code__
        # CPython can cache the same Windows file under mixed / and \\ separators.
        # Compare the physical source file, not the raw co_filename spelling.
        try:
            filename=actual.co_filename
            same_source=isinstance(filename,str) and Path(filename).is_absolute() and os.path.samefile(filename,path)
        except (OSError,ValueError,TypeError):
            same_source=False
        if actual!=expected or not same_source or actual.co_linetable!=expected.co_linetable:raise ValueError('MACHINE_RUNTIME_SOURCE_HOLD')

def collect_machine_witness(challenge,state,receiver):
    validate_challenge(challenge)
    if threading.current_thread() is not threading.main_thread():raise ValueError('MACHINE_MAIN_THREAD_HOLD')
    if state.get('receiver') is not receiver or state.get('pending_receiver') is not None:raise ValueError('MACHINE_RECEIVER_IDENTITY_HOLD')
    for filename,expected in challenge['receiverPins'].items():
        module=sys.modules.get(filename[:-3])
        if module is None or hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()!=expected:raise ValueError('MACHINE_SOURCE_PIN_HOLD')
    _verify_loaded_code(state,receiver)
    owner=_listener_owner(receiver.server.server_port);created=_process_created()
    with receiver.lock:
        counts={'uploads':len(receiver.uploads),'queue':receiver.queue.qsize(),'ready':state['ready'].qsize(),'activeJobs':sum(j.get('status') not in ('done','error','cancelled') for j in receiver.jobs.values()),'busy':state.get('busy') is not None,'pending':state.get('pending_receiver') is not None,'timer':state.get('timer') is not None and callable(state.get('timer_callback')) and state.get('enabled') is True,'threadAlive':receiver.thread.is_alive()}
        if any(counts[k]!=0 for k in ('uploads','queue','ready','activeJobs')) or counts['busy'] or counts['pending'] or not counts['timer'] or not counts['threadAlive']:raise ValueError('MACHINE_RECEIVER_NOT_IDLE_HOLD')
        if type(state.get('generation')) is not int or state['generation']<0:raise ValueError('MACHINE_RECEIVER_IDENTITY_HOLD')
        payload={**challenge,'format':'mesh-scout-machine-idle/v1','observedAt':int(time.time()*1000),'pid':os.getpid(),'processCreated':created,'listenerOwnerPid':owner,'port':receiver.server.server_port,'origin':receiver.origin,'instance':receiver.recovery_instance,'generation':state['generation'],'activityEpoch':receiver.recovery_activity_epoch,**counts}
        validate_challenge(challenge,payload['observedAt'])
        canonical=json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False)
        mac=hmac.new(receiver.token.encode(),('mesh-scout-machine-idle/v1\n'+canonical).encode(),hashlib.sha256).hexdigest()
        return {'payload':payload,'mac':mac}

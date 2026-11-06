"""Future owner-run read-only probe. No Bridge import/start/reload, scene or pairing writes.
Run via runpy, then write_attestation(private_challenge_path, NEW_private_output_path).
A signed point-in-time snapshot is not an exclusive Receiver lease.
"""
import ctypes, hashlib, hmac, json, os, socket, sys, time
from pathlib import Path
TARGET='fc90f416-1e6f-4eb9-a528-48b7774ccc6f'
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
def sign_idle(payload,token):
    canonical=json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False)
    return hmac.new(token.encode('utf8'),('mesh-scout-recovery-idle/v1\n'+canonical).encode('utf8'),hashlib.sha256).hexdigest()
def collect_attestation(challenge):
    if challenge.get('format')!='mesh-scout-recovery-challenge/v1' or challenge.get('sessionId')!=TARGET or challenge.get('mode') not in ('archive','restore'):raise RuntimeError('CHALLENGE_HOLD')
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=challenge.get('probeSHA'):raise RuntimeError('PROBE_SOURCE_PIN_HOLD')
    now=int(time.time()*1000)
    if now<challenge['created'] or now>challenge['expires']:raise RuntimeError('CHALLENGE_EXPIRED')
    module=sys.modules.get('mesh_scout_maya')
    if module is None:raise RuntimeError('BRIDGE_NOT_LOADED')
    state=module._STATE;receiver=state.get('receiver')
    if receiver is None or state.get('pending_receiver') is not None:raise RuntimeError('RECEIVER_HOLD')
    port=receiver.server.server_port
    if port!=17556:raise RuntimeError('RECEIVER_PORT_HOLD')
    owner=_listener_owner(port);created=_process_created()
    with receiver.lock:
        counts={'uploads':len(receiver.uploads),'queue':receiver.queue.qsize(),'ready':state['ready'].qsize(),'activeJobs':sum(j.get('status') not in ('done','error','cancelled') for j in receiver.jobs.values()),'busy':state.get('busy') is not None,'pending':state.get('pending_receiver') is not None,'timer':state.get('timer') is not None and state.get('timer_callback') is not None and state.get('enabled') is True,'threadAlive':receiver.thread.is_alive()}
        if any(counts[k]!=0 for k in ('uploads','queue','ready','activeJobs')) or counts['busy'] or counts['pending'] or not counts['timer'] or not counts['threadAlive']:raise RuntimeError('RECEIVER_NOT_IDLE')
        payload={k:challenge[k] for k in ('nonce','operation','mode','candidateSHA','probeSHA','sessionId','payloadSHA','rowSHA','dbSHA','statusSHA','currentStatusSHA','backupSHA')}
        payload.update(format='mesh-scout-recovery-idle/v1',observedAt=int(time.time()*1000),pid=os.getpid(),processCreated=created,listenerOwnerPid=owner,port=port,origin=receiver.origin,**counts)
        signature=sign_idle(payload,receiver.token)
    return {'payload':payload,'mac':signature}
def write_attestation(challenge_path,output_path):
    challenge=json.loads(Path(challenge_path).read_text('utf8'));result=collect_attestation(challenge)
    # Caller must choose an independently verified owner-private directory. No existing file is overwritten.
    with Path(output_path).open('x',encoding='utf8') as stream:json.dump(result,stream,separators=(',',':'))
    print('P031_RECOVERY_IDLE_ATTESTATION_WRITTEN: point-in-time only; no scene/Bridge changes')

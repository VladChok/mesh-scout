"""GATE A: read-only Maya queries. Never import/reload/start/stop Mesh Scout."""
import ctypes,datetime,hashlib,json,os,sys,time
from collections import Counter
from ctypes import wintypes
from pathlib import Path
_base=Path(__P097_WORKSPACE__)
_cfg=json.loads((_base/'work/p097/probe-config-private.json').read_text(encoding='utf-8'))
assert os.getpid()==_cfg['pid'],'Process changed; stop without further actions'
_k=ctypes.WinDLL('kernel32',use_last_error=True)
_k.GetCurrentProcess.restype=wintypes.HANDLE
_k.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
_ft=[wintypes.FILETIME() for _ in range(4)]
assert _k.GetProcessTimes(_k.GetCurrentProcess(),*[ctypes.byref(x) for x in _ft])
_created=((_ft[0].dwHighDateTime<<32)|_ft[0].dwLowDateTime)/10000000-11644473600
assert abs(_created-_cfg['created_unix'])<.01,'PID creation identity changed; stop'
import maya.cmds as _cmds
_roots={k:Path(v).resolve() for k,v in _cfg['roots'].items()}
_qa=Path(_cfg['qa']).resolve()
_user=Path(_cmds.internalVar(userScriptDir=True)).resolve()
_app=Path(_cmds.internalVar(userAppDir=True)).resolve()
_local=Path(os.environ['LOCALAPPDATA']).resolve()
def _tag(p):
    p=Path(p).resolve()
    if p.is_relative_to(_qa):return 'ISOLATED_QA'
    for k,v in _roots.items():
        if p==v or p.is_relative_to(v):return k.upper()
    return 'OTHER'
_profile='PRIMARY_EXPECTED' if _user==_roots['maya_user_scripts'] and _local==_roots['installed_app'].parent.parent and not _app.is_relative_to(_qa) else 'ISOLATED_QA' if _app.is_relative_to(_qa) or _local.is_relative_to(_qa) else 'UNRECOGNIZED'
_names=('mesh_scout_maya','mesh_scout_receiver','maya_convert','mesh_scout_clean_topology','mesh_scout_clean_blender','mesh_scout_clean_maya')
_modules={};_paths={};_candidates=[]
for _name in _names:
    _m=sys.modules.get(_name)
    _p=Path(_m.__dict__['__file__']).resolve() if _m and _m.__dict__.get('__file__') else None
    _modules[_name]={'loaded':_m is not None,'root':_tag(_p) if _p else None,'basename':_p.name if _p else None,
        'disk_sha256':hashlib.sha256(_p.read_bytes()).hexdigest() if _p and _p.is_file() else None,
        'source_in_memory_equals_disk':'NOT_PROVEN_BY_DISK_HASH'}
    if _p:_paths[_name]=str(_p)
_skipped=0
for _i,_entry in enumerate(sys.path[:150]):
    if not isinstance(_entry,str) or _entry.startswith(('\\\\','//')):_skipped+=1;continue
    try:
        _dir=Path(_entry or os.getcwd()).resolve()
        for _name in _names:
            _p=_dir/(_name+'.py')
            if _p.is_file():
                _candidates.append({'sys_path_index':_i,'module':_name,'root':_tag(_p),'sha256':hashlib.sha256(_p.read_bytes()).hexdigest()})
                _paths['candidate_'+str(_i)+'_'+_name]=str(_p)
    except OSError:_skipped+=1
_bridge=sys.modules.get('mesh_scout_maya')
_state=_bridge.__dict__.get('_STATE',{}) if _bridge else {}
_receiver=_state.get('receiver');_server=getattr(_receiver,'server',None)
_thread=getattr(_receiver,'thread',None);_queue=getattr(_receiver,'queue',None);_ready=_state.get('ready')
_phases=Counter()
for _job in list(getattr(_receiver,'jobs',{}).values()):
    _phase=_job.get('status','OTHER')
    _phases[_phase if _phase in ('queued','receiving','converting','importing','done','error','cancelled','pending') else 'OTHER']+=1
_scene={'named':bool(_cmds.file(q=True,sceneName=True)),'modified':bool(_cmds.file(q=True,modified=True)),
    'reference_count':len(_cmds.file(q=True,reference=True) or []),'mesh_count':len(_cmds.ls(type='mesh') or []),
    'node_count':len(_cmds.ls() or []),'unknown_node_count':len(_cmds.ls(type='unknown') or [])}
_summary={'pid':os.getpid(),'created_matches_os':True,'time':time.time(),'maya_version':_cmds.about(version=True),'maya_api':_cmds.about(apiVersion=True),
    'profile':_profile,'user_script_dir_matches_expected':_user==_roots['maya_user_scripts'],'modules':_modules,
    'module_candidates':_candidates,'sys_path_entries_skipped':_skipped,'receiver_present':_receiver is not None,
    'server_port':getattr(_server,'server_port',None),'http_thread_alive':_thread.is_alive() if _thread else None,
    'timer_handle_present':_state.get('timer') is not None,'ticks_if_available':_state.get('ticks'),
    'busy':bool(_state.get('busy')),'queue_size':_queue.qsize() if _queue else None,'ready_size':_ready.qsize() if _ready else None,
    'job_phase_counts':dict(_phases),'upload_count':len(getattr(_receiver,'uploads',{})),
    'scene':_scene,'loaded_plugin_count':len(_cmds.pluginInfo(q=True,listPlugins=True) or []),'autosave_enabled':_cmds.autoSave(q=True,enable=True),
    'mesh_scout_import_performed':False,'bridge_lifecycle_calls':0,'scene_save_reset_modified_calls':0}
_private={'pid':os.getpid(),'user_script_dir':str(_user),'user_app_dir':str(_app),'local_appdata':str(_local),
    'user_pref_dir':_cmds.internalVar(userPrefDir=True),'module_paths':_paths}
(_base/'work/p097/private/live-paths.json').write_text(json.dumps(_private,indent=2),encoding='utf-8')
(_base/'work/p097/live-readonly.json').write_text(json.dumps(_summary,indent=2),encoding='utf-8')
print('MESHSCOUT_P097_READONLY',json.dumps(_summary,ensure_ascii=True))

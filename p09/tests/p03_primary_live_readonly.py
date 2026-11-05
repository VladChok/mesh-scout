"""Manual P03 preflight only. No Mesh Scout imports, callbacks, lifecycle or scene writes.

run(config_path) is invoked once by the owner in Maya's Python Script Editor.
Private path records stay in the owner's QA workspace; stdout is sanitized.
"""
def run(config_path):
    import ctypes,hashlib,json,marshal,os,sys,time,types
    from collections import Counter
    from ctypes import wintypes as W
    from pathlib import Path
    cfg=json.loads(Path(config_path).read_text(encoding='utf-8'))
    assert os.getpid()==cfg['pid'],'P03_PREFLIGHT_PID_CHANGED'
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.GetCurrentProcess.restype=W.HANDLE
    k.GetProcessTimes.argtypes=[W.HANDLE]+[ctypes.POINTER(W.FILETIME)]*4
    ft=[W.FILETIME() for _ in range(4)]
    assert k.GetProcessTimes(k.GetCurrentProcess(),*[ctypes.byref(f) for f in ft])
    created=((ft[0].dwHighDateTime<<32)|ft[0].dwLowDateTime)/10000000-11644473600
    assert abs(created-cfg['created_unix'])<.01,'P03_PREFLIGHT_PROCESS_IDENTITY_CHANGED'
    import maya.cmds as cmds
    roots={role:Path(path).resolve() for role,path in cfg['roots'].items()}
    def tag(path):
        path=Path(path).resolve()
        return next((role for role,root in roots.items() if path==root or path.is_relative_to(root)),'OTHER')
    def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    def compiled_child(code,names):
        for name in names:
            code=next((c for c in code.co_consts if isinstance(c,types.CodeType) and c.co_name==name),None)
            if code is None:return None
        return code
    anchors={'mesh_scout_maya':[('_tick',),('start',),('_convert_in_worker',),('diagnostics',)],
             'mesh_scout_receiver':[('Receiver','__init__'),('Receiver','write_receipt')],
             'mesh_scout_clean_maya':[('assemble',)],'maya_convert':[('main',)]}
    names=('mesh_scout_maya','mesh_scout_receiver','maya_convert','mesh_scout_clean_topology','mesh_scout_clean_blender','mesh_scout_clean_maya')
    modules={};paths={};candidates=[]
    for name in names:
        mod=sys.modules.get(name);path=Path(mod.__dict__['__file__']).resolve() if mod and mod.__dict__.get('__file__') else None
        item={'loaded':mod is not None,'root':tag(path) if path else None,'disk_sha256':sha(path) if path and path.is_file() else None,'anchors':{}}
        if path:
            paths[name]=str(path)
            for chain in anchors.get(name,[]):
                try:
                    obj=mod
                    for part in chain:obj=getattr(obj,part)
                    actual=obj.__code__
                    compiled=compile(path.read_bytes(),actual.co_filename,'exec',dont_inherit=True,optimize=sys.flags.optimize)
                    expected=compiled_child(compiled,chain)
                    item['anchors']['.'.join(chain)]={'runtime_code_sha256':hashlib.sha256(marshal.dumps(actual)).hexdigest(),
                        'compiled_disk_anchor_equals_runtime':expected is not None and actual==expected}
                except (AttributeError,ValueError,StopIteration,SyntaxError):item['anchors']['.'.join(chain)]={'comparison':'UNAVAILABLE'}
        modules[name]=item
    skipped=0
    for index,entry in enumerate(sys.path[:150]):
        if not isinstance(entry,str) or entry.startswith(('\\\\','//')):skipped+=1;continue
        try:
            directory=Path(entry or os.getcwd()).resolve()
            for name in names:
                path=directory/(name+'.py')
                if path.is_file():
                    candidates.append({'index':index,'module':name,'root':tag(path),'sha256':sha(path)})
                    paths['candidate_'+str(index)+'_'+name]=str(path)
        except OSError:skipped+=1
    bridge=sys.modules.get('mesh_scout_maya');state=bridge.__dict__.get('_STATE',{}) if bridge else {}
    rec=state.get('receiver');server=getattr(rec,'server',None);thread=getattr(rec,'thread',None)
    receiver_mod=sys.modules.get('mesh_scout_receiver');callback=state.get('timer_callback')
    phases=Counter(j.get('status') if j.get('status') in ('receiving','queued','converting','importing','done','error','cancelled') else 'OTHER' for j in list(getattr(rec,'jobs',{}).values()))
    last=state.get('last_tick_at');user=Path(cmds.internalVar(userScriptDir=True)).resolve()
    summary={'pid':os.getpid(),'created_matches_os':True,'time':time.time(),'maya_api':cmds.about(apiVersion=True),
        'primary_user_scripts_match':user==roots['MAYA_USER_SCRIPTS'],'modules':modules,'module_candidates':candidates,'sys_path_entries_skipped':skipped,
        'receiver':rec is not None,'receiver_class_matches_loaded_module':bool(rec and receiver_mod and type(rec) is receiver_mod.__dict__.get('Receiver')),
        'thread_alive':bool(thread and thread.is_alive()),'socket_open':bool(server and server.fileno()>=0),
        'port':getattr(server,'server_port',None),'timer_present':state.get('timer') is not None,
        'timer_callback_owned':bool(callback and getattr(callback,'__globals__',None) is getattr(bridge,'__dict__',None)),
        'enabled':state.get('enabled'),'ticks':state.get('ticks'),'last_tick_age':None if last is None else max(0,time.monotonic()-last),
        'busy':bool(state.get('busy')),'pending_receiver':state.get('pending_receiver') is not None,
        'queue':rec.queue.qsize() if rec else None,'ready':state['ready'].qsize() if state.get('ready') is not None else None,
        'uploads':len(getattr(rec,'uploads',{})),'job_phase_counts':dict(phases),
        'converter_root':tag(bridge.__dict__['CONVERT']) if bridge and bridge.__dict__.get('CONVERT') else None,
        'scene':{'named':bool(cmds.file(q=True,sceneName=True)),'modified':bool(cmds.file(q=True,modified=True)),
                 'meshes':len(cmds.ls(type='mesh') or []),'references':len(cmds.file(q=True,reference=True) or []),
                 'units':cmds.currentUnit(q=True,linear=True),'up_axis':cmds.upAxis(q=True,axis=True)},
        'bridge_lifecycle_calls':0,'mesh_scout_imports':0,'scene_write_calls':0,'new_callbacks':0}
    private={'user_script_dir':str(user),'user_app_dir':cmds.internalVar(userAppDir=True),
        'local_appdata':os.environ.get('LOCALAPPDATA'),'module_paths':paths}
    out=Path(cfg['output_dir']);assert out.is_dir() and out.resolve()==Path(cfg['private_root']).resolve()
    for name,value in [('live.private.json',private),('live-summary.json',summary)]:
        with (out/name).open('x',encoding='utf-8') as f:json.dump(value,f,indent=2)
    print('MESHSCOUT_P03_PREFLIGHT',json.dumps(summary,ensure_ascii=True))
    return summary

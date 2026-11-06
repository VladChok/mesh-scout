"""Narrow fake tests of new capture ordering/hold gates/cleanup; no Maya imports."""
from pathlib import Path
import ast,ctypes,hashlib,json,math,os,queue,sys,tempfile,threading,time,types
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'primary_pair.py';tree=ast.parse(SOURCE.read_bytes())
functions=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)],type_ignores=[])
constants={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('EXPECTED_PINS','KNOWN_CODES','AUTHORITY')}
class Timer:
    def __init__(self):self.started=[];self.stopped=False;self.deleted=False;self.timeout=types.SimpleNamespace(disconnect=lambda fn:None)
    def start(self,n):self.started.append(n)
    def stop(self):self.stopped=True
    def deleteLater(self):self.deleted=True
class Cmds:
    def file(self,**kw):return '' if kw.get('sceneName') else [] if kw.get('reference') else False
    def ls(self,**kw):return []
def case(label,mode):
    with tempfile.TemporaryDirectory(prefix='pair-fake-',dir=ROOT) as tmp:
        out=Path(tmp);scripts=out/'scripts';scripts.mkdir();pins={}
        for name in constants['EXPECTED_PINS']:
            p=scripts/name;p.write_bytes(b'# disposable fake source\n');pins[name]=hashlib.sha256(p.read_bytes()).hexdigest()
        rec=types.SimpleNamespace(lock=threading.Lock(),thread=types.SimpleNamespace(is_alive=lambda:True),server=types.SimpleNamespace(server_port=17556),queue=queue.Queue(),jobs={},uploads={})
        state={'ticks':10,'last_tick_at':time.monotonic()-(3 if mode=='stale0' else .1),'timer':object(),'timer_callback':lambda:None,'receiver':rec,'enabled':True,'generation':1,'last_error':None,'events':[],'busy':None,'pending_receiver':None,'ready':queue.Queue()}
        bridge=types.SimpleNamespace(__file__=str(scripts/'mesh_scout_maya.py'),_STATE=state,diagnostics=lambda:{'ticks':state['ticks'],'last_tick_age':max(0,time.monotonic()-state['last_tick_at']),'generation':state['generation'],'dispatch_enabled':True,'timer_handle_present':True,'timer_callback_owned':True,'http_thread_alive':True,'cleanup_pending':False})
        calls=[]
        def guard(*_):
            assert (out/'sample-0.raw.private.json').exists() and (out/'sample-1.raw.private.json').exists(),'VERIFY_RAN_BEFORE_BOTH_CAPTURES'
            calls.append('guard')
            if mode=='guardfail':raise ValueError('MACHINE_RUNTIME_SOURCE_HOLD')
        recovery=types.SimpleNamespace(__file__=str(scripts/'mesh_scout_recovery.py'),_verify_loaded_code=guard,_process_created=lambda:'qa',_listener_owner=lambda port:os.getpid())
        mods={'mesh_scout_maya':bridge,'mesh_scout_receiver':types.SimpleNamespace(__file__=str(scripts/'mesh_scout_receiver.py')),'mesh_scout_recovery':recovery}
        ns={**globals(),**constants,'OUT':out,'sys':types.SimpleNamespace(modules=mods),'cfg':{'pid':os.getpid(),'process_created_filetime':'qa','pins':pins,'user_scripts':str(scripts)},'bridge':bridge,'cmds':Cmds(),'initial_receiver':rec,'samples':[],'io_records':{},'exit_marks':{},'next_index':0,'scheduled':{0:time.monotonic()},'timer':Timer(),'probe_sha':'fake','config_sha':'fake'}
        exec(compile(functions,str(SOURCE),'exec'),ns)
        ns['scene_before']=ns['_scene']()
        if mode=='capturefail':ns['_capture']=lambda *_:(_ for _ in ()).throw(ValueError('CRITICAL_IDENTITY_HOLD'))
        ns['_on_timeout']()
        if mode=='capturefail':
            stop=json.loads((out/'stopped-on-error.private.json').read_text());assert stop['reason_code']=='CRITICAL_IDENTITY_HOLD' and ns['timer'].stopped and not ns['timer'].started;return
        assert (out/'sample-0.raw.private.json').exists() and not calls and ns['timer'].started==[1500]
        state['ticks']=11;state['last_tick_at']=time.monotonic()-.1
        if mode=='generation':state['generation']=2
        if mode=='last_error':state['last_error']={'phase':'timer_tick','exception':'RuntimeError','at':time.monotonic()}
        if mode=='events':state['events']=[{'phase':'timer_tick','exception':'RuntimeError','at':time.monotonic()}]
        if mode=='diagfail':bridge.diagnostics=lambda:(_ for _ in ()).throw(RuntimeError())
        ns['_on_timeout']();r=json.loads((out/'result.private.json').read_text())
        expected={'healthy':None,'stale0':'TIMER_NOT_RECENT_SAMPLE_0','generation':'GENERATION_CHANGED_OR_UNKNOWN','last_error':'LAST_ERROR_RECORDED_SAMPLE_1','events':'NEW_ERROR_EVENTS_BETWEEN_SAMPLES','diagfail':'DIAGNOSTICS_FAILED_SAMPLE_1','guardfail':'SOURCE_OR_RUNTIME_GUARD_HOLD'}[mode]
        assert (expected is None and r['status']=='PASS_TWO_POINT_READONLY') or expected in r['hold_reasons']
        assert calls==['guard'] and ns['timer'].stopped and ns['timer'].deleted and r['new_diagnostic_timers_remaining']==0
        assert len(ns['samples'])==2 and r['raw_capture_before_verification'] is True
results=[]
for mode in ('healthy','stale0','generation','last_error','events','diagfail','guardfail','capturefail'):
    case(mode,mode);results.append({'case':mode,'status':'PASS'})
report={'status':'PASS_NARROW_SOURCE_FAKE_TESTS','probe_SHA256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'cases':results,'real_Maya_calls':0,'primary_calls':0,'test_scope':'new probe capture-before-verify, no repeated timer matrix or product QA'}
(ROOT/'source-fake-tests.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print(json.dumps(report))

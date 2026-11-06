"""Real native MEL source -> frozen pair in ONE disposable Maya standalone.
Only QA identity/port binding is adapted; no primary files are executed/written.
"""
from pathlib import Path
import ast, hashlib, json, os, sys, time, traceback

HERE = Path(__file__).resolve().parent
QA = Path(os.environ['P033_QA_ROOT']).resolve()
assert QA == HERE / 'qa-runtime'
for name in ('MAYA_APP_DIR','LOCALAPPDATA','APPDATA','TEMP','TMP','MESHSCOUT_MAYA_IMPORT_ROOT','PYTHONUSERBASE'):
    assert Path(os.environ[name]).resolve().is_relative_to(QA), 'QA_ENV_HOLD'
assert os.environ['MAYA_SKIP_USERSETUP_PY'] == '1'
BASE = HERE.parent / 'source-baseline/p09/payload/maya'
FROZEN = HERE.parents[1] / 'p032-standing-loop/primary_pair.py'
FROZEN_SHA = '436ca8af580628a04c8634cf02a01c6da3152dd4f10af1af654b15c7900def31'
original = FROZEN.read_bytes()
assert hashlib.sha256(original).hexdigest() == FROZEN_SHA
PINS = {'mesh_scout_maya.py':'300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c',
        'mesh_scout_receiver.py':'1b9be5f3ba9490ed54bd5b670e4e53967bdce4293b79c1c93b1a558e5064cbda',
        'mesh_scout_recovery.py':'200c1858a62f205c519ea3f11f56cc7dce860e952ff23e727526cae2e87c5809'}
manifest = json.loads((HERE.parent / 'source-baseline/source-manifest.json').read_text('utf8'))
assert manifest['ref'] == 'f29f998b5bd02a1b7b7ac7ee226c5eb7d574f269'
for name, pin in PINS.items():
    assert next(x['sha256'] for x in manifest['files'] if x['path']=='p09/payload/maya/'+name) == pin
for name, pin in PINS.items(): assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == pin
sys.path.insert(0, str(HERE))
from build_native_entry import write_entry
import maya.standalone
maya.standalone.initialize(name='python')
import maya.cmds as cmds
import maya.mel as mel
import maya.utils
from PySide6 import QtCore
qa_qt_app = QtCore.QCoreApplication.instance()
qa_qt_app_created = qa_qt_app is None
if qa_qt_app_created:
    qa_qt_app = QtCore.QCoreApplication([])  # QA harness only; no widget/window.

def save(name, value):
    with (QA / name).open('x', encoding='utf8') as stream:
        json.dump(value, stream, indent=2); stream.flush(); os.fsync(stream.fileno())

def scene():
    return {'uuids':sorted(cmds.ls(uuid=True)), 'modified':cmds.file(q=True,modified=True),
            'named':bool(cmds.file(q=True,sceneName=True)), 'meshes':len(cmds.ls(type='mesh') or []),
            'references':len(cmds.file(q=True,reference=True) or [])}

def pump(seconds, done):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and not done():
        QtCore.QCoreApplication.processEvents()
        maya.utils.processIdleEvents()
        time.sleep(.015)  # Standalone harness only; never in the probe/callback.

bridge = None
try:
    assert cmds.about(apiVersion=True) == 20260300
    scripts = Path(cmds.internalVar(userScriptDir=True)).resolve()
    appdir = Path(cmds.internalVar(userAppDir=True)).resolve()
    assert scripts.is_relative_to(QA) and appdir.is_relative_to(QA)
    scripts.mkdir(parents=True, exist_ok=True)
    for name in PINS: (scripts / name).write_bytes((BASE / name).read_bytes())
    sys.path.insert(0, str(scripts))
    before = scene()
    assert not before['modified'] and not before['named'] and not before['meshes'] and not before['references']
    pair = Path(os.environ['LOCALAPPDATA']) / 'MeshScout/config/pair.json'
    pair.parent.mkdir(parents=True)
    pair.write_text(json.dumps({'origin':'chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi',
        'token':'p033-QA-only-isolated-readiness-no-HTTP-000000000000'}), encoding='utf8')
    import mesh_scout_maya as bridge
    bridge.PORT = 0  # Ephemeral socket in this new QA process, exact module bytes retained.
    bridge.start(show_ui=False)
    rec = bridge._STATE['receiver']
    assert rec is not None and rec.server.server_port not in (0,17556)
    import mesh_scout_recovery as recovery
    port, pid, created = rec.server.server_port, os.getpid(), recovery._process_created()
    def recovery_state():
        return {'epoch':rec.recovery_activity_epoch,'seen':len(rec.recovery_seen),
          'attempt':rec.recovery_attempt,'phases':sorted(rec.recovery_phases),
          'mailbox':rec.recovery_mailbox.qsize(),'jobs':len(rec.jobs),'uploads':len(rec.uploads)}
    recovery_before = recovery_state()
    probe = QA / 'pair' / 'primary_pair.py'
    out = probe.parent / 'private/primary-pair'
    out.mkdir(parents=True)
    source = original.decode('utf8')
    old_identity = "assert cfg['pid']==116564 and cfg['process_created_filetime']=='134384430084648976','UNAPPROVED_PROCESS_CONFIG'"
    assert source.count(old_identity) == 1
    source = source.replace(old_identity, f"assert cfg['pid']=={pid} and cfg['process_created_filetime']=={created!r},'UNAPPROVED_PROCESS_CONFIG'")
    assert source.count('17556') == 3
    source = source.replace('17556',str(port))
    # Prove all function bodies except the QA port literal in the verifier are unchanged.
    def functions(text):
        return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)}
    assert functions(original.decode('utf8').replace('17556',str(port))) == functions(source)
    probe.write_text(source, encoding='utf8', newline='\n')
    probe_sha = hashlib.sha256(probe.read_bytes()).hexdigest()
    config = out / 'config.private.json'
    config.write_text(json.dumps({'authority':6686170955,'pins':PINS,'pid':pid,
        'process_created_filetime':created,'expected_maya_api':20260300,
        'local_appdata':os.environ['LOCALAPPDATA'],'user_scripts':str(scripts),
        'user_app_dir':str(appdir),'probe_SHA256':probe_sha}),encoding='utf8')
    config_sha = hashlib.sha256(config.read_bytes()).hexdigest()
    bindings = dict(probe=probe,config=config,probe_sha=probe_sha,config_sha=config_sha,pid=pid,created=created)
    entry = QA / 'P03_3_READONLY_CHECK.mel'
    entry_info = write_entry(entry,**bindings)
    # One new boundary negative: wrong native identity must not consume the pair.
    wrong = QA / 'wrong_identity.mel'
    write_entry(wrong, **{**bindings,'pid':pid+1})
    wrong_refused = False
    try: mel.eval('source ' + json.dumps(wrong.as_posix()) + ';')
    except RuntimeError: wrong_refused = not (out/'attempt-started.private.json').exists()
    assert wrong_refused, 'WRONG_IDENTITY_NOT_REFUSED'
    pump(4, lambda:bridge._STATE['ticks'] >= 3)
    assert bridge._STATE['ticks'] >= 3, 'QA_IDLE_NOT_READY'
    before_entry = time.monotonic()
    mel.eval('source ' + json.dumps(entry.as_posix()) + ';')
    pump(6, lambda:(out/'result.private.json').exists() or (out/'stopped-on-error.private.json').exists())
    result = json.loads((out/'result.private.json').read_text('utf8'))
    samples = [json.loads((out/f'sample-{i}.raw.private.json').read_text('utf8')) for i in range(2)]
    raw_hashes = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()}
    duplicate_refused = False
    try: mel.eval('source ' + json.dumps(entry.as_posix()) + ';')
    except RuntimeError: duplicate_refused = raw_hashes == {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()}
    after, recovery_after = scene(), recovery_state()
    save('native-entry-evidence.json', {'maya_api':cmds.about(apiVersion=True),'pid':pid,'QA_port':port,
        'QA_QCoreApplication_created':qa_qt_app_created,
        'entry':entry_info,'wrong_identity_refused_before_attempt':wrong_refused,'duplicate_refused_unchanged_evidence':duplicate_refused,
        'samples':samples,'result':result,'scene_unchanged':before==after,'recovery_state_before':recovery_before,
        'recovery_state_after':recovery_after,'primary_HTTP_calls':0,'QA_HTTP_calls':0,
        'native_MEL_source_actions':3,'single_capture_pair':True,'before_entry_monotonic':before_entry})
    assert result['status']=='PASS_TWO_POINT_READONLY' and result['new_diagnostic_timers_remaining']==0
    assert wrong_refused and duplicate_refused and before==after and recovery_before==recovery_after
    assert all(v['diagnostics']['timer_callback_owned'] is True and v['diagnostics']['dispatch_enabled'] is True and v['diagnostics']['cleanup_pending'] is False for v in samples)
    assert all(v['diagnostics']['ticks']==v['tick_count'] and v['diagnostics']['generation']==v['generation'] for v in samples)
    save('result.json',{'status':'PASS_ISOLATED_NATIVE_ENTRY','source_HEAD':'f29f998b5bd02a1b7b7ac7ee226c5eb7d574f269',
        'QA_QCoreApplication_created':qa_qt_app_created,
        'frozen_probe_SHA256':FROZEN_SHA,'QA_probe_SHA256':probe_sha,'QA_probe_adaptations':['own PID/native creation','ephemeral port instead of17556','QA output/profile/config paths'],
        'collector_function_AST_unchanged_except_QA_port':True,'ticks':[v['tick_count'] for v in samples],
        'ages':[v['last_tick_age'] for v in samples],'raw_capture_before_verify':True,
        'source_guard':result['guard']['status'],'scene_unchanged':True,'recovery_state_unchanged':True,
        'wrong_identity_refused_before_attempt':True,'duplicate_refused':True,'primary_calls':0,'HTTP_calls':0,
        'source_MEL_proven':True,'owner_UI_file_selection':'NOT_RUN','new_diagnostic_timers_remaining':0,
        'limits':['Standalone harness pumps Qt/Maya idle outside the untouched collector; primary GUI natural-idle behavior not proven.',
                  'No owner File menu gesture or production Timer measurement performed.','No archive, model Send or recovery signature.']})
except Exception as exc:
    if not (QA/'result.json').exists(): save('result.json',{'status':'HOLD_ISOLATED_NATIVE_ENTRY','error_type':type(exc).__name__})
    traceback.print_exc()
    raise
finally:
    if bridge is not None: bridge.stop(show_ui=False)  # Only this newly created QA receiver/timer.
    maya.standalone.uninitialize()

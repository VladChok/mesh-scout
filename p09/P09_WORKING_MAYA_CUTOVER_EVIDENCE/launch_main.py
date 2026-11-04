"""One cold launch of the existing primary profile; observe autostart, never repair it."""
import ast,datetime,hashlib,json,os,subprocess,time
from pathlib import Path
import transaction as t
ROOT=Path(__file__).resolve().parent;BASE=ROOT.parents[1]
t.ensure_exited();applied=t.read(ROOT/'private/applied-state.json');assert applied['verified'] and applied['count']==18
t.current_guard(applied['files']);t.native_guard()
prior=t.read(ROOT.parent/'p097/private/main-launch.json');context=t.read(ROOT/'old/launch-env-private.json');oldenv=context['environment_private']
exe=Path(prior['executable_private']);assert t.sha(exe)=='681191b037059d8c2dd824d8d94584aa3c60051ac6ab50311dd36b3c41989e95'
env=dict(os.environ)
assert Path(env['LOCALAPPDATA']).resolve()==Path(oldenv['LOCALAPPDATA']).resolve()
for key in ('MAYA_SKIP_USERSETUP_PY','MESHSCOUT_MAYA_IMPORT_ROOT'):
    assert not env.get(key) and not oldenv.get(key),'Unexpected startup override'
for key in ('MESHSCOUT_QA_ROOT','MESHSCOUT_QA_RUN','MESHSCOUT_QA_REPO'):
    assert not env.get(key),'Refuse QA environment'
if env.get('MAYA_APP_DIR'):assert Path(env['MAYA_APP_DIR']).resolve()==Path(context['user_app_dir_private']).resolve()
assert not (ROOT/'new').exists(),'One restart only; do not repeat launch'
cfg=t.read(ROOT/'private/controller-config.json');cfg['phase']='new'
script=BASE/'outputs/P09_GATE_B_MAIN_GUARD.py'
text=(ROOT/'main_controller_template.py').read_text('utf-8').replace('__B_WORKSPACE__',repr(str(BASE)));ast.parse(text);t.save(ROOT/'private/controller-before-launch.json',cfg)
temp=script.with_suffix('.tmp');temp.write_text(text,encoding='utf-8');os.replace(temp,script)
wrapper=ROOT/'private/observe_startup.py'
wrapper.write_text('''import traceback,runpy
from pathlib import Path
from PySide6 import QtCore
def _observe_p097b():
    try:runpy.run_path('''+repr(str(script))+''')
    except Exception:Path('''+repr(str(ROOT/'private/startup-observer-error.txt'))+''').write_text(traceback.format_exc(),encoding='utf-8')
QtCore.QTimer.singleShot(10000,_observe_p097b)
''',encoding='utf-8');ast.parse(wrapper.read_text('utf-8'))
code='import runpy;runpy.run_path('+repr(wrapper.as_posix())+')'
argument='python('+json.dumps(code)+');'
log=open(ROOT/'private/main-startup.log','w',encoding='utf-8')
proc=subprocess.Popen([str(exe),'-command',argument],cwd=context['cwd_private'],env=env,stdout=log,stderr=subprocess.STDOUT);log.close()
raw=subprocess.check_output(['powershell.exe','-NoProfile','-Command',f"(Get-CimInstance Win32_Process -Filter 'ProcessId={proc.pid}').CreationDate.ToString('o')"],text=True).strip()
cfg.update(pid=proc.pid,created_unix=datetime.datetime.fromisoformat(raw).timestamp());t.save(ROOT/'private/controller-config.json',cfg)
t.save(ROOT/'private/new-launch.json',{'pid':proc.pid,'created':raw,'at':time.time(),'normal_profile':True,'cwd_matches_old':True,
 'qa_environment_used':False,'userSetup_or_plugins_disabled':False,'only_extra_argument':'-command delayed diagnostic observer; no Bridge lifecycle calls',
 'args_private':[str(exe),'-command',argument]})
print('PRIMARY_NORMAL_PROFILE_LAUNCHED',proc.pid,raw)

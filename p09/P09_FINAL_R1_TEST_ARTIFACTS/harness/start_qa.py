"""Bounded isolated launch. Refuse overlap/unknown listener; no installed writes."""
import argparse,hashlib,json,os,socket,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent;REPO=ROOT.parent/'repo'
QA=ROOT.parent/'final/private/live-qa'
p=argparse.ArgumentParser();p.add_argument('name',choices=['cold-a','cold-b']);args=p.parse_args()
RUN=QA/'r1'/args.name;assert not RUN.exists()
# Caller also preserves a passive OS inventory; check again immediately before launch.
raw=subprocess.check_output(['powershell.exe','-NoProfile','-Command',"Get-CimInstance Win32_Process -Filter \"Name='maya.exe'\" | Select-Object ProcessId,CreationDate,CommandLine | ConvertTo-Json"],text=True)
processes=json.loads(raw) if raw.strip() else []
if isinstance(processes,dict):processes=[processes]
assert all(row['ProcessId']==88800 for row in processes),'Non-owner Maya exists; refuse overlap'
with socket.socket() as s:s.bind(('127.0.0.1',17556))
manifest=json.loads((QA/'cohort.json').read_text('utf-8'))
for relative,expected in manifest['files'].items():
    actual=QA/'local/MeshScout'/relative
    assert hashlib.sha256(actual.read_bytes()).hexdigest()==expected,relative
source=json.loads((REPO/'p09/P09_FINAL_TEST_ARTIFACTS/source-cohort.json').read_text('utf-8'))
for row in source['files']:
    assert hashlib.sha256((REPO/row['path']).read_bytes()).hexdigest()==row['worktree_sha256'],row['path']
backup_root=Path((ROOT.parent/'final/private/backup-location.txt').read_text('utf-8').strip())
backup=json.loads((backup_root/'manifest-private.json').read_text('utf-8'))
assert backup['backup_verified']
for row in backup['files']:
    path=Path(row['source_private'])
    assert (path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']) if row['exists'] else not path.exists(),row['role']
RUN.mkdir(parents=True)
env=dict(os.environ,MAYA_APP_DIR=str(QA/'maya-profile'),LOCALAPPDATA=str(QA/'local'),MAYA_SKIP_USERSETUP_PY='1',
    MESHSCOUT_MAYA_IMPORT_ROOT=str(QA/'imports'),MESHSCOUT_QA_ROOT=str(QA),MESHSCOUT_QA_RUN=str(RUN),MESHSCOUT_QA_REPO=str(REPO),
    MESHSCOUT_BLENDER_EXE=r'$BLENDER\blender.exe',MAYA_DISABLE_CIP='1',MAYA_DISABLE_CER='1',
    TEMP=str(QA/'temp'),TMP=str(QA/'temp'),BLENDER_USER_RESOURCES=str(QA/'blender-profile'))
code='import runpy;runpy.run_path('+repr((ROOT/'maya_controller.py').as_posix())+')'
command='python('+json.dumps(code)+');'
proc=subprocess.Popen([r'$MAYA\bin\maya.exe','-noAutoloadPlugins','-command',command],env=env,cwd=QA,
    stdout=open(RUN/'maya-stdout.log','w'),stderr=subprocess.STDOUT)
(RUN/'launch.json').write_text(json.dumps({'pid':proc.pid,'time':time.time(),'source_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
    'controller_sha256':hashlib.sha256((ROOT/'maya_controller.py').read_bytes()).hexdigest(),'cohort_verified':True,'installed_paths_unchanged':True,'old_qa_absent':True},indent=2),encoding='utf-8')
print('R1_QA_LAUNCH',args.name,proc.pid)

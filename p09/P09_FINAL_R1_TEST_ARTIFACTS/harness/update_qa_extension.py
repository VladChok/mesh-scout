"""Cold QA Chrome resource update; all six running Maya modules stay byte-identical."""
import hashlib,json,os,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent;REPO=ROOT.parent/'repo';QA=ROOT.parent/'final/private/live-qa';RUN=QA/'r1/cold-b'
old=json.loads((QA/'cohort.json').read_text('utf-8'))
source=json.loads((REPO/'p09/P09_FINAL_TEST_ARTIFACTS/source-cohort.json').read_text('utf-8'))
startup=json.loads((RUN/'startup.json').read_text('utf-8'))
for row in source['files']:
    if '/maya/' not in row['path']:continue
    path=REPO/row['path'];module=path.stem;expected=row['worktree_sha256']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected==startup['modules'][module]
    assert hashlib.sha256((QA/'local/MeshScout/maya'/path.name).read_bytes()).hexdigest()==expected
dest=QA/'local/MeshScout/extension/gpu-hook.js';src=REPO/'p09/payload/extension/gpu-hook.js'
assert hashlib.sha256(dest.read_bytes()).hexdigest()==old['files']['extension/gpu-hook.js']
before=dest.read_bytes();temp=dest.with_name('gpu-hook.js.r1-staged');temp.write_bytes(src.read_bytes());os.replace(temp,dest)
assert dest.read_bytes()==src.read_bytes()
new={}
for path in (REPO/'p09/payload/extension').rglob('*'):
    if path.is_file():
        target=QA/'local/MeshScout/extension'/path.relative_to(REPO/'p09/payload/extension')
        assert target.read_bytes()==path.read_bytes(),path.name
        new['extension/'+path.relative_to(REPO/'p09/payload/extension').as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
for path in (REPO/'p09/payload/maya').glob('*.py'):new['maya/'+path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
(RUN/'gpu-hook-before-r1.js').write_bytes(before)
(RUN/'cohort-after-basic-fix.json').write_text(json.dumps({'time':time.time(),'source_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),'files':new,'maya_file_writes':0,'loaded_maya_modules_byte_identical':True,'qa_extension_resource_writes':1,'primary_installed_writes':0},indent=2),encoding='utf-8')
print('QA_COHORT_VERIFIED_UPDATED',hashlib.sha256(src.read_bytes()).hexdigest())

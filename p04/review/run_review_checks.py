"""Reviewer execution log and byte cohort. Run only under trusted Python with -B."""
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
from datetime import datetime,timezone

HERE=Path(__file__).resolve().parent
P04=HERE.parent
REPO=P04.parent
RELEASE=REPO.parent/'rc02-verified'

def publication_log(raw):
    text=raw.decode('utf8',errors='replace')
    for path,label in [(RELEASE,'<PINNED_RC02>'),(REPO,'<MESH_SCOUT_REPO>')]:
        for spelling in (str(path),path.as_posix()):
            text=re.sub(re.escape(spelling),lambda _:label,text,flags=re.IGNORECASE)
    # Unexpected stack traces may mention interpreter/library paths outside repo.
    text=re.sub(r'[A-Za-z]:[\\/]Users[\\/][^\\/\r\n\s\"\']+', '<USER_HOME>',text,flags=re.IGNORECASE)
    return text.encode('utf8')

def main():
    runs=[]
    commands=[
      ('independent-python',[sys.executable,'-B','-m','unittest','discover','-s',str(HERE),'-p','test_independent_*.py','-v'],26,'reviewer-owned'),
      ('independent-node',['node','--test',str(HERE/'test_independent_extension.cjs')],7,'reviewer-owned'),
      ('pinned-project-regression',[sys.executable,'-B','-m','unittest','discover','-s',str(RELEASE/'maya-toolkit/tests'),'-p','test_forge_project.py','-v'],6,'pinned-RC02-existing'),
    ]
    for name,argv,count,authorship in commands:
        result=subprocess.run(argv,cwd=REPO,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
        published=publication_log(result.stdout)
        path=HERE/(name+'.log');path.write_bytes(published)
        runs.append(dict(name=name,tests=count,authorship=authorship,exit_code=result.returncode,log=path.name,sha256=hashlib.sha256(published).hexdigest(),raw_log_sha256=hashlib.sha256(result.stdout).hexdigest(),publication='LOCAL_PATHS_SANITIZED_RAW_NOT_SAVED'))
    cohort={p.relative_to(REPO).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(P04.rglob('*')) if p.is_file() and 'review' not in p.relative_to(P04).parts and p.suffix in ('.py','.js','.cjs','.md')}
    diff=subprocess.run(['git','diff','--name-only','05b11c68058aa7dd78a948417041cc1b5f502fda','--','p09'],cwd=REPO,capture_output=True,text=True,check=True).stdout
    result=dict(schema='p04-independent-checks/v1',utc=datetime.now(timezone.utc).isoformat(),runs=runs,reviewer_owned_tests=33,independently_executed_existing_RC02_tests=6,all_pass=all(r['exit_code']==0 for r in runs),tracked_p09_diff=diff.splitlines(),source_sha256=cohort)
    (HERE/'checks.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(dict(all_pass=result['all_pass'],runs=runs,tracked_p09_changes=result['tracked_p09_diff']),indent=2))
    return int(not result['all_pass'] or bool(diff))

if __name__=='__main__':raise SystemExit(main())

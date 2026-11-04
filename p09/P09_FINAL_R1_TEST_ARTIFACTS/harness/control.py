import argparse,json,os,re,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent;QA=ROOT.parent/'final/private/live-qa'
p=argparse.ArgumentParser();p.add_argument('session',choices=['cold-a','cold-b']);p.add_argument('action',choices=['snapshot','baseline_a','baseline_b','capture','quit']);p.add_argument('id');a=p.parse_args()
assert re.fullmatch(r'[A-Za-z0-9_-]{1,80}',a.id)
run=QA/'r1'/a.session
launch=json.loads((run/'launch.json').read_text('utf-8'));startup=json.loads((run/'startup.json').read_text('utf-8'))
assert launch['pid']==startup['pid'] and startup['root_checks']
result={'snapshot':'snapshot-'+a.id+'.json','baseline_a':'baseline-a.json','baseline_b':'baseline-accepted.json','capture':a.id+'-capture.json','quit':'quit-request.json'}[a.action]
started=time.time();temp=run/'command.tmp';temp.write_text(json.dumps({'id':a.id,'action':a.action}),encoding='utf-8');os.replace(temp,run/'command.json')
for _ in range(48):
    error=run/('controller-error-'+a.id+'.json')
    if error.exists() and error.stat().st_mtime>=started:
        raise RuntimeError(error.read_text('utf-8'))
    target=run/result
    if target.exists() and target.stat().st_mtime>=started:
        value=json.loads(target.read_text('utf-8'))
        print(json.dumps({k:value.get(k) for k in ('pid','time','fingerprint','baseline_preserved','scene_unchanged_by_capture','mechanism') if k in value}));break
    time.sleep(.25)
else:raise TimeoutError('QA command has no result; do not retry blindly')

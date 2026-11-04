import argparse,json,os,re,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('phase',choices=['old','new']);p.add_argument('action',choices=['snapshot','baseline_a','baseline_b','capture']);p.add_argument('id');a=p.parse_args()
assert re.fullmatch('[A-Za-z0-9_-]{1,70}',a.id)
out=ROOT/a.phase;started=time.time();t=out/'command.tmp';t.write_text(json.dumps({'id':a.id,'action':a.action}),encoding='utf-8');os.replace(t,out/'command.json')
name='snapshot-'+a.id+'.json' if a.action=='snapshot' else a.action+'.json' if a.action.startswith('baseline_') else a.id+'-capture.json'
for _ in range(60):
    err=out/('error-'+a.id+'.json')
    if err.exists() and err.stat().st_mtime>=started:raise RuntimeError(err.read_text('utf-8'))
    target=out/name
    if target.exists() and target.stat().st_mtime>=started:
        d=json.loads(target.read_text('utf-8'));print(json.dumps({k:d.get(k) for k in ('pid','phase','named','modified','nodes','ticks','existing_scene_preserved','outliner') if k in d}));break
    time.sleep(.25)
else:raise TimeoutError('No diagnostic result; do not repeat blindly')

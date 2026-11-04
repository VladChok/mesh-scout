import argparse,json,os,re,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('action',choices=['engine','fixture','send','status','screenshots','quit']);p.add_argument('id');p.add_argument('--engine',choices=['ripper','basic']);p.add_argument('--name',choices=['cube','two-parts','direct']);p.add_argument('--asset',default='R1Asset');p.add_argument('--legacy',action='store_true');p.add_argument('--model',choices=['sample-scene.gltf','sample-triangle.obj','missing-image.glb']);a=p.parse_args()
assert re.fullmatch(r'[A-Za-z0-9_-]{1,80}',a.id)
root=Path(__file__).resolve().parent.parent/'final/private/live-qa/r1/cold-b/browser-v2'
command={'action':a.action,'id':a.id,'clean':not a.legacy,'asset':a.asset}
for key in ('engine','name','model'):
    value=getattr(a,key)
    if value:command[key]=value
assert (root/'startup.json').exists(),'Browser bootstrap not verified'
started=time.time();tmp=root/'command.tmp';tmp.write_text(json.dumps(command),encoding='utf-8');os.replace(tmp,root/'command.json')
for _ in range(100):
    target=root/('result-'+a.id+'.json')
    if target.exists() and target.stat().st_mtime>=started:
        data=json.loads(target.read_text('utf-8'));receipt=data.get('state',{}).get('direct',{}).get('receipt',{}) if data.get('state',{}).get('direct') else {}
        print(json.dumps({'id':a.id,'ok':data['ok'],'text':data.get('text'),'receipt_status':receipt.get('status'),'clean_status':receipt.get('clean_status'),'job_id':receipt.get('job_id'), 'gpu':data.get('gpu'),'ripper':data.get('state',{}).get('catalog',{}).get('result',{}).get('ripper'),'error':data.get('error')},ensure_ascii=True));
        if not data['ok']:raise RuntimeError('Browser action failed; inspect private result')
        break
    time.sleep(.25)
else:raise TimeoutError('Browser command has no result; do not repeat blindly')

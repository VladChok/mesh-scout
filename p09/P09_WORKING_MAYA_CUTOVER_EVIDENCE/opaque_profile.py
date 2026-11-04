"""Hash protected scripts/prefs opaquely; do not copy, execute or publish contents."""
import argparse,hashlib,json,os,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ctx=json.loads((ROOT/'old/launch-env-private.json').read_text('utf-8'));cfg=json.loads((ROOT/'private/controller-config.json').read_text('utf-8'))
sources={'user_prefs':Path(ctx['user_pref_dir_private']),'user_scripts':Path(cfg['user_scripts'])}
owned=set(cfg['candidate_shas']);rows=[]
for role,root in sources.items():
    for base,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if d!='__pycache__' and not Path(base,d).is_symlink() and not (Path(base,d).stat().st_file_attributes&0x400)]
        for name in files:
            p=Path(base,name)
            if p.is_symlink() or p.suffix in ('.pyc','.pyo'):continue
            if role=='user_scripts' and p.parent==root and name in owned:continue
            if '.p097b-stage-' in name:continue
            rows.append({'role':role+'/'+p.relative_to(root).as_posix(),'path_private':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
p=argparse.ArgumentParser();p.add_argument('label');a=p.parse_args()
(ROOT/'private'/('opaque-'+a.label+'.json')).write_text(json.dumps({'at':time.time(),'files':rows},indent=2),encoding='utf-8')
print('OPAQUE_PROTECTED_FILES_HASHED',a.label,len(rows),'CONTENT_NOT_EXPORTED')

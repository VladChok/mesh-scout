from pathlib import Path
import hashlib, json
R=Path(__file__).resolve().parent
B=R.parent/'p033-legacy-undefined/extension'
N=R.parent/'p033-completion/integration/maya'
E=R/'integration/extension'; M=R/'integration/maya'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(B/'recovery-machine-cohort.json')=='8f37a8ff6851a9491eedb8f495d22718bfaaa53ab7a75d004d5041e019ffb72f'
old=json.loads((B/'recovery-machine-cohort.json').read_bytes());new=json.loads(json.dumps(old))
E.mkdir(parents=True,exist_ok=True);M.mkdir(parents=True,exist_ok=True)
for name,pin in old['extensionFiles'].items():
    assert sha(B/name)==pin
    source=R/'review/review-retirement.js' if name=='review-retirement.js' else B/name
    (E/name).write_bytes(source.read_bytes());new['extensionFiles'][name]=sha(E/name)
for name,pin in old['receiverFiles'].items():
    baseline=N/name
    if not baseline.is_file():baseline=R.parent/'p033-completion/native-retirement/deps'/name
    assert sha(baseline)==pin
    source=R/'mesh_scout_receiver.py' if name=='mesh_scout_receiver.py' else baseline
    (M/name).write_bytes(source.read_bytes());new['receiverFiles'][name]=sha(M/name)
assert set(k for k in new['extensionFiles'] if new['extensionFiles'][k]!=old['extensionFiles'][k])=={'review-retirement.js'}
assert set(k for k in new['receiverFiles'] if new['receiverFiles'][k]!=old['receiverFiles'][k])=={'mesh_scout_receiver.py'}
(E/'recovery-machine-cohort.json').write_text(json.dumps(new,indent=2)+'\n',encoding='utf8',newline='\n')
targets=[]
for domain,name,before in [('maya','mesh_scout_receiver.py',N/'mesh_scout_receiver.py'),('extension','review-retirement.js',B/'review-retirement.js'),('extension','recovery-machine-cohort.json',B/'recovery-machine-cohort.json')]:
    targets.append({'domain':domain,'file':name,'operation':'replace','before_sha256':sha(before),'candidate_sha256':sha(R/'integration'/domain/name)})
manifest={'status':'SOURCE_ONLY_NOT_INSTALLED','base_source_commit':'54e7f800a6115ac0c79ef301cad36741dd91ae18','target_count':3,'targets':targets,'cohort_sha256':sha(E/'recovery-machine-cohort.json'),'Maya_restart_required':True,'installed_changes':0,'database_changes':0,'limits':{'embedded_image_bytes':16777216,'glb_upload_bytes':33554432,'texture_axis':4096,'decoded_image_and_aggregate_bytes':67108864},'history':'Exact previous8f37 active grant authenticated without rewriting; current runtime still verified'}
(R/'adoption-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8',newline='\n')
print(json.dumps({'targets':3,'cohort_sha256':manifest['cohort_sha256'],'manifest_sha256':sha(R/'adoption-manifest.json')}))

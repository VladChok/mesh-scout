"""Freeze a separate source-only status diagnostic candidate; no installed access."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'p033-completion/integration/extension';EXT=ROOT/'extension'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
old=BASE/'recovery-machine-cohort.json'
assert sha(old)=='79a874b3b52b3b011ba14fcec2eca1c0477dcfefaa9a8a480603ec2894451dac'
original=json.loads(old.read_text());cohort=json.loads(old.read_text())
changed=('review-retirement.js','recovery-ui.js')
assert len(original['extensionFiles'])==13
for name,expected in original['extensionFiles'].items():
 assert sha(BASE/name)==expected,'BASE_COHORT_DRIFT'
 if name not in changed:
  if not (EXT/name).exists():(EXT/name).write_bytes((BASE/name).read_bytes())
  assert sha(EXT/name)==expected,'UNRELATED_SOURCE_CHANGE'
 else:assert (EXT/name).is_file() and sha(EXT/name)!=expected,'PATCH_NOT_READY'
 cohort['extensionFiles'][name]=sha(EXT/name)
assert cohort['receiverFiles']==original['receiverFiles']
(EXT/'recovery-machine-cohort.json').write_text(json.dumps(cohort,indent=2)+'\n',encoding='utf8',newline='\n')
rows=[{'domain':'extension','file':n,'operation':'replace','before_sha256':sha(BASE/n),'candidate_sha256':sha(EXT/n)} for n in (*changed,'recovery-machine-cohort.json')]
manifest={'status':'SOURCE_ONLY_NOT_INSTALLED','purpose':'Read-only retirement status reasons; no eligibility, payload, HMAC, receiver or operation changes','base_source_commit':'bb82d4c4472ab8ca00a1eeb3316e8493e1b0dbd5','target_count':3,'cohort_sha256':sha(EXT/'recovery-machine-cohort.json'),'targets':rows,'receiver_pins_unchanged':True,'Maya_restart_required':False,'installed_changes':0,'database_changes':0,'rollback':'Extension Off and idle; fresh private backup of exactly three matching before hashes; restore only matching owned candidate files; no IDB changes or status restoration. Existing unknown operations stay HOLD.'}
(ROOT/'adoption-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8',newline='\n')
print(json.dumps({'status':'FROZEN_SOURCE_ONLY','cohortSHA256':manifest['cohort_sha256'],'manifestSHA256':sha(ROOT/'adoption-manifest.json'),'targets':3,'Maya_changes':0}))

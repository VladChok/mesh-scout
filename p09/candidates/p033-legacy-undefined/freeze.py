"""Freeze source-only exact3 legacy-undefined candidate after worker finalization."""
from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parent;B=R.parent/'p033-status-diagnostics/extension';E=R/'extension'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(B/'recovery-machine-cohort.json')=='7608c823645b354262a716da094eded852056f6e85c78d98c996b8f3b8ac122e'
old=json.loads((B/'recovery-machine-cohort.json').read_text());new=json.loads((B/'recovery-machine-cohort.json').read_text())
changed={'review-retirement.js','recovery-ui.js'}
assert len(old['extensionFiles'])==13
for name,pin in old['extensionFiles'].items():
 assert sha(B/name)==pin,'BASE_SOURCE_DRIFT'
 if name not in changed:
  if not (E/name).exists():(E/name).write_bytes((B/name).read_bytes())
  assert sha(E/name)==pin,'UNRELATED_SOURCE_CHANGE'
 else:assert sha(E/name)!=pin,'PATCH_NOT_READY'
 new['extensionFiles'][name]=sha(E/name)
assert new['receiverFiles']==old['receiverFiles']
(E/'recovery-machine-cohort.json').write_text(json.dumps(new,indent=2)+'\n',encoding='utf8',newline='\n')
manifest={'status':'SOURCE_ONLY_NOT_INSTALLED','base_source_commit':'3983bc19d15cde7ea1834d1c99bb20430f4d6bc5','base_installed_report_commit':'f54b5277e11afce51e8c05ff8b69c3077486f773','purpose':'Owner-confirmed preservation of exact legacy own-undefined row without replay; typed representation binding, no claim of payload verification','target_count':3,'cohort_sha256':sha(E/'recovery-machine-cohort.json'),'targets':[{'domain':'extension','file':n,'operation':'replace','before_sha256':sha(B/n),'candidate_sha256':sha(E/n)} for n in ('review-retirement.js','recovery-ui.js','recovery-machine-cohort.json')],'Maya_restart_required':False,'receiver_pins_unchanged':True,'installed_changes':0,'database_changes':0}
(R/'adoption-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8',newline='\n')
print(json.dumps({'status':'FROZEN_SOURCE_ONLY','cohortSHA256':manifest['cohort_sha256'],'manifestSHA256':sha(R/'adoption-manifest.json'),'targets':3}))

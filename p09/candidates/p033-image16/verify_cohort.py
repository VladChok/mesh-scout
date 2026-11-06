from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((R/'adoption-manifest.json').read_bytes())
cohort=R/'integration/extension/recovery-machine-cohort.json'
assert sha(cohort)==manifest['cohort_sha256']
c=json.loads(cohort.read_bytes())
assert len(c['extensionFiles'])==13 and len(c['receiverFiles'])==3
for role,key in [('extension','extensionFiles'),('maya','receiverFiles')]:
    for name,pin in c[key].items():assert sha(R/'integration'/role/name)==pin
assert len(manifest['targets'])==3
assert {(t['domain'],t['file']) for t in manifest['targets']}=={('maya','mesh_scout_receiver.py'),('extension','review-retirement.js'),('extension','recovery-machine-cohort.json')}
for t in manifest['targets']:
    assert t['operation']=='replace' and sha(R/'integration'/t['domain']/t['file'])==t['candidate_sha256']
assert sha(R/'mesh_scout_receiver.py')==sha(R/'integration/maya/mesh_scout_receiver.py')
assert sha(R/'review/review-retirement.js')==sha(R/'integration/extension/review-retirement.js')
print('PASS_EXACT3_CURRENT_COHORT_WITH_BOUNDED_ACTIVE_HISTORY')

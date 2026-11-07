from pathlib import Path
import hashlib,json
r=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
c=json.loads((r/'integration/extension/recovery-machine-cohort.json').read_text())
assert len(c['extensionFiles'])==13
for name,expected in c['extensionFiles'].items():assert sha(r/'integration/extension'/name)==expected,name
for name,expected in c['receiverFiles'].items():
    path=r/('native-retirement/deps' if name=='mesh_scout_maya.py' else 'integration/maya')/name
    assert sha(path)==expected,name
for name in ('mesh_scout_receiver.py','mesh_scout_recovery.py'):
    assert sha(r/'native-retirement'/name)==sha(r/'integration/maya'/name)
assert sha(r/'compat/recovery-machine.js')==sha(r/'integration/extension/recovery-machine.js')
m=json.loads((r/'adoption-manifest.json').read_text())
assert m['cohort_sha256']==sha(r/'integration/extension/recovery-machine-cohort.json')
assert m['target_count']==len(m['targets'])==15
for t in m['targets']:assert sha(r/'integration'/t['domain']/t['file'])==t['candidate_sha256'],t['file']
print('EXACT_COHORT_13_AND_ADOPTION_15_PASS')

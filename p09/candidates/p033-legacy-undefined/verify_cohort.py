from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parent;B=R.parent/'p033-status-diagnostics/extension';E=R/'extension'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
old=json.loads((B/'recovery-machine-cohort.json').read_text());new=json.loads((E/'recovery-machine-cohort.json').read_text());m=json.loads((R/'adoption-manifest.json').read_text())
assert old['receiverFiles']==new['receiverFiles'] and len(new['receiverFiles'])==3
assert set(new['extensionFiles'])==set(old['extensionFiles']) and len(new['extensionFiles'])==13
for n,p in new['extensionFiles'].items():assert sha(E/n)==p,n
assert {n for n,p in new['extensionFiles'].items() if p!=old['extensionFiles'][n]}=={'review-retirement.js','recovery-ui.js'}
assert len(m['targets'])==m['target_count']==3 and not m['Maya_restart_required'] and m['receiver_pins_unchanged']
assert {r['file'] for r in m['targets']}=={'review-retirement.js','recovery-ui.js','recovery-machine-cohort.json'}
for row in m['targets']:assert row['domain']=='extension' and row['operation']=='replace' and sha(B/row['file'])==row['before_sha256'] and sha(E/row['file'])==row['candidate_sha256']
assert m['cohort_sha256']==sha(E/'recovery-machine-cohort.json')
print('PASS_EXACT3_LEGACY_UNDEFINED_COHORT_AND_UNCHANGED_NATIVE_PINS')

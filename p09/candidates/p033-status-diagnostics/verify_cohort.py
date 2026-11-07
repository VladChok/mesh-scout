from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'p033-completion/integration/extension'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
old=json.loads((BASE/'recovery-machine-cohort.json').read_text())
current=json.loads((ROOT/'extension/recovery-machine-cohort.json').read_text())
manifest=json.loads((ROOT/'adoption-manifest.json').read_text())
assert current['format']==old['format']=='mesh-scout-machine-recovery-cohort/v1'
assert current['receiverFiles']==old['receiverFiles'] and len(current['receiverFiles'])==3
assert set(current['extensionFiles'])==set(old['extensionFiles']) and len(current['extensionFiles'])==13
for name,digest in current['extensionFiles'].items():assert sha(ROOT/'extension'/name)==digest,name
assert {n for n,d in current['extensionFiles'].items() if d!=old['extensionFiles'][n]}=={'review-retirement.js','recovery-ui.js'}
assert manifest['target_count']==len(manifest['targets'])==3
assert {x['file'] for x in manifest['targets']}=={'review-retirement.js','recovery-ui.js','recovery-machine-cohort.json'}
for row in manifest['targets']:
 assert row['domain']=='extension' and row['operation']=='replace'
 assert sha(BASE/row['file'])==row['before_sha256'] and sha(ROOT/'extension'/row['file'])==row['candidate_sha256']
assert manifest['cohort_sha256']==sha(ROOT/'extension/recovery-machine-cohort.json')
assert manifest['receiver_pins_unchanged'] and not manifest['Maya_restart_required']
print('PASS_EXACT3_STATUS_CANDIDATE_AND_UNCHANGED_RECEIVER_PINS')

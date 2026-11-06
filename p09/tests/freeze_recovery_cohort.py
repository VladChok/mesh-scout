"""Freeze the recovery source cohort only; does not install or touch a browser."""
import hashlib,json
from pathlib import Path
EXT=Path(__file__).resolve().parents[1]/'payload/extension'
names=['background.js','review-store.js','review-controller.js','recovery-codec.js','recovery-core.js','recovery-ui.js','recovery.html','recovery-probe.py']
data={'format':'mesh-scout-recovery-cohort/v1','files':{n:hashlib.sha256((EXT/n).read_bytes()).hexdigest() for n in names}}
raw=json.dumps(data,separators=(',',':'),sort_keys=True).encode();(EXT/'recovery-cohort.json').write_bytes(raw)
print('RECOVERY_CANDIDATE_SHA256 '+hashlib.sha256(raw).hexdigest())

"""Freeze only source-copy G1 cohort; no installation or historic manifest change."""
import argparse,hashlib,json
from pathlib import Path
P=argparse.ArgumentParser();P.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[2]);A=P.parse_args()
E=('background.js','recovery-core.js','recovery-codec.js','recovery-diagnostics.js','recovery-machine.js','recovery-ui.js','recovery.html','review-store.js','review-controller.js')
M=('mesh_scout_maya.py','mesh_scout_receiver.py','mesh_scout_recovery.py')
def digest(path):
 raw=path.read_bytes()
 if b'\r\n' in raw:raise RuntimeError('COHORT_REQUIRES_CANONICAL_LF_BYTES')
 return hashlib.sha256(raw).hexdigest()
data={'format':'mesh-scout-machine-recovery-cohort/v1','extensionFiles':{n:digest(A.repo/'p09/payload/extension'/n) for n in E},'receiverFiles':{n:digest(A.repo/'p09/payload/maya'/n) for n in M}}
raw=json.dumps(data,sort_keys=True,separators=(',',':'));(A.repo/'p09/payload/extension/recovery-machine-cohort.json').write_text(raw,encoding='utf8',newline='\n');print(hashlib.sha256(raw.encode()).hexdigest())

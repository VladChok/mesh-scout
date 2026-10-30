"""Reproducible source-only packages. Private QA artifacts are never included."""
from pathlib import Path
import hashlib, json, zipfile
ROOT=Path(__file__).resolve().parents[1]
shared=['direct-bridge.js','source-policy.js','package-core.js','zip-store.js','sha256.js']
for name in shared:
    assert (ROOT/'extension'/name).read_bytes()==(ROOT/'extractor-extension'/name).read_bytes(),name
packages=[('MeshScout-v0.7-P07.zip','extension'),('3DExtractor-P06.zip','extractor-extension'),
          ('mesh_scout_blender_bridge_addon.zip','blender/mesh_scout_bridge')]
result=[]
for name,source in packages:
    folder=ROOT/source
    with zipfile.ZipFile(ROOT/name,'w',zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(folder.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and not any(part.startswith('.') for part in p.relative_to(folder).parts):
                info=zipfile.ZipInfo(p.relative_to(folder).as_posix(),date_time=(2026,10,30,0,0,0))
                info.compress_type=zipfile.ZIP_DEFLATED
                archive.writestr(info,p.read_bytes())
    raw=(ROOT/name).read_bytes()
    result.append(dict(path=name,size=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
print(json.dumps(result,indent=2))

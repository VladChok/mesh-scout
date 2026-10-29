"""Verify actual browser/Blender receipts and persistent file bytes, no mock importer."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];E=ROOT/'qa-output'
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
mesh=json.loads((E/'meshscout-run/chrome-receipts.json').read_text())
extractor=json.loads((E/'extractor-receipts.json').read_text())
cases={r.get('label',r.get('filename')):r for r in mesh+extractor}
for label in ['A-glb','B-gltf','B-obj','P06-v13-gltf','P06-disguised-glb','P06-referenced-bin','B-blob','A-reconnect','A-popup-close','textured-triangle.glb']:
    assert cases[label]['receipt']['result']=='PASS',label
assert 'BIN_NEEDS_GLTF_METADATA' in cases['P06-orphan-bin']['text']
assert 'BIN_NEEDS_GLTF_METADATA' in cases['orphan.bin']['text']
assert cases['scene.gltf']['receipt']['result']=='PARTIAL'
checked=0
for case in cases.values():
    receipt=case.get('receipt')
    if not receipt:continue
    root=Path(receipt['originals_dir'])
    for file in receipt['files']:
        assert digest(root/file['path'])==file['sha256'],file['path'];checked+=1
    saved=json.loads((root/'receipt.json').read_text(encoding='utf-8'))
    assert saved['status']=='done'
for label,source in [('A-glb','sample-triangle.glb'),('P06-disguised-glb','disguised.bin'),('textured-triangle.glb','v13/textured-triangle.glb')]:
    assert cases[label]['receipt']['payload_sha256']==digest(ROOT/'demo'/source)
for label,source in [('B-gltf','sample-scene.gltf'),('B-obj','sample-triangle.obj'),('scene.gltf','p06-pbr/scene.gltf')]:
    receipt=cases[label]['receipt'];folder=Path(receipt['originals_dir'])/'assets'
    assert (folder/'originals/model.source').read_bytes()==(ROOT/'demo'/source).read_bytes()
for label,names in [('P06-v13-gltf',['v13/mesh.bin','v13/textures/albedo.png']),('scene.gltf',['p06-pbr/mesh.bin']+['p06-pbr/'+s+'.png' for s in ['base','normal','metal-rough','ao','emissive']])]:
    hashes={f['sha256'] for f in cases[label]['receipt']['files']}
    for name in names:assert digest(ROOT/'demo'/name) in hashes,name
security=json.loads((E/'meshscout-run/chrome-security.json').read_text())
assert security==dict(invalid_token_status=403,website='blocked by CORS/origin',no_direct_downloads=True)
fbx=json.loads((E/'SID-FBX-GUI.json').read_text())
assert fbx['meshes']==10 and fbx['vertices']==17089 and fbx['uv_layers']==4 and fbx['initial_preserved']
assert json.loads((E/'remove-last.json').read_text())['unrelated_preserved']
summary=dict(status='PASS',checked_persistent_files=checked,chrome_cases=len(mesh),extractor_cases=len(extractor),
    fbx=dict(meshes=fbx['meshes'],vertices=fbx['vertices'],uv_layers=fbx['uv_layers']),
    pbr=dict(images=cases['scene.gltf']['receipt']['images'],linked_images=cases['scene.gltf']['receipt']['linked_images'],
             uv_layers=cases['scene.gltf']['receipt']['uv_layers'],warnings=cases['scene.gltf']['receipt']['warnings']))
(E/'P06_EVIDENCE_VERIFIED.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))

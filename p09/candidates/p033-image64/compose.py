"""Compose the bounded Review upload update from verified installed/source files."""
from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parent
installed_ext=Path.home()/"AppData/Local/MeshScout/extension"
installed_maya=Path.home()/"Documents/maya/2026/scripts"
sha=lambda b:hashlib.sha256(b).hexdigest()
base_raw=(root/"baseline/recovery-machine-cohort.json").read_bytes()
baseline=json.loads(base_raw)
new=json.loads(base_raw)
changes=[]
files=("direct-bridge.js","review-controller.js","p03-review-content.js","vendor/webglripper/webglripper.js",
       "recovery-machine.js","review-retirement.js")
for name in files:
    before=(installed_ext/name).read_bytes()
    candidate=(root/"extension"/name).read_bytes()
    assert before!=candidate,name
    changes.append({"domain":"extension","file":name,"before":sha(before),"after":sha(candidate)})
    if name in new["extensionFiles"]:new["extensionFiles"][name]=sha(candidate)
receiver=(root/"backend/mesh_scout_receiver.py").read_bytes()
old_receiver=(installed_maya/"mesh_scout_receiver.py").read_bytes()
assert sha(old_receiver)==baseline["receiverFiles"]["mesh_scout_receiver.py"]
new["receiverFiles"]["mesh_scout_receiver.py"]=sha(receiver)
changes.append({"domain":"maya","file":"mesh_scout_receiver.py","before":sha(old_receiver),"after":sha(receiver)})
cohort=(json.dumps(new,indent=2)+"\n").encode("utf-8")
(root/"extension/recovery-machine-cohort.json").write_bytes(cohort)
changes.append({"domain":"extension","file":"recovery-machine-cohort.json","before":sha(base_raw),"after":sha(cohort)})
assert len(changes)==8
for domain,source_root,key in (("extension",installed_ext,"extensionFiles"),("maya",installed_maya,"receiverFiles")):
    for name,pin in baseline[key].items():assert sha((source_root/name).read_bytes())==pin
report={"schema":"image64-source-proposal/v1","targets":changes,"base_cohort_sha256":sha(base_raw),
        "candidate_cohort_sha256":sha(cohort),"scope":"MAYA_IMAGE64_GLB128_REVIEW_TRANSPORT128",
        "limits":{"encoded_image_mib":64,"glb_mib":128,"axis_px":8192,"decoded_estimate_mib":256,"zip_mib":32,"chunk_kib":256},
        "installed_mutations":0}
(root/"proposal.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"targets":8,"cohort":sha(cohort)}))

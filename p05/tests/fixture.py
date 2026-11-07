"""Owned, deterministic two-panel geometry; all FORGE/receiver fixture records are synthetic."""
from pathlib import Path
import struct
from p05.seal import encode, sha


def model():
    points = [(-2,-1,0),(-1,-1,0),(-2,1,0),(2,-1,0),(2,1,0),(1,-1,0)]
    binary = b"".join(struct.pack("<3f",*p) for p in points)
    doc = {"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0,1]}],
           "nodes":[{"mesh":0,"name":"LeftEye"},{"mesh":1,"name":"RightEye"}],
           "meshes":[{"primitives":[{"attributes":{"POSITION":i}}]} for i in range(2)],
           "buffers":[{"byteLength":len(binary)}],
           "bufferViews":[{"buffer":0,"byteOffset":36*i,"byteLength":36} for i in range(2)],
           "accessors":[{"bufferView":i,"componentType":5126,"count":3,"type":"VEC3"} for i in range(2)]}
    j=encode(doc); j+=b" "*(-len(j)%4)
    return (struct.pack("<4sII",b"glTF",2,28+len(j)+len(binary)) + struct.pack("<I4s",len(j),b"JSON")+j+
        struct.pack("<I4s",len(binary),b"BIN\0")+binary)


def fixture(root, raw=False):
    root=Path(root)
    sid,jid="10000000-0000-4000-8000-000000000001","20000000-0000-4000-8000-000000000002"
    fid="4"*32
    run=root/"runs"/"owned"; original=root/"imports"/jid; reports=root/"jobs"/fid/"inspection"/("3"*32)
    out=root/"generated"
    for p in (run,original,reports/"agent",out): p.mkdir(parents=True)
    gb=model(); gsha=sha(gb)
    selected=dict(session_id=sid,selected_count=2,selected_indices=[0,1])
    result="PARTIAL"
    r=dict(status="done",job_id=jid,rollback={"status":"NOT_REQUIRED"},review_provenance=selected,
           result=result,payload_sha256=gsha,files=[dict(path="payload.glb",size=len(gb),sha256=gsha)],
           clean_maya=not raw)
    if raw:r.update(maya_mode="raw_preserve",raw_delivered=True,raw_status="RAW_IMPORTED_WITH_WARNINGS")
    else:r.update(clean_delivered=True,clean_status="CLEAN_PASS")
    rb=encode(r)
    bind=dict(job_uuid=jid,session_id=sid,selected=selected,source_glb_sha256=gsha,receipt_sha256=sha(rb),
              maya_mode="raw_preserve" if raw else "clean",import_status=r.get("clean_status") or r["raw_status"],
              topology_acceptance="NOT_VERIFIED",import_result=result)
    seal=sha(b"owned-fixture-material"); visual=sha(b"fixture-visual-only")
    ib=encode(dict(status="INSPECTION_ONLY",inputs={"project_source":gsha},material_seal=seal,actions=[],
                   issues_before=[dict(code="RESOURCE_LIMIT")]))
    db=encode(dict(schema="forge-project-diagnostic/1",status="DIAGNOSTIC_VERIFIED",report_sha256=sha(ib),
                   manifest_sha256=visual,source_sha256=gsha,material_seal=seal,source=dict(unit="m",up="y"),
                   eligible_repairs=[],actions=[],asset_acceptance="NOT_VERIFIED"))
    f=dict(status="DIAGNOSTIC_VERIFIED",job_id=fid,inspection_sha256=sha(ib),diagnostic_sha256=sha(db),
           manifest_sha256=visual,source_sha256=gsha,material_seal=seal,eligible_repairs=[],asset_acceptance="NOT_VERIFIED")
    eb=encode(dict(schema="mesh-scout-forge-p04-evidence/v1",binding=bind,forge=f,asset_acceptance="NOT_VERIFIED",
                   mutations=[],repairs=[],exports=[]))
    for path,data in ((run/"evidence.json",eb),(run/"Receiver.json",rb),(original/"receipt.json",rb),
                      (original/"payload.glb",gb),(reports/"agent"/"Agent_Report.json",ib),(reports/"Project_Diagnostic.json",db)):
        path.write_bytes(data)
    return run,original,reports,sha(eb),out

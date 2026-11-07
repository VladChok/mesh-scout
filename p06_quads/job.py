"""Resolve a trusted local P06 handoff, then publish one independently editable eye patch."""
from pathlib import Path
import tempfile
from uuid import uuid4

import numpy as np
from p05.geometry_input import read_parts
from p05.pipeline import checked
from p05.seal import decode, encode, local, pin, read, require, sha
from p06.colors import read_colors
from p06.projection import Camera, render
from p06_guides.job import approved_scopes, releases
from p06_guides.surface import RaySurface
from .bake import bake


GUIDE_RELEASE="fa8fbfc228f09850f0f22d9b4d49ef5cd86e35b1cb9ae626ddf3a8495fe093e3"
INPUT_MIB={"source_glb":32,"guides":2,"guide_manifest":1,"guide_witnesses":64,"native_scene":160,
           "original_texture":32,"native_readback":32,"analysis":64,"maps":192,"sheet_manifest":1,
           "candidates":4,"seeds":1,"semantic_plan":8,"sheet_receipt":1,"proposal":192}


def prerequisite():
    import p06_guides
    root=Path(p06_guides.__file__).resolve().parent
    raw=read(root/"manifest.json",32768)
    require(sha(raw)==GUIDE_RELEASE,"GUIDE_RELEASE")
    for name,digest in decode(raw)["files"].items():
        require(sha(read(root/name,1<<20))==pin(digest),"GUIDE_MODULE")
    return releases()


def read_request(request,request_sha):
    raw=read(request,32768)
    require(sha(raw)==pin(request_sha),"REQUEST_PIN")
    spec=decode(raw)
    require(isinstance(spec,dict) and set(spec)=={"schema","feature","inputs"}
            and spec["schema"]=="quad-authoring-request/v1" and spec["feature"]=="eye_a","FEATURE")
    require(isinstance(spec["inputs"],dict) and set(spec["inputs"])==set(INPUT_MIB),"INPUT_ROLES")
    paths={};digests={};data={}
    for key,limit in INPUT_MIB.items():
        item=spec["inputs"][key]
        require(isinstance(item,dict) and set(item)=={"path","sha256"} and isinstance(item["path"],str)
                and Path(item["path"]).is_absolute(),"INPUT_PATH")
        paths[key]=local(item["path"])
        digests[key]=pin(item["sha256"])
        value=read(paths[key],limit<<20)
        require(sha(value)==digests[key],"INPUT_PIN")
        if key in {"native_scene","original_texture","guide_witnesses"}:
            continue
        data[key]=value if key=="source_glb" else decode(value)
    require(len(set(paths.values()))==len(paths),"INPUT_ALIAS")
    return data,paths,digests


def bind(data, digests):
    old=prerequisite()
    guides=data["guides"]; native=data["native_readback"]; p=data["proposal"]; sem=data["semantic_plan"]
    faces=data["candidates"]; seeds=data["seeds"]; analysis=data["analysis"]; maps=data["maps"]
    sr=data["sheet_receipt"]; subset=guides["snapshot_sha256"]
    gm=data["guide_manifest"]
    require(gm=={"schema":"facial-guide-job/v1","files":{"source.glb":digests["source_glb"],
        "guides.json":digests["guides"],"witnesses.json":digests["guide_witnesses"]}},"GUIDE_PACKET")
    require(guides["schema"]=="facial-guide-curves/v1" and guides["scope"]=="COPY_GUIDES_ONLY"
            and guides["status"]=="GUIDES_VERIFIED" and guides["module_pins"]["guide_source"]==old["guide_source"]
            and guides["module_pins"]["p05"]==old["p05"] and guides["module_pins"]["p06"]==old["p06"]
            and guides["source_sha256"]==digests["source_glb"] and guides["proposal_sha256"]==digests["proposal"]
            and guides["sheet_sha256"]==digests["sheet_manifest"] and guides["witnesses_sha256"]==digests["guide_witnesses"]
            and guides["semantic_plan_sha256"]==digests["semantic_plan"],"GUIDE_BINDING")
    require(native["schema"]=="facial-guide-maya-native/v1" and native["mode"]=="verify"
            and native["maya_api"]==20260300 and native["scene_sha256"]==digests["native_scene"]
            and native["guide_sha256"]==digests["guides"] and native["source_sha256"]==digests["source_glb"]
            and native["proposal_sha256"]==digests["proposal"] and native["mesh"]["resolved_in_package"] is True
            and native["mesh"]["texture_sha256"]==digests["original_texture"],"MAYA_COPY_BINDING")
    require(all(native["maya_placement"][k]==v for k,v in guides["maya_placement"].items()),"PLACEMENT")
    require(analysis["schema"]=="semantic-analysis/v1" and sha(encode(analysis["snapshot"]))==subset
            and analysis["snapshot"]["source_glb_sha256"]==digests["source_glb"]
            and analysis["maps_sha256"]==digests["maps"] and maps["snapshot_sha256"]==subset
            and analysis["snapshot_sha256"]==subset and sem["snapshot_sha256"]==subset
            and sem["analysis_sha256"]==digests["analysis"] and sem["maps_sha256"]==digests["maps"]
            and sem["schema"]=="semantic-plan/v1" and sem["status"]=="ARTIST_DECISIONS_RECORDED","ANALYSIS_BINDING")
    require(data["sheet_manifest"]["schema"]=="facial-review-artifacts/v1"
            and data["sheet_manifest"]["files"]["proposals.json"]==digests["candidates"]
            and faces["schema"]=="facial-review-proposals/v1" and faces["source_glb_sha256"]==digests["source_glb"]
            and faces["analysis_sha256"]==digests["analysis"] and faces["snapshot_sha256"]==subset
            and faces["seeds_sha256"]==digests["seeds"] and seeds["camera"]==guides["review_camera"]
            and seeds["analysis_sha256"]==digests["analysis"] and seeds["snapshot_sha256"]==subset
            and sr["schema"]=="facial-review-receipt/v1" and sr["sheet_manifest_sha256"]==digests["sheet_manifest"]
            and sr["semantic_plan_sha256"]==digests["semantic_plan"] and sr["decisions_sha256"]==sem["decisions_sha256"]
            and sr["seeds_sha256"]==digests["seeds"],"SHEET_BINDING")
    pinned=p["input_pins"]
    require(p["schema"]=="retopo-plan/v1" and p["status"]=="PROPOSAL_REVIEW_REQUIRED"
            and p["snapshot"]==analysis["snapshot"] and p["authorizes_execution"] is False
            and pinned["semantic_plan_sha256"]==digests["semantic_plan"] and pinned["analysis_sha256"]==digests["analysis"]
            and pinned["maps_sha256"]==digests["maps"] and pinned["source_glb_sha256"]==digests["source_glb"]
            and pinned["decisions_sha256"]==sem["decisions_sha256"],"PROPOSAL_BINDING")
    scopes=approved_scopes(faces["candidates"],maps["regions"],p)
    require("eye_a" in scopes,"UNAPPROVED_EYE")
    def select(rows):
        hit=[r for r in rows if r["id"]=="eye_a"]
        require(len(hit)==1,"FEATURE_IDENTITY")
        return hit[0]
    zone=select(faces["candidates"]);mark=select(seeds["marks"])
    require(zone["label"]==mark["label"]=="EYE","EYE_LABEL")
    for span in zone["regions"]:
        matching=[d for d in sem["regions"] if d["region"]==span["region"] and d["faces"]==span["faces"]
                  and d["decision"]=="confirm" and d["label"]=="EYE" and d["loops"]==["eye_loop"]
                  and not d["intentional_asymmetry"] and not d["protect"]]
        require(len(matching)==1,"EYE_DECISION")
    curve=select(guides["curves"]);native_curve=select(native["curves"])
    cvs=np.asarray(curve["cvs_m"],float)
    offset=np.asarray(guides["maya_placement"]["normalization_offset_cm"],float)/100
    measured=np.asarray(native_curve["cvs_m"],float)
    upper=curve["verification"]["continuous_one_sided_distance_upper_m"]
    sampled=curve["verification"]["max_sample_m"]
    require(all(type(v) in (float,int) and np.isfinite(v) for v in (sampled,upper)) and 0<=sampled<=upper<=.0005,
            "GUIDE_TOLERANCE")
    require(curve["degree"]==native_curve["degree"]==3 and curve["form"]==native_curve["form"]=="periodic" and native_curve["editable"] is True
            and 4<=len(cvs)==native_curve["spans"]<=256 and measured.shape==(len(cvs)+3,3)
            and native_curve["knots"]==list(range(-2,len(cvs)+3)) and np.max(np.abs(measured[-3:]-measured[:3]))<2e-10
            and np.max(np.abs(measured[:len(cvs)]+offset-cvs))<2e-7 and native_curve["domain"]==[0.0,float(len(cvs))]
            and curve["verification"]["winding"]==1 and curve["verification"]["approved_faces"]==len(scopes["eye_a"]),
            "NATIVE_GUIDE")
    return mark,curve,scopes["eye_a"]


def require_fitted_surface(metrics):
    names=("max_surface_depth_error_m","normal_angle_area_p95_deg","normal_angle_max_deg")
    require(all(type(metrics.get(k)) in (float,int) and np.isfinite(metrics[k]) and metrics[k]>=0 for k in names),
            "UNMEASURED_SURFACE")
    require(metrics["facets_tested"]>0 and metrics["visible_fragments"]>0 and metrics["uncovered_facets"]==0,
            "FACET_OWNERSHIP")
    require(metrics["max_surface_depth_error_m"]<=.0005, "FACET_DISTANCE")
    require(metrics["normal_angle_area_p95_deg"]<=35 and metrics["normal_angle_max_deg"]<=75,
            "FACET_NORMAL_DIRECTION")


def generate(request,request_sha,out_root,*,check=None):
    from .strip import build_strip
    ck=checked(check,420)
    ck()
    out=local(out_root)
    data,paths,pins=read_request(request,request_sha)
    require(out.is_dir() and not out.is_relative_to(Path(__file__).resolve().parent),"OUTPUT")
    for key in ("native_scene","source_glb","analysis","candidates","proposal","semantic_plan"):
        require(not out.is_relative_to(paths[key].parent),"OUTPUT_OVERLAPS_INPUT")
    mark,curve,approved=bind(data,pins)
    parts=read_parts(data["source_glb"],check=ck)
    mats=read_colors(data["source_glb"],parts)
    camera=Camera(**data["seeds"]["camera"])
    raster=render(parts,mats,camera,check=ck)
    surface=RaySurface(parts,mats,camera,check=ck)
    result=build_strip(parts,mats,camera,raster,mark,curve,approved,check=ck)
    require_fitted_surface(result["metrics"])
    points,quads=result["positions_m"],result["quads"]
    uvs,chart,texture,color_qa=bake(parts,mats,camera,surface,approved,points,quads,check=ck)
    scope_sha=sha(encode(sorted(approved)))
    witnesses={"schema":"eyelid-projection-witnesses/v1","id":"eye_a","approved_faces_sha256":scope_sha,
               "source_sha256":pins["source_glb"],"approved_faces":sorted(approved),"vertex_hits":result["vertex_hits"]}
    wb=encode(witnesses)
    patch={"schema":"semantic-quad-patch/v1","status":"PATCH_VERIFIED","scope":"ONE_EYELID_SEPARATE_MESH","id":"eye_a",
           "source_sha256":pins["source_glb"],"guide_sha256":pins["guides"],"proposal_sha256":pins["proposal"],
           "approved_faces_sha256":scope_sha,"base_scene_sha256":pins["native_scene"],"bake_sha256":sha(texture),
           "witnesses_sha256":sha(wb),"review_request_sha256":request_sha,"uv_chart":chart,
           "maya_placement":data["guides"]["maya_placement"],"geometry_metrics":result["metrics"],
           "sewn_to_head":"NOT_VERIFIED","execution":"SEPARATE_PRIVATE_COPY","mirrored":False,
           **{k:result[k] for k in ("rows","columns","positions_m","quads","view_px","column_parameters","boundary_cycles")},
           "uvs":uvs,"bake_metrics":color_qa}
    content={"patch.json":encode(patch),"bake.png":texture,"witnesses.json":wb}
    def verify_inputs():
        ck()
        for key,path in paths.items():
            require(sha(read(path,INPUT_MIB[key]<<20))==pins[key],"CHANGED_INPUT")
        require(sha(read(request,32768))==request_sha,"CHANGED_REQUEST")
        prerequisite()
    return _publish(out,request_sha,content,ck,verify_inputs)


def _publish(out,request_sha,content,ck,verify_inputs):
    require(set(content)=={"patch.json","bake.png","witnesses.json"} and
            all(isinstance(v,bytes) and len(v)<=64<<20 for v in content.values()),"OUTPUT_LIMIT")
    with tempfile.TemporaryDirectory(prefix=".quad-build-",dir=out) as tmp:
        stage=Path(tmp)/"files"
        stage.mkdir()
        manifest={"schema":"quad-artifacts/v1","input_sha256":request_sha,"files":{}}
        for name,raw in content.items():
            ck()
            (stage/name).write_bytes(raw)
            digest=sha(raw)
            require(sha(read(stage/name,64<<20))==digest,"OUTPUT_READBACK")
            manifest["files"][name]=digest
        manifest_bytes=encode(manifest)
        (stage/"manifest.json").write_bytes(manifest_bytes)
        require(read(stage/"manifest.json",32768)==manifest_bytes,"MANIFEST_READBACK")
        # No half-written result becomes an editable job after a bad input, interruption or stale source.
        verify_inputs()
        target=out/("eyelid-quad-"+uuid4().hex)
        target.mkdir(mode=0o700)
        try:
            stage.rename(target/"data")
        except OSError:
            if not any(target.iterdir()):
                target.rmdir()
            raise
        return target/"data"

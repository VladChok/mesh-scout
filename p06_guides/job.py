"""Create a new guide job from the actual P06 sheet, artist choices and approved source."""
from pathlib import Path
import tempfile
from uuid import uuid4

import numpy as np
import scipy
from p05.geometry_input import read_parts
from p05.pipeline import checked, output_directory
from p05.seal import decode,encode,local,pin,read,require,sealed,sha
from p06 import accepted_p05_pin
from p06.colors import read_colors
from p06.projection import Camera,render
from p06.proposal import propose
from p06.sheet import review_from_sheet
from .fit import fit_band
from .surface import RaySurface


P06_RELEASE="89c1f8692c499b06e373f0e4488b0508052a5fd55f1bd2e0e06d16615bf28fdd"
DISTANCE_LIMIT_M=.0005
DATA_LIMITS={"source.glb":32<<20,"guides.json":2<<20,"witnesses.json":64<<20}


def releases():
    import p06
    folder=Path(p06.__file__).resolve().parent
    m=read(folder/"manifest.json",32768)
    require(sha(m)==P06_RELEASE,"P06_RELEASE")
    for name,digest in decode(m)["files"].items():
        require(sha(read(folder/name,1<<20))==pin(digest),"P06_SOURCE")
    root=Path(__file__).resolve().parent
    files=("__init__.py","path.py","fit.py","surface.py","job.py")
    return {"p05":accepted_p05_pin(),"p06":P06_RELEASE,"guide_source":sha(encode(
            {name:sha(read(root/name,1<<20)) for name in files})),"numpy":np.__version__,"scipy":scipy.__version__}


def approved_scopes(candidates,maps,proposal):
    selected={}
    for region in proposal["regions"]:
        for area in region["confirmed_areas"]:
            key=(region["id"],tuple(area["face_indices"]),area["label"])
            require(key not in selected,"DUPLICATE_AREA")
            selected[key]=area
    result={}
    used=set()
    matched=set()
    for row in candidates:
        rid=row["id"]
        entries=[(s["region"],tuple(s["faces"]),row["label"]) for s in row["regions"]]
        hits=[key in selected for key in entries]
        if not any(hits):
            continue
        require(all(hits),"PARTIAL_AREA")
        refs=set()
        for key in entries:
            area=selected[key]
            loop="eye_loop" if row["label"]=="EYE" else "mouth_loop"
            require(area["requested_loops"]==[loop] and not area["protect"] and not area["intentional_asymmetry"],
                    "LOOP_CONSTRAINT")
            refs.update((maps[key[0]]["part"],index) for index in key[1])
        require(bool(refs) and used.isdisjoint(refs) and rid not in result,"GUIDE_OVERLAP")
        used.update(refs)
        matched.update(entries)
        result[rid]=refs
    require(result and matched==set(selected),"APPROVED_GUIDES")
    return result


def _placement(original, snapshot):
    rec=read(local(original)/"receipt.json",2<<20)
    require(sha(rec)==snapshot["receipt_sha256"],"RECEIPT_PIN")
    if snapshot["mode"]=="raw_preserve":
        return {"mode":"source_world","normalization_offset_cm":[0,0,0]}
    clean=decode(rec)["clean_maya_receipt"]
    require(clean["normalization_mode"]=="bottom_center_static_cm_Y_up" and clean["world_origin"]==[0,0,0],
            "CLEAN_PLACEMENT")
    return {"mode":clean["normalization_mode"],"normalization_offset_cm":clean["normalization_offset_cm"],
            "resulting_bbox_cm":clean["resulting_bbox"]}


def generate(run,original,reports,evidence_sha,out_root,analysis,analysis_sha,seeds,sheet,sheet_sha,
             decisions,semantic,semantic_sha,proposal,proposal_sha,*,check=None):
    ck=checked(check,180)
    base=releases()
    paths=[local(p) for p in (analysis,sheet,seeds,decisions,semantic,proposal)]
    adir,sdir,seed_file,decision_file,semantic_dir,proposal_dir=paths
    out=output_directory(out_root,run,original,reports,(*paths,Path(__file__).resolve().parent))
    files=[(sdir/"manifest.json",sheet_sha,32768),(adir/"analysis.json",analysis_sha,64<<20),
           (semantic_dir/"plan.json",semantic_sha,8<<20),(proposal_dir/"proposal.json",proposal_sha,192<<20)]
    def verify_inputs():
        ck()
        for path,expected,limit in files:
            require(sha(read(path,limit))==pin(expected),"INPUT_PIN")
        require(releases()==base,"MODULE_CHANGED")
    verify_inputs()
    receipt_raw=read(semantic_dir.parent/"sheet-receipt.json",32768)
    receipt=decode(receipt_raw)
    require(receipt["schema"]=="facial-review-receipt/v1" and receipt["sheet_manifest_sha256"]==sheet_sha
            and receipt["semantic_plan_sha256"]==semantic_sha and receipt["analysis_sha256"]==analysis_sha,
            "REVIEW_RECEIPT")
    files.extend([(seed_file,receipt["seeds_sha256"],128<<10),(decision_file,receipt["decisions_sha256"],4<<20)])
    # Preserve every artifact displayed to or recorded for the artist throughout fitting.
    signed_proposal=decode(read(proposal_dir/"proposal.json",192<<20))
    def track_manifest(folder,names,expected=None):
        raw=read(folder/"manifest.json",32768)
        if expected is not None:
            require(sha(raw)==pin(expected),"MANIFEST_PIN")
        entries=decode(raw)["files"]
        require(set(entries)==set(names),"MANIFEST_FILES")
        files.append((folder/"manifest.json",sha(raw),32768))
        files.extend((folder/name,pin(entries[name]),limit) for name,limit in names.items())
        return entries
    hist=signed_proposal["input_pins"]
    track_manifest(adir,{"analysis.json":64<<20,"maps.json":192<<20,"atlas.html":192<<20},
                   hist["analysis_manifest_sha256"])
    track_manifest(sdir,{"review.html":40<<20,"preview.png":10<<20,"proposals.json":4<<20},sheet_sha)
    track_manifest(semantic_dir,{"plan.json":8<<20},hist["semantic_plan_manifest_sha256"])
    pfiles=track_manifest(proposal_dir,{"proposal.json":192<<20})
    require(pfiles["proposal.json"]==proposal_sha,"PROPOSAL_PIN")
    binding=read(semantic_dir.parent/"binding.json",32768)
    require(decode(binding)=={"semantic-plan/plan.json":semantic_sha,
            "semantic-plan/manifest.json":hist["semantic_plan_manifest_sha256"],
            "sheet-receipt.json":sha(receipt_raw)},"REVIEW_BINDING")
    files.extend([(semantic_dir.parent/"sheet-receipt.json",sha(receipt_raw),32768),
                  (semantic_dir.parent/"binding.json",sha(binding),32768)])
    verify_inputs()
    source,snapshot,_=sealed(run,original,reports,evidence_sha)
    placement=_placement(original,snapshot)
    with tempfile.TemporaryDirectory(prefix=".building-guides-",dir=out) as temp:
        stage=Path(temp)
        rebuilt_semantic=review_from_sheet(run,original,reports,evidence_sha,stage,analysis,analysis_sha,
                              seeds,sheet,sheet_sha,decisions,check=ck)
        require(read(rebuilt_semantic/"plan.json",8<<20)==read(semantic_dir/"plan.json",8<<20)
                and read(rebuilt_semantic.parent/"sheet-receipt.json",32768)==encode(receipt),"REVIEW_REPRODUCTION")
        reproduced=propose(run,original,reports,evidence_sha,stage,analysis,analysis_sha,decisions,
                           semantic,semantic_sha,check=ck)
        proof_bytes=read(reproduced/"proposal.json",192<<20)
        require(sha(proof_bytes)==proposal_sha and read(proposal_dir/"proposal.json",192<<20)==proof_bytes,
                "PROPOSAL_REPRODUCTION")
        record=decode(proof_bytes)
        manifest=decode(read(sdir/"manifest.json",32768))
        raw_sheet=read(sdir/"proposals.json",4<<20)
        require(sha(raw_sheet)==manifest["files"]["proposals.json"],"SHEET_AREAS")
        description=decode(raw_sheet)
        maps_raw=read(adir/"maps.json",192<<20)
        require(sha(maps_raw)==record["input_pins"]["maps_sha256"] and description["source_glb_sha256"]==sha(source),
                "SOURCE_MAP")
        scopes=approved_scopes(description["candidates"],decode(maps_raw)["regions"],record)
        spec=decode(read(seed_file,128<<10))
        camera=Camera(**spec["camera"])
        parts=read_parts(source,check=ck)
        materials=read_colors(source,parts)
        raster=render(parts,materials,camera,check=ck)
        indexed=RaySurface(parts,materials,camera,check=ck)
        curves=[]
        witnesses={}
        for mark in spec["marks"]:
            key=mark["id"]
            if key in scopes:
                curve=fit_band(indexed,camera,raster,mark,scopes[key],max_distance_m=DISTANCE_LIMIT_M,check=ck)
                witnesses[key]=curve.pop("witnesses")
                curves.append(curve)
        require(len(curves)==len(scopes),"GUIDE_INVENTORY")
        wb=encode({"schema":"guide-surface-witnesses/v1","source_sha256":sha(source),
                   "proposal_sha256":proposal_sha,"samples":witnesses})
        definition={"schema":"facial-guide-curves/v1","source_sha256":sha(source),"status":"GUIDES_VERIFIED",
              "scope":"COPY_GUIDES_ONLY","proposal_sha256":proposal_sha,"semantic_plan_sha256":semantic_sha,
              "sheet_sha256":sheet_sha,"snapshot_sha256":sha(encode(snapshot)),"receipt_sha256":snapshot["receipt_sha256"],
              "maya_placement":placement,"review_camera":spec["camera"],"module_pins":base,
              "witnesses_sha256":sha(wb),"curves":curves}
        data={"source.glb":source,"guides.json":encode(definition),"witnesses.json":wb}
        pack=stage/"pack"
        pack.mkdir()
        for name,value in data.items():
            require(len(value)<=DATA_LIMITS[name],"GUIDE_FILE_SIZE")
            (pack/name).write_bytes(value)
            require(sha(read(pack/name,DATA_LIMITS[name]))==sha(value),"OUTPUT_HASH")
        (pack/"manifest.json").write_bytes(encode({"schema":"facial-guide-job/v1","files":{k:sha(v) for k,v in data.items()}}))
        verify_inputs()
        require(sealed(run,original,reports,evidence_sha)[1]==snapshot,"CHANGED_INPUT")
        # Reserve an unused name first. The single final rename makes the complete packet visible.
        target=out/("guide-job-"+uuid4().hex)
        target.mkdir(mode=0o700)
        try:
            pack.rename(target/"data")
        except OSError:
            if not any(target.iterdir()):
                target.rmdir()
            raise
        return target/"data"

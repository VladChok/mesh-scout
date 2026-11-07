"""Prepare three visible facial hypotheses for artist review against the accepted P05 analysis."""
from collections import defaultdict
import io
from pathlib import Path
import tempfile
from uuid import uuid4
import os

import numpy as np
import PIL
from PIL import Image
from p05.pipeline import checked, compute, output_directory, profile, review_plan
from p05.seal import decode, encode, local, pin, read, require, sealed, sha
from . import accepted_p05_pin
from .colors import read_colors
from .projection import Camera, mask_for, pick, png, render
from .review_page import render_review

PALETTE={"eye_a":(61,219,196),"eye_b":(255,182,74),"mouth":(237,116,158)}
LABELS={"eye_a":"EYE","eye_b":"EYE","mouth":"MOUTH"}
LIMITS={"review.html":40 << 20,"preview.png":10 << 20,"proposals.json":4 << 20}


def _producer():
    root=Path(__file__).resolve().parent
    names=("__init__.py","sheet.py","colors.py","projection.py","review_page.py","reviewer.js")
    hashes={name:sha(read(root/name,1<<20)) for name in names}
    return {"source_sha256":sha(encode(hashes)),"files":hashes,
            "numpy":np.__version__,"Pillow":PIL.__version__}


def _read_analysis(directory, analysis_sha):
    path=local(directory)
    raw=read(path/"analysis.json",64 << 20)
    require(sha(raw)==pin(analysis_sha),"ANALYSIS_PIN")
    report=decode(raw)
    maps=read(path/"maps.json",192 << 20)
    require(sha(maps)==pin(report["maps_sha256"]),"MAP_PIN")
    manifest=decode(read(path/"manifest.json",32768))
    require(manifest["schema"]=="semantic-artifacts/v1" and set(manifest["files"])=={"analysis.json","maps.json","atlas.html"}
            and manifest["files"]["analysis.json"]==analysis_sha and manifest["files"]["maps.json"]==sha(maps)
            and manifest["files"]["atlas.html"]==sha(read(path/"atlas.html",192 << 20)),"P05_MANIFEST")
    return report,maps


def _regions_by_face(maps):
    result={}
    for region,group in maps["regions"].items():
        for face in group["face_indices"]:
            key=(group["part"],face)
            require(key not in result,"DUPLICATE_SOURCE_FACE")
            result[key]=region
    return result


def _render(parts,colors,maps,spec,check):
    view=spec["camera"]
    require(isinstance(view,dict) and set(view)=={"direction","bounds","width","height"},"CAMERA")
    camera=Camera(**view)
    marks=spec["marks"]
    require(isinstance(marks,list) and 1<=len(marks)<=3,"MARKS")
    ids=[m["id"] for m in marks]
    require(len(set(ids))==len(ids) and all(i in LABELS for i in ids),"MARK_IDS")
    raster=render(parts,colors,camera,check=check)
    membership=_regions_by_face(maps)
    used=set()
    candidates=[]
    overlay=Image.fromarray(raster.rgb).convert("RGBA")
    rows=[]
    for m in marks:
        check()
        require(isinstance(m,dict) and set(m)=={"id","title","label","polygon","holes","min_fraction"}
                and m["label"]==LABELS[m["id"]],"MARK_FIELDS")
        faces=pick(raster,m["polygon"],holes=m["holes"],min_fraction=m["min_fraction"])
        require(faces and faces.issubset(membership) and faces.isdisjoint(used),"MARK_EMPTY_OVERLAP_OR_INVALID")
        used.update(faces)
        grouped=defaultdict(list)
        for face in sorted(faces):
            grouped[membership[face]].append(face[1])
        regions=[{"region":k,"faces":v} for k,v in sorted(grouped.items())]
        mask=mask_for(raster,faces,PALETTE[m["id"]])
        with Image.open(io.BytesIO(mask)) as layer:
            num_pixels=int(np.count_nonzero(np.asarray(layer)[:,:,3]))
            overlay.alpha_composite(layer)
        row={"id":m["id"],"title":m["title"],"label":m["label"],"regions":regions}
        candidates.append({**row,"mask_png":mask})
        rows.append({**row,"triangle_count":len(faces),"visible_pixels":num_pixels,"mask_sha256":sha(mask)})
    rgb=png(raster.rgb)
    page=render_review(rgb,candidates,spec["analysis_sha256"],spec["snapshot_sha256"])
    return page,png(np.asarray(overlay.convert("RGB"))),rows,sha(rgb)


def sheet_contents(run,original,reports,evidence_sha,analysis,analysis_sha,seeds,check):
    module=accepted_p05_pin()
    producer=_producer()
    seed_raw=read(seeds,128 << 10)
    spec=decode(seed_raw)
    require(isinstance(spec,dict) and set(spec)=={"schema","analysis_sha256","snapshot_sha256","camera","marks"}
            and spec["schema"]=="facial-projection-seeds/v1" and spec["analysis_sha256"]==pin(analysis_sha),"SEED_BINDING")
    report,maps_raw=_read_analysis(analysis,analysis_sha)
    raw,snap,upstream=sealed(run,original,reports,evidence_sha)
    require(report["snapshot"]==snap and spec["snapshot_sha256"]==report["snapshot_sha256"]==sha(encode(snap)),"SOURCE_BINDING")
    prof,profile_sha=profile()
    parts,_,maps,ab,mb=compute(raw,snap,upstream,prof,profile_sha,module,check)
    require(sha(ab)==analysis_sha and mb==maps_raw,"P05_REPRODUCTION")
    page,picture,rows,front_sha=_render(parts,read_colors(raw,parts),maps,spec,check)
    review={"schema":"facial-review-proposals/v1","status":"AWAITING_ARTIST",
            "analysis_sha256":analysis_sha,"snapshot_sha256":spec["snapshot_sha256"],
            "source_glb_sha256":snap["source_glb_sha256"],"evidence_sha256":evidence_sha,
            "p05_release_sha256":module,"seeds_sha256":sha(seed_raw),"front_sha256":front_sha,
            "visible_face_policy":"front-most unambiguous pixel centers; whole in-frame triangles; explicit hole exclusions",
            "candidates":rows,"producer":producer,"symmetry":[],"artist_decisions":[],"authorizes_execution":False}
    require(sealed(run,original,reports,evidence_sha)[1]==snap and accepted_p05_pin()==module and
            read(seeds,128 << 10)==seed_raw and _producer()==producer,"CHANGED_INPUT")
    return {"review.html":page,"preview.png":picture,"proposals.json":encode(review)}


def prepare(run,original,reports,evidence_sha,out_root,analysis,analysis_sha,seeds,*,check=None):
    ck=checked(check,45)
    root=output_directory(out_root,run,original,reports,(local(analysis),local(seeds),Path(__file__).resolve().parent))
    contents=sheet_contents(run,original,reports,evidence_sha,analysis,analysis_sha,seeds,ck)
    require(all(len(data)<=LIMITS[k] for k,data in contents.items()),"SHEET_LIMIT")
    manifest=encode({"schema":"facial-review-artifacts/v1","files":{k:sha(v) for k,v in contents.items()}})
    target=root/("face-review-"+uuid4().hex)
    target.mkdir(mode=0o700)
    identity=target.stat()
    own=[]
    try:
        for k,data in (*contents.items(),("manifest.json",manifest)):
            ck()
            path=local(target)/k
            with path.open("xb") as stream:
                own.append((path,os.fstat(stream.fileno())))
                stream.write(data)
            require(read(path,len(data))==data,"SHEET_WRITE")
        return target
    except (Exception,KeyboardInterrupt):
        for p,ident in reversed(own):
            if p.exists() and os.path.samestat(ident,local(p).stat()):
                p.unlink()
        if target.exists() and os.path.samestat(identity,local(target).stat()) and not any(target.iterdir()):
            target.rmdir()
        raise


def check_choices(review,decisions):
    require(isinstance(decisions,dict) and set(decisions)=={"schema","analysis_sha256","snapshot_sha256","regions","symmetry"}
            and decisions["schema"]=="semantic-decisions/v1" and decisions["symmetry"]==[]
            and all(decisions[k]==review[k] for k in ("analysis_sha256","snapshot_sha256")), "CHOICES_BINDING")
    rows=decisions["regions"]
    require(isinstance(rows,list) and 0<len(rows)<=4096,"CHOICES")
    # An individual proposal may span several P05 components. A change of opinion applies to all of its faces.
    actual={encode(r) for r in rows}
    require(len(actual)==len(rows),"DUPLICATE_DECISION")
    covered=set()
    for candidate in review["candidates"]:
        label=candidate["label"]
        accepted_groups=0
        for choice in ("confirm","reject"):
            loops=(["eye_loop" if label=="EYE" else "mouth_loop"] if choice=="confirm" else [])
            expect={encode(dict(**scope,label=label,decision=choice,protect=False,intentional_asymmetry=False,loops=loops))
                    for scope in candidate["regions"]}
            if expect&actual:
                require(expect<=actual,"PARTIAL_CANDIDATE")
                covered.update(expect)
                accepted_groups+=1
        require(accepted_groups<=1,"CONFLICTING_CHOICES")
    require(covered==actual,"UNSHOWN_CHOICE")


def review_from_sheet(run,original,reports,evidence_sha,out_root,analysis,analysis_sha,seeds,sheet,sheet_sha,decisions,*,check=None):
    """Reproduce the private view before handing actual choices to the existing P05 reviewer."""
    ck=checked(check,45)
    folder=local(sheet)
    out=output_directory(out_root,run,original,reports,(folder,local(analysis),Path(__file__).resolve().parent))
    contents=sheet_contents(run,original,reports,evidence_sha,analysis,analysis_sha,seeds,ck)
    review=decode(contents["proposals.json"])
    expected_manifest={"schema":"facial-review-artifacts/v1","files":{k:sha(v) for k,v in contents.items()}}
    def verify_sheet():
        ck()
        mf=read(folder/"manifest.json",32768)
        require(sha(mf)==pin(sheet_sha) and decode(mf)==expected_manifest,"SHEET_PIN")
        for k,data in contents.items():
            require(read(folder/k,LIMITS[k])==data,"SHEET_REPRODUCTION")
        require(sha(read(seeds,128<<10))==review["seeds_sha256"],"CHANGED_SEEDS")
        require(_producer()==review["producer"],"CHANGED_PRODUCER")
    verify_sheet()
    decision_bytes=read(decisions,4 << 20)
    check_choices(review,decode(decision_bytes))
    # Stage the semantic plan and its review receipt together. A failed or interrupted
    # reproduction must never expose an approved plan in the output directory.
    with tempfile.TemporaryDirectory(prefix="choice-input-",dir=out) as temp:
        stage=Path(temp)
        path=stage/"choices.json"
        path.write_bytes(decision_bytes)
        semantic=review_plan(run,original,reports,evidence_sha,stage,analysis,analysis_sha,path,check=ck)
        bundle=stage/"bound"
        bundle.mkdir()
        semantic.rename(bundle/"semantic-plan")
        plan_pin=sha(read(bundle/"semantic-plan"/"plan.json",8<<20))
        receipt=encode({"schema":"facial-review-receipt/v1","sheet_manifest_sha256":sheet_sha,
                        "seeds_sha256":review["seeds_sha256"],"analysis_sha256":analysis_sha,
                        "snapshot_sha256":review["snapshot_sha256"],"decisions_sha256":sha(decision_bytes),
                        "semantic_plan_sha256":plan_pin,"authorizes_execution":False})
        (bundle/"sheet-receipt.json").write_bytes(receipt)
        (bundle/"binding.json").write_bytes(encode({"semantic-plan/plan.json":plan_pin,
                             "semantic-plan/manifest.json":sha(read(bundle/"semantic-plan"/"manifest.json",32768)),
                             "sheet-receipt.json":sha(receipt)}))
        verify_sheet()
        require(sealed(run,original,reports,evidence_sha)[1]==decode(read(bundle/"semantic-plan"/"plan.json",8<<20))["snapshot"]
                and read(decisions,4<<20)==decision_bytes,"CHANGED_INPUT")
        target=out/("artist-review-"+uuid4().hex)
        target.mkdir(mode=0o700)
        try:
            bundle.rename(target/"result")
        except OSError:
            if not any(target.iterdir()):
                target.rmdir()
            raise
        return target/"result"/"semantic-plan"

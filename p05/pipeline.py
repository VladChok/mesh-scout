"""Two separately invocable offline operations. Neither talks to Maya, Chrome or FORGE."""
from pathlib import Path
import time
from uuid import uuid4

from .atlas import render
from .geometry import analyze_geometry
from .geometry_input import read_parts
from .seal import decode, encode, local, package_pin, pin, read, require, sealed, sha
from .semantics import annotate, artist_plan
from .surface_symmetry import surface_candidates


def profile():
    data = read(Path(__file__).with_name("contract.json"), 32768)
    return decode(data), sha(data)


def checked(external, seconds):
    end = time.monotonic() + seconds
    def check():
        if external is not None:
            external()
        require(time.monotonic() <= end, "TIMEOUT")
    return check


def output_directory(root, run, original, reports, others=()):
    root = local(root)
    require(root.is_dir(), "OUTPUT_ROOT")
    reserved = [local(run).parent, local(original).parent, local(reports).parents[2],
                Path(__file__).resolve().parent, *others]
    require(all(root != src and not root.is_relative_to(src) for src in reserved), "OUTPUT_OVERLAPS_INPUT")
    return root


def publish(root, content, check):
    require(all(len(data) <= 192 << 20 for data in content.values()), "OUTPUT_LIMIT")
    manifest = encode(dict(schema="semantic-artifacts/v1", files={k:sha(v) for k,v in content.items()}))
    check()
    target = local(root) / ("semantic-" + uuid4().hex)
    target.mkdir(mode=0o700)  # exclusively claim this path; never reuse or replace an existing job
    created = []
    try:
        for name, raw in (*content.items(), ("manifest.json",manifest)):
            check()
            path = local(target) / name
            with path.open("xb") as stream:
                created.append(path)
                stream.write(raw)
            require(sha(read(path, len(raw))) == sha(raw), "PUBLISHED_BYTES")
        return target
    except (Exception, KeyboardInterrupt):
        # Only our own fixed, newly-created artifacts; the manifest is the completion marker.
        for p in reversed(created):
            if p.is_file() and not p.is_symlink():
                p.unlink()
        target.rmdir()
        raise


def compute(data, snapshot, upstream, prof, profile_sha, module_sha, check):
    check()
    parts = read_parts(data, check=check)
    structure, maps = analyze_geometry(parts, check=check)
    require(bool(structure["regions"]), "NO_MEASURABLE_SURFACE")
    structure["surface_support"] = surface_candidates(parts, maps["regions"], check=check)
    annotate(parts, structure, maps)
    check()
    ss = sha(encode(snapshot))
    maps = {**maps, "schema":"semantic-maps/v1", "snapshot_sha256":ss}
    mb = encode(maps)
    require(len(mb) <= 192 << 20, "MAP_LIMIT")
    analysis = dict(schema="semantic-analysis/v1", status="READ_ONLY_ANALYSIS",
                    snapshot=snapshot, snapshot_sha256=ss, profile_sha256=profile_sha, module_sha256=module_sha,
                    structure=structure, maps_sha256=sha(mb), forge=upstream,
                    measurements=dict(parts=len(parts), accessor_vertices=sum(len(p["positions"]) for p in parts),
                                      indexed_triangles=sum(len(p["triangles"]) for p in parts)),
                    constraints=prof["default_constraints"], anatomical_acceptance="ARTIST_REVIEW_REQUIRED",
                    deformation="NOT_VERIFIED", original_quads="NOT_INFERRED", geometry_mutations=[])
    ab = encode(analysis)
    require(len(ab) <= 64 << 20, "ANALYSIS_LIMIT")
    return parts, analysis, maps, ab, mb


def analyze(run, original, reports, evidence_sha, out_root, *, check=None):
    prof, profile_sha = profile()
    ck = checked(check, prof["limits"]["seconds"])
    ck()
    out = output_directory(out_root, run, original, reports)
    module = package_pin()
    data, snapshot, upstream = sealed(run, original, reports, evidence_sha)
    parts, analysis, maps, ab, mb = compute(data, snapshot, upstream, prof, profile_sha, module, ck)
    page = render(parts, analysis, maps, sha(ab), prof, ck)
    ck()
    require(sealed(run, original, reports, evidence_sha)[1] == snapshot and package_pin() == module,
            "CHANGED_INPUT")
    return publish(out, {"analysis.json":ab,"maps.json":mb,"atlas.html":page}, ck)


def review_plan(run, original, reports, evidence_sha, out_root, analysis, analysis_sha, decisions, *, check=None):
    prof, profile_sha = profile()
    ck = checked(check, prof["limits"]["seconds"])
    ck()
    folder = local(analysis)
    out = output_directory(out_root, run, original, reports, (folder,))
    # Analysis pin and P04 evidence pin are independent trusted dispatcher inputs.
    data, snap, upstream = sealed(run, original, reports, evidence_sha)
    module = package_pin()
    manifest = decode(read(folder / "manifest.json", 32768))
    require(manifest["schema"] == "semantic-artifacts/v1" and
            set(manifest["files"]) == {"analysis.json","maps.json","atlas.html"}, "ANALYSIS_MANIFEST")
    ab = read(folder / "analysis.json", 64 << 20)
    require(sha(ab) == pin(analysis_sha) == manifest["files"]["analysis.json"], "ANALYSIS_PIN")
    a = decode(ab)
    require(a["schema"] == "semantic-analysis/v1" and a["snapshot"] == snap and
            a["snapshot_sha256"] == sha(encode(snap)) and a["module_sha256"] == module
            and a["profile_sha256"] == profile_sha, "ANALYSIS_BINDING")
    mb = read(folder / "maps.json", 192 << 20)
    require(sha(mb) == pin(a["maps_sha256"]) == manifest["files"]["maps.json"], "MAP_PIN")
    # Reproduce the geometry before accepting a claim about an anatomical region or mirrored pair.
    parts, actual, maps, ab2, mb2 = compute(data, snap, upstream, prof, profile_sha, module, ck)
    require(ab2 == ab and mb2 == mb, "ANALYSIS_REPRODUCTION")
    del ab2, mb2, mb
    atlas_pin = sha(render(parts, actual, maps, analysis_sha, prof, ck))
    require(sha(read(folder / "atlas.html", 192 << 20)) == atlas_pin == manifest["files"]["atlas.html"],
            "ATLAS_PIN")
    dr = read(decisions, 4 << 20)
    plan = artist_plan(actual, maps, decode(dr), analysis_sha, prof, check=ck)
    plan["decisions_sha256"] = sha(dr)
    ck()
    require(sealed(run, original, reports, evidence_sha)[1] == snap and package_pin() == module
            and read(decisions, 4 << 20) == dr and sha(read(folder / "atlas.html",192 << 20)) == atlas_pin
            and sha(read(folder / "analysis.json",64 << 20)) == analysis_sha
            and sha(read(folder / "maps.json",192 << 20)) == actual["maps_sha256"], "CHANGED_INPUT")
    return publish(out, {"plan.json":encode(plan)}, ck)

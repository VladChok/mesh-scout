"""Verify a completed P04 job. Only the local dispatcher supplies paths and the evidence pin."""
import hashlib
import json
import math
import os
import re
import stat
from pathlib import Path
from uuid import UUID


def require(test, code):
    if not test:
        raise ValueError("HOLD_" + code)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":")).encode("ascii")


def decode(data):
    def unique(pairs):
        out = dict(pairs)
        require(len(out) == len(pairs), "DUPLICATE_KEY")
        return out
    def bad(_):
        raise ValueError("HOLD_NONFINITE")
    def finite(s):
        n = float(s)
        require(math.isfinite(n), "NONFINITE")
        return n
    return json.loads(data, object_pairs_hook=unique, parse_constant=bad, parse_float=finite)


def pin(s):
    require(isinstance(s, str) and re.fullmatch("[0-9a-f]{64}", s), "PIN")
    return s


def local(path):
    p = Path(path).absolute()
    require(not str(p).startswith(("//", chr(92)*2)) and ".." not in p.parts
            and not any(":" in part for part in p.parts[1:]), "LOCAL_PATH")
    for ancestor in (*reversed(p.parents), p):
        info = ancestor.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not (getattr(info, "st_file_attributes", 0) & 0x400),
                "LOCAL_PATH")
    require(p.resolve() == p, "LOCAL_PATH")
    return p


def read(path, limit):
    p = local(path)
    before = p.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "FILE_LIMIT")
    with p.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino), "CHANGED_FILE")
        if os.name == "nt":
            import ctypes
            import msvcrt
            from ctypes import wintypes
            name = ctypes.WinDLL("kernel32", use_last_error=True).GetFinalPathNameByHandleW
            name.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
            name.restype = wintypes.DWORD
            buf = ctypes.create_unicode_buffer(32768)
            n = name(msvcrt.get_osfhandle(stream.fileno()), buf, len(buf), 0)
            require(0 < n < len(buf) and buf.value.startswith(chr(92)*2 + "?" + chr(92))
                    and Path(buf.value[4:]) == p, "LOCAL_PATH")
        elif Path("/proc/self/fd").is_dir():
            require(Path(os.readlink("/proc/self/fd/" + str(stream.fileno()))) == p, "LOCAL_PATH")
        data = stream.read(limit + 1)
        end = os.fstat(stream.fileno())
    again = local(p).stat()
    require(len(data) == opened.st_size <= limit and
            (opened.st_size, opened.st_mtime_ns) == (end.st_size, end.st_mtime_ns) and
            (again.st_dev, again.st_ino, again.st_mtime_ns) == (end.st_dev, end.st_ino, end.st_mtime_ns),
            "CHANGED_FILE")
    return data


def package_pin():
    """The caller trusts this installed/source module, not a manifest supplied by an asset."""
    root = Path(__file__).resolve().parent
    data = read(root / "manifest.json", 32768)
    manifest = decode(data)
    require(manifest["schema"] == "semantic-module/v1" and manifest["version"] == "0.1.0", "MODULE")
    files = ("__init__.py", "__main__.py", "seal.py", "geometry_input.py", "geometry.py",
             "semantics.py", "surface_symmetry.py","pipeline.py", "forge_handoff.py", "atlas.py", "viewer.js", "contract.json", "schemas.json")
    require(set(manifest["files"]) == set(files), "MODULE_FILES")
    for name in files:
        require(sha(read(root / name, 1024*1024)) == pin(manifest["files"][name]), "MODULE_PIN")
    return sha(data)


def sealed(run, original, reports, evidence_sha):
    run, original, reports = map(local, (run, original, reports))
    eraw = read(run / "evidence.json", 4 << 20)
    require(sha(eraw) == pin(evidence_sha), "EVIDENCE_PIN")
    e = decode(eraw)
    require(e["schema"] == "mesh-scout-forge-p04-evidence/v1" and
            e["asset_acceptance"] == "NOT_VERIFIED" and
            all(e[k] == [] for k in ("mutations", "repairs", "exports")), "EVIDENCE_SCOPE")
    b, f = e["binding"], e["forge"]
    jid, forgeid = b["job_uuid"], f["job_id"]
    require(str(UUID(jid)) == jid == original.name and str(UUID(b["session_id"])) == b["session_id"]
            and re.fullmatch("[0-9a-f]{32}", forgeid)
            and re.fullmatch("[0-9a-f]{32}", reports.name) and reports.parent.name == "inspection"
            and reports.parent.parent.name == forgeid, "JOB")
    # Ignore file paths and all callable/URL-looking fields inside the records.
    rb = read(original / "receipt.json", 2 << 20)
    require(sha(rb) == pin(b["receipt_sha256"]) and rb == read(run / "Receiver.json", 2 << 20),
            "RECEIPT_PIN")
    r = decode(rb)
    require(r["status"] == "done" and r["rollback"]["status"] == "NOT_REQUIRED" and r["job_id"] == jid
            and r["review_provenance"] == b["selected"] and b["selected"]["session_id"] == b["session_id"]
            and r["result"] == b["import_result"] and r["result"] in ("PASS","PARTIAL")
            and b["topology_acceptance"] == "NOT_VERIFIED",
            "RECEIPT_BINDING")
    mode = b["maya_mode"]
    clean = (mode == "clean" and r.get("maya_mode") in (None, "clean") and r.get("clean_maya") is True and r.get("clean_delivered") is True
             and r.get("clean_status") == b["import_status"] == "CLEAN_PASS" and not r.get("raw_status"))
    raw = (mode == r.get("maya_mode") == "raw_preserve" and not r.get("clean_maya") and r.get("clean_delivered") is not True
           and r.get("raw_delivered") is True and r.get("raw_status") == b["import_status"] == "RAW_IMPORTED_WITH_WARNINGS")
    require(clean or raw, "TERMINAL")
    glb = read(original / "payload.glb", 32 << 20)
    source = sha(glb)
    require(source == pin(b["source_glb_sha256"]) == r["payload_sha256"] == f["source_sha256"] and
            r["files"] == [dict(path="payload.glb", size=len(glb), sha256=source)], "SOURCE_PIN")
    ib = read(reports / "agent" / "Agent_Report.json", 8 << 20)
    db = read(reports / "Project_Diagnostic.json", 8 << 20)
    require(sha(ib) == pin(f["inspection_sha256"]) and sha(db) == pin(f["diagnostic_sha256"]),
            "REPORT_PIN")
    i, d = decode(ib), decode(db)
    require(d["schema"] == "forge-project-diagnostic/1" and f["status"] == d["status"] == "DIAGNOSTIC_VERIFIED"
            and i["status"] == "INSPECTION_ONLY" and d["report_sha256"] == sha(ib)
            and d["source_sha256"] == i["inputs"]["project_source"] == source
            and d["manifest_sha256"] == pin(f["manifest_sha256"])
            and i["material_seal"] == d["material_seal"] == pin(f["material_seal"])
            and f["asset_acceptance"] == d["asset_acceptance"] == "NOT_VERIFIED"
            and d["actions"] == i["actions"] == f["eligible_repairs"] == d["eligible_repairs"] == []
            and d["source"]["unit"] == "m" and d["source"]["up"] == "y", "FORGE_BINDING")
    issues = i.get("issues_before")
    issue_codes = sorted({v["code"] for v in (issues or []) if isinstance(v, dict)
                          and isinstance(v.get("code"), str) and re.fullmatch("[A-Z][A-Z0-9_]{0,63}", v["code"])})
    snapshot = dict(job_uuid=jid, evidence_sha256=evidence_sha, receipt_sha256=sha(rb),
                    source_glb_sha256=source, inspection_sha256=sha(ib), diagnostic_sha256=sha(db),
                    material_contract_sha256=f["material_seal"], coordinates="glTF world / meters / Y up",
                    mode=mode, import_result=b["import_result"])
    upstream = dict(issue_codes=issue_codes, issues_reported=isinstance(issues, list),
                    overlap="NOT_VERIFIED", asset_acceptance="NOT_VERIFIED")
    return glb, snapshot, upstream

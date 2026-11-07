"""Optional offline dispatcher entry for one already completed P04 job. No registry hooks or listeners."""
from pathlib import Path
import re
from uuid import UUID
from .pipeline import analyze
from .seal import decode, local, pin, read, require, sha


def analyze_forge_job(operator, operator_sha, run_name, evidence_sha, out_root, *, check=None):
    if check is not None:
        check()
    operator = local(operator)
    raw = read(operator, 1 << 20)
    require(sha(raw) == pin(operator_sha), "OPERATOR_PIN")
    c = decode(raw)
    require(c["schema"] == "mesh-scout-forge-operator-host/v1"
            and re.fullmatch("p04-[0-9a-f]{32}",run_name), "OPERATOR_JOB")
    roots = []
    for k in ("output_root","import_root","jobs_root"):
        require(isinstance(c[k],str) and Path(c[k]).is_absolute(), "OPERATOR_ROOT")
        roots.append(local(c[k]))
    run = roots[0] / run_name
    eb = read(run / "evidence.json",4 << 20)
    require(sha(eb) == pin(evidence_sha), "EVIDENCE_PIN")
    e = decode(eb)
    jid, fid = e["binding"]["job_uuid"], e["forge"]["job_id"]
    # Only this 32-hex component is a locator. No filename supplied by the evidence is opened.
    iid = Path(e["forge"]["diagnostic"]).parent.name
    require(str(UUID(jid)) == jid and re.fullmatch("[a-f0-9]{32}",fid)
            and re.fullmatch("[a-f0-9]{32}",iid), "FORGE_LOCATOR")
    dest = local(out_root)
    reserved = [operator.parent,*roots]
    for k in ("scripts_root","runtime_root","release_root","dependencies","profile_root"):
        # These context directories are protected by name; never open Maya settings or pairing.
        if isinstance(c.get(k),str) and Path(c[k]).is_absolute():
            reserved.append(Path(c[k]))
    require(all(not dest.is_relative_to(r) for r in reserved), "OUTPUT_OVERLAPS_INPUT")
    return analyze(run,roots[1]/jid,roots[2]/fid/"inspection"/iid,evidence_sha,dest,check=check)

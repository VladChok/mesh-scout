"""Exercise Windows replace/backup failure paths. Scratch files only; needs no Maya."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

def test(module, scratch):
    spec=importlib.util.spec_from_file_location("shelf_txn",module)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    cases=[]
    for failure in ("normal","1176_moved_old","1177_moved_both","foreign_won","previous_backup"):
        with tempfile.TemporaryDirectory(dir=scratch) as d:
            base=Path(d);f=base/"owned.mel";f.write_bytes(b"old");backup=base/"old.bak"
            m.backup_once(backup,b"old")
            if failure=="previous_backup":
                backup.write_bytes(b"foreign")
                try: m.backup_once(backup,b"old")
                except RuntimeError: pass
                else: raise AssertionError("overwrote existing backup")
                assert backup.read_bytes()==b"foreign" and f.read_bytes()==b"old"
            elif failure=="normal":
                m.replace_checked(f,b"old",b"new")
                assert f.read_bytes()==b"new"
                m.replace_checked(f,b"new",b"old")
                assert f.read_bytes()==backup.read_bytes()==b"old" and len(list(base.iterdir()))==2
            else:
                native=m.native_replace
                def fault(target,tmp,away):
                    if away is None: return native(target,tmp,None)
                    os.rename(target,away)
                    if failure=="1177_moved_both":os.rename(tmp,target)
                    if failure=="foreign_won":target.write_bytes(b"foreign")
                    return False,1176 if failure=="1176_moved_old" else 1177
                with patch.object(m,"native_replace",fault):
                    try:m.replace_checked(f,b"old",b"new")
                    except (OSError,RuntimeError):pass
                    else:raise AssertionError("false success")
                assert f.read_bytes()==(b"foreign" if failure=="foreign_won" else b"old")
                assert backup.read_bytes()==b"old"
            cases.append(failure)
    with tempfile.TemporaryDirectory(dir=scratch) as d:
        p=Path(d)/"recovery.bak"
        with patch.object(m.os,"fsync",side_effect=OSError("simulated incomplete backup")):
            try: m.backup_once(p,b"old")
            except OSError: pass
            else: raise AssertionError("backup falsely succeeded")
        assert not p.exists()
        m.backup_once(p,b"old"); assert p.read_bytes()==b"old"
        cases.append("interrupted_backup_retry")
    return {"status":"PASS","cases":cases,"repair_sha":hashlib.sha256(module.read_bytes()).hexdigest()}

if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1]).absolute(), Path(sys.argv[2]).absolute()),indent=2))

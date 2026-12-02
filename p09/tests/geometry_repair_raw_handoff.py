"""Save a caller-owned fixture through the existing Maya Raw import for P01 QA.

Run with isolated mayapy. First run maya_convert.py --raw-preserve with the
same GLB and output into CASE/converted. No listener or pairing is opened.
"""
import hashlib
from pathlib import Path
import queue
import shutil
import sys
import threading
from uuid import uuid4


def main(case, source):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'payload/maya'))
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import mesh_scout_maya as bridge
    from mesh_scout_receiver import Receiver, import_options

    rec = Receiver.__new__(Receiver)
    rec.lock = threading.RLock()
    rec.jobs, rec.uploads, rec.queue = {}, {}, queue.Queue()
    rec.root, rec.import_root = case / 'receiving', case / 'originals'
    rec.root.mkdir()
    rec.import_root.mkdir()
    bridge._STATE['receiver'] = rec
    job_id = str(uuid4())
    staged = rec.root / job_id / 'payload.glb'
    staged.parent.mkdir()
    shutil.copyfile(source, staged)
    with staged.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    custody = rec.preserve(job_id, staged, sha, 'owned-p01-fixture')
    mode = import_options({'kind': 'glb', 'clean_maya': False, 'maya_mode': 'raw_preserve'})
    rec.jobs[job_id] = dict(job_id=job_id, status='queued', warnings=[], asset_name='P01Fixture',
                            payload_sha256=sha, **custody, **mode)
    bridge._import_maya(job_id, case / 'converted/import.fbx', case / 'converted/material_manifest.json')
    job = rec.jobs[job_id]
    assert job['status'] == 'done', job.get('raw_reason')
    assert not (case / 'raw-copy.ma').exists()
    cmds.file(rename=str(case / 'raw-copy.ma'))
    cmds.file(save=True, force=True, type='mayaAscii')
    print('RAW_IMPORT_DONE', job['vertices'], job['uv_coordinates'])
    maya.standalone.uninitialize()


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve(strict=True))

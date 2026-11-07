"""Owned-fixture native handoff in a NEW standalone Maya, without a listener.

Invoked only by native_driver.py with an exact local request digest. Never
connects to a running Maya/receiver or loads an owner's scene or asset.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import sys
import threading
import time
from uuid import uuid4


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    request_path = Path(sys.argv[1])
    assert sha(request_path) == sys.argv[2]
    cfg = json.loads(request_path.read_bytes())
    work, repo = Path(cfg['work']), Path(cfg['repo'])
    assert Path(os.environ['MAYA_APP_DIR']).resolve() == work / 'profile'
    sys.path[:0] = [str(repo / 'p09/payload/maya'), str(repo / 'p09/tests'), str(repo / 'p04')]
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import mesh_scout_maya as bridge
    from mesh_scout_receiver import Receiver, import_options
    from real_p096_clean_qa import scene_snapshot
    from adapter import Ledger, Companion
    from runner import PinnedForge

    assert cmds.about(batch=True) and cmds.about(apiVersion=True) == 20260300
    cmds.autoSave(enable=False)
    workspace = work / 'workspace'
    workspace.mkdir(exist_ok=True)
    cmds.workspace(str(workspace), openWorkspace=True)
    cmds.createNode('transform', name='P04OwnedSentinel')
    rec = Receiver.__new__(Receiver)
    rec.lock = threading.RLock()
    rec.jobs, rec.uploads, rec.queue = {}, {}, queue.Queue()
    rec.root, rec.import_root = work / 'receiving', work / 'originals'
    rec.root.mkdir(); rec.import_root.mkdir()
    bridge._STATE['receiver'] = rec
    ledger = Ledger(rec)
    original_write = rec.write_receipt

    def observe(jid):
        original_write(jid)
        try:
            ledger.observe_terminal(jid)
        except Exception:
            pass
    rec.write_receipt = observe
    runner = PinnedForge(release_root=cfg['release'], import_root=rec.import_root,
                         config=cfg['forge_config'], config_sha256=sha(cfg['forge_config']),
                         python=cfg['python'], python_sha256=sha(cfg['python']),
                         qa_output=work / 'forge', timeout=900)
    companion = Companion(ledger, runner)
    cases = []
    for spec in cfg['cases']:
        jid, sid = str(uuid4()), str(uuid4())
        source = work / 'fixtures' / spec['source']
        folder = rec.root / jid
        folder.mkdir()
        shutil.copyfile(source, folder / 'payload.glb')
        preserved = rec.preserve(jid, folder / 'payload.glb', sha(source), 'owned-p04-fixture')
        provenance = dict(schema='mesh-scout-review/v1', session_id=sid, engine='webglripper-1.3.2',
                          selected_indices=list(range(spec['meshes'])),
                          selected_names=['P04OwnedPart' + str(i) for i in range(spec['meshes'])],
                          selected_count=spec['meshes'], triangles=spec['triangles'], texture_count=spec['textures'])
        metadata = dict(kind='glb', clean_maya=spec['mode'] == 'clean', review_provenance=provenance)
        if spec['mode'] == 'raw':
            metadata['maya_mode'] = 'raw_preserve'
        rec.jobs[jid] = dict(job_id=jid, status='queued', warnings=[], asset_name='P04Owned',
                             payload_sha256=sha(source), **preserved, **import_options(metadata))
        before = scene_snapshot()
        converted = work / 'converted' / spec['name']
        bridge._import_maya(jid, converted / 'import.fbx', converted / 'material_manifest.json')
        receipt = rec.jobs[jid]
        assert receipt['status'] == 'done', receipt.get('clean_reason', receipt.get('raw_reason'))
        after_import = scene_snapshot()
        assert all(after_import.get(k) == v for k, v in before.items())
        wire = dict(session_id=sid, job_uuid=jid, source_glb_sha256=sha(source))
        ready = companion.handle('status', wire)
        assert ready['status'] == 'READY'
        request = dict(wire, receipt_sha256=ready['receipt_sha256'])
        negatives = []
        def denied(name, operation, forged):
            try:
                companion.handle(operation, forged)
            except ValueError as exc:
                assert str(exc).startswith('HOLD_')
                assert companion.active is None
                negatives.append(dict(case=name, result=str(exc)))
            else:
                raise AssertionError('FORGED_NATIVE_HANDOFF_ACCEPTED_' + name)
        denied('substituted-source-sha', 'status', dict(wire, source_glb_sha256='0' * 64))
        denied('substituted-job', 'status', dict(wire, job_uuid=str(uuid4())))
        denied('substituted-session', 'status', dict(wire, session_id=str(uuid4())))
        denied('substituted-receipt-sha', 'inspect', dict(request, receipt_sha256='0' * 64))
        receipt_path = Path(receipt['originals_dir']) / 'receipt.json'
        original_receipt = receipt_path.read_bytes()
        try:
            receipt_path.write_bytes(original_receipt + b'\n')
            denied('exact-receipt-byte-tamper', 'status', wire)
        finally:
            receipt_path.write_bytes(original_receipt)
        payload = Path(receipt['model_path'])
        original_payload = payload.read_bytes()
        try:
            payload.write_bytes(original_payload + b'\0')
            denied('preserved-original-byte-tamper', 'status', wire)
        finally:
            payload.write_bytes(original_payload)
        assert companion.handle('inspect', request)['status'] == 'RUNNING'
        deadline = time.monotonic() + 930
        while companion.active is not None:
            assert time.monotonic() < deadline, 'NATIVE_HARNESS_TIMEOUT'
            time.sleep(.2)
        result = companion.handle('status', wire)
        if spec['name'].startswith('supported-'):
            assert result['status'] == 'PASS' and result['images'] == 31 and 'reason' not in result
        else:
            assert result['status'] == 'HOLD' and 'images' not in result
        assert scene_snapshot() == after_import, 'INSPECTION_CHANGED_PARENT_SCENE'
        assert sha(source) == ready['source_glb_sha256'] == sha(Path(receipt['model_path']))
        assert sha(Path(receipt['originals_dir']) / 'receipt.json') == ready['receipt_sha256']
        cases.append(dict(case=spec['name'], receiver_job_uuid=jid, session_id=sid,
                          source_sha256=sha(source), receipt_sha256=ready['receipt_sha256'],
                          actual_import_status=ready['import_status'], import_result=ready['import_result'],
                          forge=result, originals_unchanged=True, receipt_unchanged=True,
                          parent_scene_unchanged_by_inspection=True, predispatch_negative_controls=negatives))
    report = dict(schema='mesh-scout-p04-native-handoff/v1', maya_api=cmds.about(apiVersion=True),
                  scope='OWNED_FIXTURE_NEW_STANDALONE_NO_BROWSER_NO_LISTENER', cases=cases,
                  primary_applications_modified=False, user_assets_used=False,
                  source_cohort=cfg['source_cohort'], asset_acceptance='NOT_VERIFIED')
    (work / 'native-result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print('P04_NATIVE_HANDOFF_COMPLETE', len(cases), flush=True)
    maya.standalone.uninitialize()


if __name__ == '__main__':
    main()

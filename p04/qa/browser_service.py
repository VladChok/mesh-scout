"""Actual isolated P03 receiver + P04 service; no primary process attachment."""
import hashlib
import json
import os
from pathlib import Path
import queue
import secrets
import sys
import time

def main():
    request = Path(sys.argv[1])
    assert hashlib.sha256(request.read_bytes()).hexdigest() == sys.argv[2]
    cfg = json.loads(request.read_bytes()); work = Path(cfg['work']); repo = Path(cfg['repo'])
    assert Path(os.environ['MAYA_APP_DIR']) == work/'profile'
    source=work/'p03-maya' if cfg.get('p03_image16') else repo/'p09/payload/maya'
    sys.path[:0] = [str(repo/'p04'),str(source)]
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import mesh_scout_maya as bridge
    from mesh_scout_receiver import Receiver
    from operator_qa import scene_snapshot
    from adapter import attach
    from runner import PinnedForge
    assert cmds.about(apiVersion=True) == 20260300 and cmds.about(batch=True)
    cmds.autoSave(enable=False); cmds.createNode('transform',name='P04BrowserSentinel')
    before = scene_snapshot(); token = secrets.token_urlsafe(36)
    rec = Receiver(cfg['origin'],token,port=0,import_root=work/'originals')
    rec.import_root.mkdir(exist_ok=True)
    bridge._STATE.update(receiver=rec,ready=queue.Queue(),busy=None)
    runner = PinnedForge(release_root=cfg['release'],import_root=rec.import_root,
        config=cfg['host'],config_sha256=hashlib.sha256(Path(cfg['host']).read_bytes()).hexdigest(),
        python=cfg['python'],python_sha256=hashlib.sha256(Path(cfg['python']).read_bytes()).hexdigest(),qa_output=work/'forge',timeout=900)
    service = attach(rec,runner,port=0)
    assert rec.server.server_port not in (17553,17556,17557) and service.server.server_port not in (17553,17556,17557)
    (work/'control.private.json').write_text(json.dumps(dict(token=token,receiver_port=rec.server.server_port,
        forge_port=service.server.server_port,origin=cfg['origin'],pid=os.getpid())),encoding='utf8')
    try:
        deadline=time.monotonic()+1200
        while time.monotonic()<deadline and not (work/'stop').exists():
            bridge._tick(.05,.05);time.sleep(.05)
        if service.companion.active:
            service.companion.active['cancel'].set()
            until=time.monotonic()+15
            while service.companion.active and time.monotonic()<until:time.sleep(.05)
        after=scene_snapshot()
        evidence=[]
        for jid, record in rec.jobs.items():
            receipt=rec.import_root/jid/'receipt.json';source=rec.import_root/jid/'payload.glb'
            if not receipt.is_file():continue
            evidence.append(dict(job_uuid=jid,status=record.get('status'),clean_status=record.get('clean_status'),
                raw_status=record.get('raw_status'),import_result=record.get('result'),
                source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                receipt_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest(),
                forge=service.companion.results.get(jid)))
        (work/'native.json').write_text(json.dumps(dict(schema='p04-browser-native/v1',maya_api=20260300,
            sentinel_preserved=all(after.get(k)==v for k,v in before.items()),jobs=evidence),indent=2),encoding='utf8')
    finally:
        service.close();rec.close();bridge._STATE['receiver']=None
        maya.standalone.uninitialize()

if __name__=='__main__':main()

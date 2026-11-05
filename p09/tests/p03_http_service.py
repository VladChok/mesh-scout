"""Production transport/importer in isolated mayapy, manually pumped main thread.
No Bridge start(), pairing, installed configuration, GUI or timer registration.
"""
import json
import os
from pathlib import Path
import queue
import secrets
import sys
import time
from p02_dcc_driver import PAYLOAD,write_json
sys.path.insert(0,str(PAYLOAD))
from p02_maya_capture_qa import make_sentinel
from real_p096_clean_qa import scene_snapshot


class TwoJobs(dict):
    def __init__(self,limit):
        super().__init__();self.limit=limit
    def __setitem__(self,key,value):
        if key not in self and len(self)>=self.limit:raise ValueError('Isolated QA job limit')
        super().__setitem__(key,value)


def main():
    work=Path(sys.argv[1]).resolve();origin=sys.argv[2]
    max_jobs=int(sys.argv[3]) if len(sys.argv)>3 else 2
    assert max_jobs in (1,2)
    assert Path(os.environ['MESHSCOUT_P02_QA_ROOT']).resolve()==work
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import mesh_scout_maya as bridge
    from mesh_scout_receiver import Receiver
    assert cmds.about(batch=True) and cmds.about(apiVersion=True)==20260300
    make_sentinel(work);before=scene_snapshot();token=secrets.token_urlsafe(36)
    rec=Receiver(origin,token,port=0,import_root=work/'receipts');rec.jobs=TwoJobs(max_jobs)
    bridge._STATE.update(receiver=rec,ready=queue.Queue(),busy=None)
    control={'schema':'mesh-scout-isolated-native-qa/v1','pid':os.getpid(),
        'port':rec.server.server_port,'origin':origin,'token':token,
        'endpoint':'http://127.0.0.1:'+str(rec.server.server_port),'max_jobs':max_jobs,
        'timer_mode':'MANUAL_MAIN_THREAD_PUMP_NO_GUI_MTIMER_CLAIM'}
    assert control['port']!=17556
    write_json(work/'control.private.json',control)
    deadline=time.monotonic()+240;terminal={'done','error','cancelled'};terminal_since=None
    try:
        while time.monotonic()<deadline and not (work/'stop').exists():
            bridge._tick(0.05,0.05)
            if len(rec.jobs)==max_jobs and all(job.get('status') in terminal for job in rec.jobs.values()):
                if terminal_since is None:terminal_since=time.monotonic()
                # Keep the real job endpoint alive for the browser's terminal
                # receipt poll. This changes only this disposable QA harness.
                if time.monotonic()-terminal_since>=15:break
            time.sleep(.05)
        after=scene_snapshot()
        preserved=all(after.get(uid)==record for uid,record in before.items())
        receipts=[]
        for jid,job in rec.jobs.items():
            item={key:value for key,value in job.items() if key not in ('model_path','originals_dir','transaction_journal')}
            receipts.append(item)
        result={'scope':'ISOLATED_HTTP_PRODUCTION_RECEIVER_AND_REAL_MAYAPY',
            'maya_api':cmds.about(apiVersion=True),'pid':os.getpid(),'port':control['port'],
            'manual_main_thread_pump':True,'gui_or_mtimer_claim':False,
            'jobs':receipts,'old_sentinel_scene_preserved':preserved,
            'status':'PASS' if preserved and len(receipts)==max_jobs and all(j.get('status')=='done' for j in receipts) else 'HOLD',
            'scene_saved':bool(cmds.file(q=True,sceneName=True))}
        write_json(work/'result.json',result)
    finally:
        rec.close();bridge._STATE['receiver']=None
        maya.standalone.uninitialize()


if __name__=='__main__':main()

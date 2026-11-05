"""Launch disposable mayapy + production Receiver on an ephemeral port.

Control credentials live only in WORK/control.private.json. Stop by creating
WORK/stop (no forced termination). Exits after target terminal jobs plus15seconds
for browser polling, or240seconds. One/two owned jobs are supported.
Never invoke against a live Maya/profile. No MTimer/GUI proof is claimed.
"""
import argparse
from pathlib import Path
import subprocess
import sys
from p02_dcc_driver import isolated_env,TESTS


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',required=True,type=Path)
    p.add_argument('--mayapy',required=True,type=Path)
    p.add_argument('--blender',required=True,type=Path)
    p.add_argument('--origin',default='chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi')
    p.add_argument('--max-jobs',type=int,choices=(1,2),default=2)
    args=p.parse_args();work=args.work.resolve()
    assert not work.exists(), 'Fresh isolated root required'
    work.mkdir(parents=True);env=isolated_env(work)
    env['MESHSCOUT_BLENDER_EXE']=str(args.blender.resolve())
    with (work/'mayapy.private.log').open('wb') as log:
        result=subprocess.run([str(args.mayapy),'-B',str(TESTS/'p03_http_service.py'),
            str(work),args.origin,str(args.max_jobs)],env=env,cwd=work,stdout=log,stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=270)
    print('P03_ISOLATED_HTTP_SERVICE_EXIT',result.returncode)
    raise SystemExit(result.returncode)


if __name__=='__main__':main()

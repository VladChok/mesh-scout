"""Rerun established P09.4/P09.6/P09.6C native gates after P03 changes.

These existing regressions use ephemeral port=0 receivers in disposable
mayapy; no installed Bridge or port17556 is used.
"""
import argparse
from pathlib import Path
import shutil
import sys
from p02_dcc_driver import PAYLOAD,TESTS,isolated_env,run_logged,write_json


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--blender',type=Path,required=True)
    p.add_argument('--mayapy',type=Path,required=True)
    args=p.parse_args();work=args.work.resolve()
    assert not work.exists()
    work.mkdir(parents=True);(work/'evidence').mkdir()
    env=isolated_env(work);report={'processes':[],'scope':'ISOLATED_NATIVE_REGRESSION',
        'primary_changes':False,'port17556_used':False,'gui':'NOT_RUN'}
    material=work/'p094';material.mkdir()
    run_logged([sys.executable,'-B',str(TESTS/'real_p094_material_qa.py'),'prepare','--work',str(material)],'p094-prepare',work,env,report)
    run_logged([str(args.blender),'--background','--factory-startup','--disable-autoexec',
        '--python-exit-code','1','--python',str(TESTS/'real_p094_material_qa.py'),'--','blender','--work',str(material)],'p094-blender',work,env,report)
    run_logged([str(args.mayapy),'-B',str(TESTS/'real_p094_material_qa.py'),'maya','--work',str(material)],'p094-mayapy',work,env,report)
    clean=work/'p096';clean.mkdir()
    run_logged([shutil.which('node'),str(TESTS/'p096_fixtures.js'),str(clean/'fixtures')],'p096-fixtures',work,env,report)
    run_logged([str(args.blender),'--background','--factory-startup','--disable-autoexec',
        '--python-exit-code','1','--python',str(TESTS/'real_p096_clean_qa.py'),'--','blender','--work',str(clean)],'p096-blender',work,env,report)
    run_logged([str(args.mayapy),'-B',str(TESTS/'real_p096_clean_qa.py'),'maya','--work',str(clean)],'p096-mayapy',work,env,report)
    run_logged([str(args.mayapy),'-B',str(TESTS/'real_p096c_rollback_qa.py'),'--work',str(clean)],'p096c-mayapy',work,env,report)
    report['status']='PASS';write_json(work/'evidence/run.json',report)
    print('P03_NATIVE_REGRESSIONS_PASS')


if __name__=='__main__':main()

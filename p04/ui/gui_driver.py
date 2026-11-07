"""Launch one NEW disposable Maya GUI for panel QA. Never connects to an existing Maya."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time

P04=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P04))
from process_tree import execute
from pins import verify_release


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encode(doc,binary):
    text=json.dumps(doc,separators=(',',':')).encode();text+=b' '*(-len(text)%4);binary+=b'\0'*(-len(binary)%4)
    return struct.pack('<III',0x46546c67,2,28+len(text)+len(binary))+struct.pack('<II',len(text),0x4e4f534a)+text+struct.pack('<II',len(binary),0x004e4942)+binary


def child(request_path,request_sha):
    assert sys.stdin.buffer.readline(32)==b'P04_GO\n'
    assert sha(request_path)==request_sha
    cfg=json.loads(Path(request_path).read_bytes());repo=Path(cfg['repo']);work=Path(cfg['work'])
    maya=str(Path(cfg['mayapy']).with_name('maya.exe'))
    assert sha(maya)==cfg['maya_exe_sha256']
    module='operator_qa' if cfg.get('operator_host_qa') else 'ui.gui_entry'
    code='import sys;sys.path.insert(0,'+repr(str(repo/'p04'))+');from '+module+' import start;start('+repr(str(request_path))+','+repr(request_sha)+')'
    mel='python('+json.dumps(code)+')'
    with (work/'maya-gui.log').open('wb') as log:
        app=subprocess.Popen([maya,'-noAutoloadPlugins','-log',str(work/'maya-startup.log'),'-command',mel],cwd=work/'workspace',env=os.environ,
                             stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        print('P04_GUI_CHILD_PID '+str(app.pid),flush=True)
        if cfg.get('operator_host_qa'):
            # Maya can retain a windowless process after the owned QA calls
            # quit. Let this contained child return after a result + grace;
            # the existing parent Job cleanup confirms zero QA descendants.
            deadline=time.monotonic()+210;completed=None
            while app.poll() is None and time.monotonic()<deadline:
                if (work/'gui-result.json').is_file():
                    if completed is None:completed=time.monotonic()
                    if time.monotonic()-completed>=10:break
                time.sleep(.1)
        else:
            app.wait(timeout=None if cfg.get('demo') else 1100)
    result=work/'gui-result.json'
    print(json.dumps(dict(maya_exit=app.returncode,result_file=result.is_file(),owned_job_cleanup_pending=app.poll() is None)))
    if cfg.get('demo'):
        return 0 if (work/'gui-ready.json').is_file() else 2
    return 0 if result.is_file() and json.loads(result.read_bytes()).get('status')=='PASS' else 2


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--local-config',type=Path,required=True);p.add_argument('--local-config-sha256',required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--hold-seconds',type=int,default=15)
    p.add_argument('--demo',action='store_true',help='Open a new owned-fixture QA session for manual use; no automatic Inspect or GUI quit')
    p.add_argument('--operator-host-qa',action='store_true',help='Test the generated operator entry in one NEW disposable Maya; no primary attach')
    args=p.parse_args();assert sha(args.local_config)==args.local_config_sha256 and 0<=args.hold_seconds<=600
    cfg=json.loads(args.local_config.read_bytes());verify_release(cfg['release'])
    for exe,key in [(cfg['mayapy'],'mayapy_sha256'),(str(Path(cfg['mayapy']).with_name('maya.exe')),'maya_exe_sha256'),(cfg['blender'],'blender_sha256')]:assert sha(exe)==cfg[key]
    work=Path(tempfile.mkdtemp(prefix='p04gui-')).resolve();repo=P04.parent
    print('P04_GUI_QA_WORK '+str(work),flush=True)
    args.out.mkdir(parents=True,exist_ok=False);(args.out/'private-root.txt').write_text(str(work),encoding='utf8')
    for name in ['profile','local','roaming','workspace','temp','originals','forge','forge/jobs','blender']:(work/name).mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','MAYA','MTOA','ARNOLD','OCIO','QT_','MESHSCOUT','BLENDER'))}
    env.update(MAYA_APP_DIR=str(work/'profile'),MAYA_SKIP_USERSETUP_PY='1',PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',
               MAYA_DISABLE_CIP='1',MAYA_DISABLE_CER='1',LOCALAPPDATA=str(work/'local'),APPDATA=str(work/'roaming'),
               TEMP=str(work/'temp'),TMP=str(work/'temp'),BLENDER_USER_RESOURCES=str(work/'blender'),
               MESHSCOUT_BLENDER_EXE=cfg['blender'],MESHSCOUT_MAYA_IMPORT_ROOT=str(work/'originals'),PYTHONPATH=cfg['dependencies'])
    subprocess.run([shutil.which('node'),str(repo/'p04/qa/fixture.cjs'),str(work/'base.glb')],env=env,check=True,capture_output=True,timeout=30)
    raw=(work/'base.glb').read_bytes();size=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+size]);binary=raw[28+size:]
    doc.pop('extras',None);doc['materials'][0]['alphaMode']='OPAQUE';doc['samplers']=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)];doc['textures'][0]['sampler']=0
    (work/'fixture.glb').write_bytes(encode(doc,binary))
    with (work/'converter.log').open('wb') as log:
        subprocess.run([cfg['blender'],'--background','--factory-startup','--python',str(repo/'p09/payload/maya/maya_convert.py'),
                        '--',str(work/'fixture.glb'),str(work/'converted'),'--raw-preserve'],env=env,cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180,
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    host={k:cfg[k] for k in ['mayapy','mayapy_sha256','maya_exe_sha256','blender','blender_sha256','dependencies']}
    host.update(jobs=str(work/'forge/jobs'),mesh_scout=str(Path(cfg['release'])/'mesh-scout'))
    (work/'host.json').write_text(json.dumps(host,indent=2),encoding='utf8')
    if args.operator_host_qa:
        assert not args.demo,'HOLD_QA_MODE'
        from operator_qa import prepare
        prepare(cfg,work,repo)
    marker={'purpose':'P04_ISOLATED_QA','primary':False,'profile':str(work/'profile')}
    (work/'P04_ISOLATED_QA.json').write_text(json.dumps(marker),encoding='utf8')
    uihost=dict(schema='mesh-scout-p04-ui-host/v1',qa_root=str(work),marker_sha256=sha(work/'P04_ISOLATED_QA.json'),
                release_root=cfg['release'],forge_config=str(work/'host.json'),forge_config_sha256=sha(work/'host.json'),
                python=sys.executable,python_sha256=sha(sys.executable))
    (work/'ui-host.json').write_text(json.dumps(uihost,indent=2),encoding='utf8')
    request={**cfg,'work':str(work),'repo':str(repo),'hold_seconds':args.hold_seconds,'demo':args.demo,'operator_host_qa':args.operator_host_qa}
    (work/'request.json').write_text(json.dumps(request,indent=2),encoding='utf8')
    executed=list((repo/'p04').glob('*.py'))+list((repo/'p04/ui').glob('*.py'))+list((repo/'p04/operator_host').glob('*.py'))
    cohort={p.relative_to(repo).as_posix():sha(p) for p in sorted(executed)}
    (args.out/'source-cohort.json').write_text(json.dumps(cohort,indent=2),encoding='utf8')
    code,raw=execute([sys.executable,'-I','-B',str(Path(__file__)),'--child',str(work/'request.json'),sha(work/'request.json')],
                     cwd=work,env=env,cancel=threading.Event(),timeout=86400 if args.demo else 1120,
                     memory_limit=12 * 1024**3,process_limit=24)
    assert cohort=={p.relative_to(repo).as_posix():sha(p) for p in sorted(executed)},'GUI_SOURCE_CHANGED_DURING_QA'
    for name in ['gui-result.json','gui-error.txt','gui-ready.json']:
        if (work/name).is_file():shutil.copyfile(work/name,args.out/name)
    for image in work.glob('*.png'):shutil.copyfile(image,args.out/image.name)
    print(raw.decode('utf8'));return code


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--child':raise SystemExit(child(sys.argv[2],sys.argv[3]))
    raise SystemExit(main())

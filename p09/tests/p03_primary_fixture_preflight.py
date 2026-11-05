"""Availability only for previously qualified owned fixtures; no browser/DCC."""
import argparse,hashlib,importlib.util,json,socket,threading,urllib.request
from pathlib import Path

def run(out):
    repo=Path(__file__).resolve().parents[2];out=Path(out)
    assert '..' not in out.parts and not out.drive.startswith('\\\\')
    out=out.absolute()
    assert len(out.parents)>3 and out.parent.name=='public' and out.parents[1].name=='p03-primary-preflight' and out.parents[2].name=='work'
    assert (out.parents[3]/'work/repo/p09/payload/extension/manifest.json').is_file()
    assert not out.exists() and out.parent.is_dir()
    for ancestor in out.parents:
        assert not ancestor.is_symlink() and not getattr(ancestor.stat(),'st_file_attributes',0)&0x400
    spec=importlib.util.spec_from_file_location('p03_owned_server',repo/'demo/p02-owned-server.py')
    server_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(server_module)
    expected=(repo/'demo/p02-owned-scene.html').read_bytes()
    assert b'createBuffer' in expected and b'texImage2D' in expected
    with server_module.server() as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        port=server.server_port;assert port not in (17553,17556)
        checks={}
        try:
            for name in ['cube','two-parts']:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/{name}.html',timeout=5) as response:
                    body=response.read();assert response.status==200 and body==expected
                    checks[name]={'HTTP':200,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
        finally:server.shutdown();thread.join(timeout=5);assert not thread.is_alive()
    with socket.socket() as sock:
        sock.settimeout(1);closed=sock.connect_ex(('127.0.0.1',port))!=0
    assert closed
    result={'status':'PASS','scope':'owned loopback HTTP availability only; reuses accepted P02/P03 fixture, no GPU recapture',
        'files':checks,'server_stopped':True,'port_closed':closed,'current_endpoint':'STOPPED; allocate a new ephemeral port only after cutover approval',
        'Chrome_actions':0,'Maya_Send':0,'Bridge_actions':0}
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
    print(json.dumps(result))
    return result
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args();run(args.out)

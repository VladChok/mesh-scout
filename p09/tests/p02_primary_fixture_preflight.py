"""Bounded HTTP-only readiness check for the already-qualified owned fixture.

No browser launch, GPU capture, DCC connection or background service retained.
"""
import argparse,hashlib,http.client,importlib.util,json,socket,threading
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]

def run():
    file=REPO/'demo/p02-owned-server.py'
    spec=importlib.util.spec_from_file_location('owned_p02_fixture',file)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    site=mod.server();port=site.server_port
    assert port not in (17553,17556)
    worker=threading.Thread(target=site.serve_forever,daemon=True);worker.start()
    connection=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
    try:
        connection.request('GET','/cube.html');response=connection.getresponse();body=response.read()
        assert response.status==200 and body==(REPO/'demo/p02-owned-scene.html').read_bytes()
        assert response.getheader('Content-Type')=='text/html; charset=utf-8'
        assert response.getheader('Cache-Control')=='no-store'
        assert all(s in body for s in [b"getContext('webgl')",b'drawElements',b'attribute vec3 normal',b'ownedDraw'])
        result={'fixture_sha256':hashlib.sha256(body).hexdigest(),'server_source_sha256':hashlib.sha256(file.read_bytes()).hexdigest(),
          'http_status':200,'owned_loopback_only':True,'body_equals_frozen_fixture':True,'cache':'no-store',
          'lifecycle':'bounded startup/GET/shutdown','Chrome_GPU_run':'NOT_RUN_PREFLIGHT','Maya_Send':'NOT_RUN_NOT_AUTHORIZED',
          'future_route':'/cube.html','future_port':'fresh ephemeral port emitted after owner GO'}
    finally:
        connection.close();site.shutdown();site.server_close();worker.join(3)
    assert not worker.is_alive()
    with socket.socket() as probe:
        probe.settimeout(1);assert probe.connect_ex(('127.0.0.1',port))!=0
    result['server_stopped_after_probe']=True
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
    result=run()
    with Path(a.out).open('x',encoding='utf-8',newline='\n') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result))

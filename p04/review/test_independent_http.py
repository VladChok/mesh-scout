"""Ephemeral localhost listener only; production receiver is never contacted."""
import json
from pathlib import Path
import socket
import sys
import threading
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Service

class HTTPBoundary(unittest.TestCase):
    def test_exact_host_origin_bearer_and_closed_routes(self):
        calls=[]
        companion=type('Companion',(),{'lock':threading.RLock(),'active':None,'handle':lambda self,op,body:(calls.append((op,body)) or {'status':'READY'})})()
        origin='chrome-extension://'+'a'*32;token='test_'+'x'*40
        service=Service(origin,token,companion,port=0)
        port=service.server.server_port
        def post(*,host=None,from_origin=None,bearer=None,path='/v1/forge/status',extra=''):
            raw=json.dumps({}).encode()
            request=(f'POST {path} HTTP/1.1\r\nHost: {host or f"127.0.0.1:{port}"}\r\nOrigin: {from_origin or origin}\r\nAuthorization: Bearer {bearer or token}\r\nContent-Type: application/json\r\nContent-Length: {len(raw)}\r\n'+extra+'\r\n').encode()+raw
            with socket.create_connection(('127.0.0.1',port),timeout=2) as sock:
                sock.sendall(request);data=b''
                while block:=sock.recv(65536):data+=block
            return int(data.split(b' ',2)[1]),data
        try:
            self.assertEqual(post()[0],200);self.assertEqual(len(calls),1)
            for params in [dict(host='localhost:'+str(port)),dict(from_origin='https://example.com'),dict(bearer='wrong'),dict(extra=f'Origin: {origin}\r\n'),dict(extra=f'Authorization: Bearer {token}\r\n')]:
                self.assertEqual(post(**params)[0],403)
            for path in ('/v1/forge/repair','/v1/forge/export','/v1/forge/inspect?path=x'):
                self.assertEqual(post(path=path)[0],409)
            self.assertEqual(len(calls),1)
        finally:service.close()

if __name__=='__main__':unittest.main(verbosity=2)

"""Serve only the unchanged owned R1 cube, no profile/config directory exposure."""
import hashlib,json,threading,time
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
ROOT=Path(__file__).resolve().parent;DATA=(ROOT.parent/'final/site/cube.html').read_bytes()
assert hashlib.sha256(DATA).hexdigest()=='2ee27822d64549211f958b18487b241e70fc8952c1799a8aaa25e34f20b6fc46'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path not in ('/','/cube.html'):self.send_error(404);return
        with (ROOT/'server-requests.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps({'time':time.time(),'method':'GET','path':self.path})+'\n')
        self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(DATA)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(DATA)
s=ThreadingHTTPServer(('127.0.0.1',0),Handler)
(ROOT/'server.json').write_text(json.dumps({'at':time.time(),'address':'http://127.0.0.1:'+str(s.server_port)+'/cube.html','fixture_sha256':hashlib.sha256(DATA).hexdigest(),'owned':True,'model_sends':0}),encoding='utf-8')
print('OWNED_CUBE_SERVER_READY',s.server_port,flush=True)
s.serve_forever()

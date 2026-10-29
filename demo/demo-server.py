"""Opt-in local smoke demo; no external requests or third-party assets."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
from os import chdir

ROOT=Path(__file__).parent.resolve()

class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path == '/api/assets/geometry':
            body=(ROOT/'sample-triangle.glb').read_bytes()
            self.send_response(200)
            self.send_header('Content-Type','application/octet-stream')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            super().do_GET()

if __name__=='__main__':
    chdir(ROOT)
    print('Mesh Scout demo: http://127.0.0.1:8765/')
    ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()

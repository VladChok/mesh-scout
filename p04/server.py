"""Fixed loopback P04 capability; no upload, path, command, repair or export route."""
import hmac
import json
import re
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from adapter import require, strict_json


class Service:
    def __init__(self, origin, token, companion, *, port=17557):
        require(isinstance(origin, str) and re.fullmatch('chrome-extension://[a-p]{32}', origin), 'HOLD_ORIGIN')
        require(isinstance(token, str) and re.fullmatch('[A-Za-z0-9_-]{32,128}', token), 'HOLD_AUTH')
        owner = self
        self.companion, self.restore = companion, None

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def setup(self):
                super().setup()
                self.connection.settimeout(3)

            def reply(self, code, value):
                raw = json.dumps(value, ensure_ascii=True).encode()
                self.send_response(code)
                if self.headers.get('Origin') == origin:
                    self.send_header('Access-Control-Allow-Origin', origin)
                    self.send_header('Vary', 'Origin')
                self.send_header('Content-Type', 'application/json')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(raw)))
                self.send_header('Connection', 'close')
                self.end_headers()
                self.wfile.write(raw)
                self.close_connection = True

            def do_OPTIONS(self):
                if self.headers.get_all('Origin') != [origin] or self.headers.get_all('Host') != [f'127.0.0.1:{owner.server.server_port}']:
                    return self.reply(403, {'status': 'HOLD', 'reason': 'HOLD_AUTH'})
                self.send_response(204)
                self.send_header('Access-Control-Allow-Origin', origin)
                self.send_header('Access-Control-Allow-Methods', 'POST')
                self.send_header('Access-Control-Allow-Headers', 'Authorization, Content-Type')
                self.end_headers()

            def do_POST(self):
                try:
                    require(self.headers.get_all('Host') == [f'127.0.0.1:{owner.server.server_port}']
                            and self.headers.get_all('Origin') == [origin]
                            and len(self.headers.get_all('Authorization', [])) == 1
                            and hmac.compare_digest(self.headers['Authorization'], 'Bearer ' + token), 'HOLD_AUTH')
                    require(self.path in ('/v1/forge/status', '/v1/forge/inspect', '/v1/forge/cancel'), 'HOLD_OPERATION')
                    require(not self.headers.get('Transfer-Encoding') and len(self.headers.get_all('Content-Length', [])) == 1
                            and self.headers.get_all('Content-Type') == ['application/json'], 'HOLD_BODY')
                    size = int(self.headers['Content-Length'])
                    require(0 < size <= 1024, 'HOLD_BODY')
                    raw = self.rfile.read(size)
                    require(len(raw) == size, 'HOLD_BODY')
                    request = strict_json(raw)
                    reply = companion.handle(self.path.rsplit('/', 1)[1], request)
                    self.reply(200, reply)
                except Exception as exc:
                    code = str(exc)
                    code = code if re.fullmatch('HOLD_[A-Z_]+', code) else 'HOLD_REQUEST'
                    self.reply(403 if code == 'HOLD_AUTH' else 409, dict(status='HOLD', reason=code))

        class Server(ThreadingHTTPServer):
            allow_reuse_address = not hasattr(socket, 'SO_EXCLUSIVEADDRUSE')
            daemon_threads = True
            block_on_close = False
            slots = threading.BoundedSemaphore(6)

            def server_bind(self):
                if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                    self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                super().server_bind()

            def process_request(self, request, address):
                if not self.slots.acquire(blocking=False):
                    self.shutdown_request(request)
                    return
                try:
                    super().process_request(request, address)
                except BaseException:
                    self.slots.release()
                    raise

            def process_request_thread(self, request, address):
                try:
                    super().process_request_thread(request, address)
                finally:
                    self.slots.release()

        self.server = Server(('127.0.0.1', port), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        with self.companion.lock:
            require(self.companion.active is None, 'HOLD_BUSY')
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        if self.restore:
            self.restore()

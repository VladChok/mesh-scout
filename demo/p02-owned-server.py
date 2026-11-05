"""Serve only the two public owned fixture files on an ephemeral loopback port."""
import argparse
import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEMO = Path(__file__).resolve().parent
SCENES = {"cube", "two-parts", "missing-uv", "missing-texture", "no-context", "direct"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in {f"/{name}.html" for name in SCENES}:
            path, mime = DEMO / "p02-owned-scene.html", "text/html; charset=utf-8"
        elif self.path == "/sample-triangle.glb":
            path, mime = DEMO / "sample-triangle.glb", "model/gltf-binary"
        else:
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def server():
    result = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    assert result.server_port not in (17553, 17556)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ready", type=Path, required=True)
    parser.add_argument("--stop", type=Path, required=True)
    args = parser.parse_args()
    assert not args.ready.exists() and not args.stop.exists()
    with server() as site:
        info = {"pid": os.getpid(), "port": site.server_port}
        args.ready.write_text(json.dumps(info), encoding="utf-8")
        print(json.dumps(info), flush=True)
        site.timeout = .35
        while not args.stop.exists():
            site.handle_request()

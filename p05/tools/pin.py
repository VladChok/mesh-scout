"""Build/check a checkout's source inventory, never an installed host. Run from this path."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ("__init__.py","__main__.py","seal.py","geometry_input.py","geometry.py","semantics.py","surface_symmetry.py",
         "pipeline.py","forge_handoff.py","atlas.py","viewer.js","contract.json","schemas.json")

if __name__ == "__main__":
    opts=argparse.ArgumentParser()
    opts.add_argument("--write",action="store_true")
    m=ROOT/"manifest.json"
    files={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in FILES}
    data=(json.dumps({"schema":"semantic-module/v1","version":"0.1.0","files":files},sort_keys=True,indent=2)+"\n").encode()
    if opts.parse_args().write:
        m.write_bytes(data)
    if m.read_bytes()!=data: raise SystemExit("module pins differ")
    print("module manifest SHA-256:",hashlib.sha256(data).hexdigest())

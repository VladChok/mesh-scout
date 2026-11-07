"""Verify the byte inventory of the optional semantic quad authoring and Maya read-back module."""
import argparse
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
files = ("__init__.py", "__main__.py", "bake.py", "job.py", "strip.py", "views.py", "maya_patch.py", "requirements.txt")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    manifest = {"schema": "semantic-eyelid-quad-release/v1", "version": "0.1.0",
                "inputs": "Mesh Scout P05, P06 and P06B", "scope": "one independent image-left eyelid mesh",
                "files": {name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in files}}
    raw = (json.dumps(manifest, sort_keys=True, indent=2)+"\n").encode("ascii")
    target = root/"manifest.json"
    if args.write:
        target.write_bytes(raw)
    if target.read_bytes() != raw:
        raise SystemExit("semantic quad module SHA mismatch")
    print(hashlib.sha256(raw).hexdigest())

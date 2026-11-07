"""Verify the byte inventory of the self-contained P06 guide module on a checkout."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FILES=("__init__.py","__main__.py","path.py","fit.py","surface.py","job.py","maya_scene.py","requirements.txt")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    manifest={"schema":"facial-guide-release/v1","version":"0.1.0",
              "source_profile":"sealed Mesh Scout P05/P06, visible approved triangles",
              "files":{name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in FILES}}
    data=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode("ascii")
    path=ROOT/"manifest.json"
    if args.write:
        path.write_bytes(data)
    if path.read_bytes()!=data:
        raise SystemExit("guide package SHA mismatch")
    print(hashlib.sha256(data).hexdigest())

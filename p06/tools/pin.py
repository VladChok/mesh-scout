"""Create or verify the source distribution pins independently of the artist artifacts."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
NAMES=("__init__.py","__main__.py","colors.py","projection.py","proposal.py","review_page.py",
       "reviewer.js","sheet.py","requirements-preview.txt")

if __name__=="__main__":
    opts=argparse.ArgumentParser()
    opts.add_argument("--write",action="store_true")
    args=opts.parse_args()
    manifest={"version":"0.1.0","module":"mesh-scout-retopo-proposals","operations":["prepare","review-sheet","propose"],
              "files":{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in NAMES}}
    data=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode("ascii")
    path=ROOT/"manifest.json"
    if args.write:
        path.write_bytes(data)
    if path.read_bytes()!=data:
        raise SystemExit("P06 source inventory mismatch")
    print(hashlib.sha256(data).hexdigest())

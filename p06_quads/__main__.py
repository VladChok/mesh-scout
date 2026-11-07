import argparse
from pathlib import Path
import re
import sys
from p05.seal import encode,read,sha
from .job import generate


def main(argv=None):
    p=argparse.ArgumentParser(description="Build and bake a separate quad eyelid from an approved P06 handoff")
    p.add_argument("--request",required=True,type=Path)
    p.add_argument("--request-sha",required=True)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args(argv)
    try:
        dst=generate(args.request,args.request_sha,args.out)
        print(encode({"status":"PATCH_VERIFIED","job":dst.relative_to(args.out.resolve()).as_posix(),
                      "manifest_sha256":sha(read(dst/"manifest.json",32768))}).decode())
        return 0
    except (Exception,KeyboardInterrupt) as e:
        reason=str(e)
        reason="HOLD_CANCELLED" if isinstance(e,KeyboardInterrupt) else reason if re.fullmatch(r"HOLD_[A-Z0-9_]{1,96}",reason) else "HOLD_INVALID_INPUT"
        print(encode({"status":"HOLD","reason":reason}).decode(),file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())

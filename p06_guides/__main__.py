"""Offline entry point. Native file creation is a separate mayapy operation on the copy."""
import argparse
import re
import sys
from pathlib import Path
from p05.seal import encode,read,sha
from .job import generate


def main():
    p=argparse.ArgumentParser(description="Fit native editable guide definitions to confirmed facial bands.")
    for key in ("run","original","reports","evidence-sha","out-root","analysis","analysis-sha","seeds","sheet",
                "sheet-sha","decisions","semantic","semantic-sha","proposal","proposal-sha"):
        p.add_argument("--"+key,required=True)
    args=vars(p.parse_args())
    try:
        data=generate(**args)
        print(encode({"status":"GUIDES_VERIFIED","job":data.relative_to(Path(args["out_root"]).resolve()).as_posix(),
                      "manifest_sha256":sha(read(data/"manifest.json",32768))}).decode())
        return 0
    except (Exception,KeyboardInterrupt) as exc:
        reason=str(exc)
        if isinstance(exc,KeyboardInterrupt):reason="HOLD_CANCELLED"
        if not re.fullmatch(r"HOLD_[A-Z0-9_]{1,96}",reason):reason="HOLD_INVALID_INPUT"
        print(encode({"status":"HOLD","reason":reason}).decode(),file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())

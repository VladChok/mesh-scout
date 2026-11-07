"""Offline commands for facial markup and source-edge proposals."""
import argparse
import re
import sys
from p05.seal import encode, read, sha


def main(argv=None):
    parser=argparse.ArgumentParser(description="Prepare and review facial guides on a completed FORGE import")
    commands=parser.add_subparsers(dest="operation",required=True)
    shared=("run","original","reports","evidence-sha","out-root","analysis","analysis-sha")
    extra={"prepare":("seeds",),"review-sheet":("seeds","sheet","sheet-sha","decisions"),
           "propose":("decisions","plan","plan-sha")}
    for command, fields in extra.items():
        sub=commands.add_parser(command)
        for field in (*shared,*fields):
            sub.add_argument("--"+field,required=True)
    values=vars(parser.parse_args(argv))
    command=values.pop("operation")
    try:
        if command=="propose":
            from .proposal import propose
            output=propose(**values)
            name="proposal.json"
        else:
            from .sheet import prepare, review_from_sheet
            output=(prepare if command=="prepare" else review_from_sheet)(**values)
            name="manifest.json" if command=="prepare" else "plan.json"
        from pathlib import Path
        print(encode({"status":"SAVED","job":output.relative_to(Path(values["out_root"]).resolve()).as_posix(),"file":name,
                      "sha256":sha(read(output/name,192 << 20))}).decode())
    except (Exception,KeyboardInterrupt) as exc:
        reason=str(exc)
        if isinstance(exc,KeyboardInterrupt):
            reason="HOLD_CANCELLED"
        elif isinstance(exc,ModuleNotFoundError) and exc.name in ("numpy","PIL"):
            reason="HOLD_PREVIEW_DEPENDENCIES"
        elif not re.fullmatch(r"HOLD_[A-Z0-9_]{1,96}",reason):
            reason="HOLD_INVALID_INPUT"
        print(encode({"status":"HOLD","reason":reason}).decode(),file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())

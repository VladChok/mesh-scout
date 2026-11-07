import argparse
import re
import sys
from .pipeline import analyze, review_plan
from .forge_handoff import analyze_forge_job
from .seal import encode, read, sha


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline structural analysis of a sealed FORGE import")
    subs = parser.add_subparsers(dest="operation", required=True)
    for name in ("analyze", "review-plan"):
        sub = subs.add_parser(name)
        for key in ("run","original","reports","evidence-sha","out-root"):
            sub.add_argument("--"+key, required=True)
        if name == "review-plan":
            for key in ("analysis","analysis-sha","decisions"):
                sub.add_argument("--"+key, required=True)
    handoff = subs.add_parser("analyze-forge-job")
    for key in ("operator","operator-sha","run-name","evidence-sha","out-root"):
        handoff.add_argument("--"+key,required=True)
    args = vars(parser.parse_args(argv))
    mode = args.pop("operation")
    try:
        folder = {"analyze":analyze,"analyze-forge-job":analyze_forge_job,"review-plan":review_plan}[mode](**args)
        print(encode(dict(status="SAVED", job=folder.name,
                          artifact_sha256=sha(read(folder / ("plan.json" if mode=="review-plan" else "analysis.json"),64<<20)))).decode())
        return 0
    except (Exception, KeyboardInterrupt) as e:
        raw = str(e)
        code = ("HOLD_CANCELLED" if isinstance(e,KeyboardInterrupt) else
                raw if re.fullmatch("HOLD_[A-Z0-9_]{1,96}",raw) else "HOLD_INVALID_INPUT")
        print(encode(dict(status="HOLD",reason=code)).decode(), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

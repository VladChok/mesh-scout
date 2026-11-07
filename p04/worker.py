"""Fixed child entry: exact RC02 intake + public read-only diagnose + verified evidence."""
import os
from pathlib import Path
import re
import sys

# -I deliberately excludes cwd; only this reviewed companion directory is added.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from adapter import canonical, digest, read_file, require, strict_json
from pins import verify_release
from summary import from_reports


def main():
    require(sys.stdin.buffer.readline(32) == b'P04_GO\n', 'HOLD_PROCESS_CONTAINMENT')
    raw = read_file(Path(sys.argv[1]), 32768)
    require(digest(raw) == sys.argv[2], 'HOLD_REQUEST_PIN')
    request = strict_json(raw)
    release = verify_release(request['release'])
    scripts = release / 'maya-toolkit' / 'scripts'
    scout = release / 'mesh-scout' / 'p09' / 'payload' / 'maya'
    sys.path[:0] = [str(scripts), str(scout)]
    # inspect_asset's CLI process must resolve the exact verified release too.
    os.environ['PYTHONPATH'] = os.pathsep.join([str(scripts), str(scout)])
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    from mesh_scout_forge import resolve_received_glb
    from maya_toolkit.forge.project import inspect_asset
    binding = request['binding']
    payload = resolve_received_glb(Path(request['imports_root']), binding['job_uuid'],
                                   binding['receipt_sha256'], binding['source_glb_sha256'])
    proof = inspect_asset(payload, binding['source_glb_sha256'], Path(request['config']),
                          config_sha256=request['config_sha256'])
    proof['summary'] = from_reports(proof)
    # Read-only diagnose verifies its report, visual manifest, images and source pins.
    resolve_received_glb(Path(request['imports_root']), binding['job_uuid'],
                         binding['receipt_sha256'], binding['source_glb_sha256'])
    verify_release(release)
    evidence = dict(schema='mesh-scout-forge-p04-evidence/v1', binding=binding, forge=proof,
                    mutations=[], repairs=[], exports=[], asset_acceptance='NOT_VERIFIED')
    (Path(request['run']) / 'evidence.json').write_bytes(canonical(evidence))
    print(canonical(proof).decode('utf8'))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        message = str(exc)
        # RC02 may append a local job/path context. Preserve the fixed reason code,
        # never that trailing context, so unsupported profiles stay understandable.
        match = re.match(r'^(HOLD_[A-Z0-9_]{1,96})(?:$|[ :])', message)
        code = match.group(1) if match else 'HOLD_FORGE_DIAGNOSTIC'
        print(canonical(dict(status='HOLD', reason=code)).decode())
        raise SystemExit(2)

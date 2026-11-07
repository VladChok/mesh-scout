"""Task-local one-click demo. Opens a NEW isolated Maya with an owned test cube."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import time
from uuid import uuid4


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_bundle(root, expected):
    manifest = root/'bundle.json'
    if sha(manifest) != expected:
        raise ValueError('HOLD_DEMO_MANIFEST_PIN')
    cfg = json.loads(manifest.read_bytes())
    if cfg.get('schema') != 'mesh-scout-p04-operator-demo/v1':
        raise ValueError('HOLD_DEMO_MANIFEST')
    actual={p.relative_to(root).as_posix() for p in (root/'repo').rglob('*') if p.is_file()}
    expected_files={name for name in cfg['files'] if name.startswith('repo/')}
    if actual != expected_files:
        raise ValueError('HOLD_DEMO_SOURCE_INVENTORY')
    for name, pin in cfg['files'].items():
        rel = PurePosixPath(name)
        if rel.is_absolute() or '..' in rel.parts or '\\' in name:
            raise ValueError('HOLD_DEMO_PATH')
        file = root/name
        if not file.resolve().is_relative_to(root) or sha(file) != pin:
            raise ValueError('HOLD_DEMO_SOURCE_PIN')
    sys.path.insert(0,str(root/'repo/p04'))
    from pins import verify_release
    local = json.loads((root/'config.json').read_bytes())
    verify_release(local['release'])
    if sha(root/'config.json') != cfg['local_config_sha256']:
        raise ValueError('HOLD_DEMO_CONFIG_PIN')
    return cfg


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args(argv)
    root=Path(__file__).resolve().parents[3]
    cfg=verify_bundle(root,args.manifest_sha256)
    if args.verify_only:
        print('P04_DEMO_READY · exact source/config/RC02 verified · no Maya launched')
        return 0
    output=root/'runs'/('demo-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid4().hex[:8])
    print('P04 demo: a NEW isolated Maya will open with an owned test cube.',flush=True)
    print('Press Inspect in FORGE yourself. Close that QA Maya normally when finished.',flush=True)
    print('Existing Maya scenes/profiles are not connected. This QA session is bounded to 24 hours.',flush=True)
    argv=[sys.executable,'-I','-B',str(root/'repo/p04/ui/gui_driver.py'),
          '--local-config',str(root/'config.json'),'--local-config-sha256',cfg['local_config_sha256'],
          '--out',str(output),'--demo']
    return subprocess.run(argv,cwd=root,check=False).returncode


if __name__=='__main__':
    raise SystemExit(main())

"""Build the optional lab with a verified, local NetworkX wheel."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


HERE = Path(__file__).resolve().parent


def windows_baseline(raw):
    """Keep the pinned Windows release bytes when Git checks out LF in CI."""
    return raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')


def build(output, wheel):
    pins = json.loads((HERE / 'donors.json').read_bytes())
    wheel_pin = next(row for row in pins['artifacts'] if row['name'].endswith('.whl'))
    sources = {name: (HERE / name).read_bytes() for name in (
        '__init__.py', 'launch.py', 'v2_panel.py', 'hybrid_pairing.py', 'quad_pairing.py',
        'normal_policy.py', 'mesh_incidence.py', 'README.md', 'donors.json')}
    baseline = 'deps/MeshScout_Quads.py'
    solver = f'donors/{wheel_pin["name"]}'
    sources[baseline] = windows_baseline((HERE.parent / 'MeshScout_Quads.py').read_bytes())
    sources[solver] = wheel.read_bytes()
    checksums = {name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()}
    if (checksums[baseline] != pins['comparison_baseline']['MeshScout_Quads.py_sha256'] or
            checksums[solver] != wheel_pin['sha256']):
        raise ValueError('Maya baseline or NetworkX SHA-256 mismatch')
    with ZipFile(output, 'x', ZIP_DEFLATED) as archive:
        for name, raw in sorted(sources.items()):
            archive.writestr(name, raw)
        archive.writestr('SHA256SUMS.txt', ''.join(f'{value}  {name}\n' for name, value in sorted(checksums.items())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--wheel', required=True, type=Path)
    args = parser.parse_args()
    build(args.output, args.wheel)

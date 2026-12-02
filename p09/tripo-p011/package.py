"""Build versioned Windows Workbench and Smart Quads kits."""
import argparse
import io
from pathlib import Path
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import sys


HERE = Path(__file__).resolve().parent
P01 = HERE.parent / 'tripo-p01'
DATE = (2026, 12, 2, 0, 0, 0)


def archive(files, stream):
    with ZipFile(stream, 'w') as draft:
        for name, data in sorted(files.items()):
            draft.writestr(ZipInfo(name, DATE), data, ZIP_DEFLATED)


def batch(line):
    return ('@echo off\r\n' + line + '\r\n').encode('ascii')


def build(output, p012=False):
    sys.path.insert(0, str(P01))
    from package import build as package_p01

    with tempfile.TemporaryDirectory(prefix='mesh-scout-p011-') as folder:
        previous = Path(folder) / 'p01.zip'
        package_p01(previous)
        with ZipFile(previous) as source:
            files = {f'p09/tripo-p01/{name}': source.read(name) for name in source.namelist()}
    files['p09/tripo-p01/dependencies/mesh_scout_maya.py'] = (HERE.parent / 'payload/maya/mesh_scout_maya.py').read_bytes()
    for name in ('workbench.py', 'production.py', 'compare.py', 'tolerance.py', 'dcc_worker.py', 'maya_glb.py',
                 'reference_normals.py',
                 'launch.py', 'MeshScout_Production.py', 'update.ps1'):
        files[f'p09/tripo-p011/{name}'] = (HERE / name).read_bytes()
    if p012:
        del files['p09/tripo-p01/repair_blender.py']
    else:
        init = (HERE / 'blender_addon.py').read_bytes()
        addon = {'mesh_scout_production/__init__.py': init}
        addon.update({f'mesh_scout_production/kit/{name}': raw for name, raw in files.items() if '/browser/' not in name})
        addon_stream = io.BytesIO()
        archive(addon, addon_stream)
        files['MeshScout-P011-Blender.zip'] = addon_stream.getvalue()
    release = 'P012' if p012 else 'P011'
    label = 'P012-Maya' if p012 else release
    documentation = P01.parent / 'tripo-p012' if p012 else HERE
    files['README.md'] = (documentation / 'README.md').read_bytes()
    files['QA.md'] = (documentation / 'QA.md').read_bytes()
    for dcc in (('Maya',) if p012 else ('Maya', 'Blender')):
        files[f'Start {dcc}.cmd'] = batch('py -3 -B "%~dp0p09\\tripo-p011\\launch.py" ' + dcc.lower() + '\r\nif errorlevel 1 pause')
    if p012:
        for name in ('stage_browser.py', 'browser/normals.patch'):
            files[f'p09/tripo-p012/{name}'] = (documentation/name).read_bytes()
    for action, command in [('Prepare', '-Phase Prepare'), ('Rehearse', '-Phase Scratch'),
                            ('Apply after approval', '-Phase Apply -OwnerApproved'), ('Rollback after approval', '-Phase Rollback -OwnerApproved')]:
        files[f'{action} update.cmd'] = batch(f'pwsh -NoProfile -File "%~dp0p09\\tripo-p011\\update.ps1" '
                                              f'-Release {release} -Transaction "%~dp0{release}-prepared" {command}\r\npause')
    with (output / f'MeshScout-{label}-Workbench.zip').open('xb') as stream:
        archive(files, stream)

    quad = {name: raw for name, raw in files.items() if '/dependencies/' in name}
    if p012:
        quad = {name: raw for name, raw in quad.items() if '/p05/' in name or name.endswith('/mesh_scout_clean_topology.py')}
    for name in ('quad_tool.py', 'smart_quads.py', 'compare.py', 'launch.py'):
        quad[f'p09/tripo-p011/{name}'] = (HERE / name).read_bytes()
    quad['README.md'] = (documentation / 'QUADS.md').read_bytes()
    quad['Decode GLB polygons.cmd'] = batch('py -3 -B "%~dp0p09\\tripo-p011\\launch.py" quads\r\nif errorlevel 1 pause')
    for name in ('MeshScout_Diagonals.py', 'MeshScout_Quads.py', 'README.md'):
        quad[f'Maya/{name}'] = (HERE.parent / 'tools/maya-quads' / name).read_bytes()
    with (output / f'MeshScout-{label}-Quads.zip').open('xb') as stream:
        archive(quad, stream)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='Existing output directory')
    parser.add_argument('--p012', action='store_true', help='Build the Maya-first P01.2 release kits')
    args = parser.parse_args()
    build(args.output.resolve(strict=True), args.p012)

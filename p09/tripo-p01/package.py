"""Reproducibly package the P01 scene tool and isolated browser staging kit."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from stage_browser import FILES, sha


HERE = Path(__file__).resolve().parent
P09 = HERE.parent
REPO = P09.parent


def build(path):
    files = {name: HERE / name for name in ('README.md', 'NATIVE.md', 'QA.md', 'repair.py', 'repair_scene.py',
                                           'repair_blender.py', 'repair_maya.py', 'stage_browser.py')}
    for name in (*FILES, 'popup.patch', 'webglripper-geometry.patch'):
        files[f'browser/{name}'] = HERE / 'browser' / name
    for name in ('mesh_scout_geometry_repair.py', 'mesh_scout_clean_topology.py',
                 'mesh_scout_clean_maya.py', 'mesh_scout_clean_blender.py', 'maya_convert.py'):
        files[f'dependencies/{name}'] = P09 / 'payload/maya' / name
    for name in ('__init__.py', 'geometry_input.py', 'seal.py'):
        files[f'dependencies/p05/{name}'] = REPO / 'p05' / name
    files['dependencies/mesh_scout_receiver.py'] = P09 / 'candidates/p033-image64/backend/mesh_scout_receiver.py'
    files['LICENSE'] = P09 / 'payload/extension/LICENSE'
    files['browser/WebGLRipper-LICENSE'] = P09 / 'payload/extension/vendor/webglripper/LICENSE'
    with ZipFile(path, 'x') as archive:
        for name, source in sorted(files.items()):
            archive.writestr(ZipInfo(name, (2026, 12, 2, 0, 0, 0)), source.read_bytes(), ZIP_DEFLATED)
    print(sha(path), path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new .zip path in an existing directory')
    build(parser.parse_args().output.resolve())

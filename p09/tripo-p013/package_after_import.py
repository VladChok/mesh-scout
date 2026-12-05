"""Build the Maya After Import zip without modifying an installed release."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
P09 = HERE.parent
FILES = {
    'README.md': HERE / 'README.md',
    'p09/tripo-p01/repair_maya.py': P09 / 'tripo-p01/repair_maya.py',
    'p09/tripo-p01/repair_scene.py': P09 / 'tripo-p01/repair_scene.py',
    'p09/tools/maya-quads/MeshScout_Quads.py': P09 / 'tools/maya-quads/MeshScout_Quads.py',
    'p09/tools/maya-quads/v2_lab/mesh_incidence.py': P09 / 'tools/maya-quads/v2_lab/mesh_incidence.py',
    'p09/tools/maya-quads/v2_lab/quad_pairing.py': P09 / 'tools/maya-quads/v2_lab/quad_pairing.py',
    'LICENSE': P09 / 'payload/extension/LICENSE',
}
for name in ('MeshScout_AfterImport.py', 'maya_after_import.py', 'import_job.py', 'scene_worker.py',
             'local_seams.py', 'quad_guard.py', 'after_import_service.py', 'presentation.py'):
    FILES[f'p09/tripo-p013/{name}'] = HERE / name
for name in ('mesh_scout_clean_maya.py', 'mesh_scout_clean_topology.py', 'mesh_scout_geometry_repair.py'):
    FILES[f'p09/tripo-p01/dependencies/{name}'] = P09 / 'payload/maya' / name

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    out = parser.parse_args().output
    with ZipFile(out, 'x') as archive:
        for name, source in sorted(FILES.items()):
            archive.writestr(ZipInfo(name, (2026, 12, 3, 0, 0, 0)), source.read_bytes(), ZIP_DEFLATED)

"""Preview or apply Mesh Scout Geometry Repair in an isolated DCC process."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('preview', 'apply'))
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True, help='new output folder')
    parser.add_argument('--preview', type=Path, help='previous preview report.json, required for apply')
    parser.add_argument('--safe-parts', action='store_true', help='keep ambiguous parts unchanged')
    parser.add_argument('--tolerance-percent', type=float, choices=(0.0, 0.001, 0.005, 0.01), default=0.0)
    dcc = parser.add_mutually_exclusive_group(required=True)
    dcc.add_argument('--blender', type=Path)
    dcc.add_argument('--mayapy', type=Path)
    args = parser.parse_args()
    if (args.mode == 'apply') != bool(args.preview):
        parser.error('apply requires --preview; preview does not accept it')
    app = (args.blender or args.mayapy).resolve(strict=True)
    source = args.source.resolve(strict=True)
    out = args.out.resolve()
    suffixes = ('.glb', '.blend') if args.blender else ('.ma',)
    if not source.is_file() or source.suffix.lower() not in suffixes:
        parser.error(f'choose a trusted local {" or ".join(suffixes)} file')
    if not app.is_file() or out.exists():
        parser.error('choose a DCC executable and a new output directory')
    preview = args.preview.resolve(strict=True) if args.preview else '-'
    script = Path(__file__).with_name('repair_scene.py')
    env = os.environ.copy()
    for name in ('PYTHONPATH', 'PYTHONSTARTUP', 'PYTHONHOME', 'MAYA_SCRIPT_PATH',
                 'MAYA_MODULE_PATH', 'MAYA_PLUG_IN_PATH', 'MAYA_PROJECT', 'XBMLANGPATH',
                 'MAYA_LOCATION', 'BLENDER_USER_RESOURCES', 'BLENDER_SYSTEM_SCRIPTS'):
        env.pop(name, None)
    out.mkdir()
    config = out / 'dcc-profile'
    config.mkdir()
    env.update(PYTHONDONTWRITEBYTECODE='1', MAYA_APP_DIR=str(config),
               MAYA_SKIP_USERSETUP_PY='1', PYTHONNOUSERSITE='1',
               BLENDER_USER_CONFIG=str(config), BLENDER_USER_SCRIPTS=str(config),
               BLENDER_USER_EXTENSIONS=str(config))
    argv = ['--', 'blender' if args.blender else 'maya', args.mode, str(source), str(out), str(preview)]
    if args.safe_parts:
        argv.append('--safe-parts')
    if args.tolerance_percent:
        argv.extend(('--tolerance-percent', str(args.tolerance_percent)))
    if args.blender:
        command = [str(app), '--background', '--factory-startup', '--disable-autoexec',
                   '--python-exit-code', '1', '--python', str(script), *argv]
    else:
        command = [str(app), '-s', '-B', str(script), *argv]
    try:
        with (out / 'dcc.log').open('wb') as log:
            result = subprocess.run(command, env=env, cwd=out, stdout=log,
                                    stderr=subprocess.STDOUT, timeout=600)
    except subprocess.TimeoutExpired:
        print(f'DCC timed out. See {out / "dcc.log"}', file=sys.stderr)
        return 1
    print(out / ('report.json' if (out / 'report.json').exists() else 'dcc.log'))
    return result.returncode


if __name__ == '__main__':
    sys.exit(main())

"""Stage P01.2 in a fresh folder, leaving the accepted working profile alone."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'tripo-p01/stage_browser.py'
P011_FILES = {
    'manifest.json': 'f4f703915de3e4e4ad53186d25578eea13189461f6292df71780574d4b88c006',
    'popup.html': '9175816f0acbfc64ee9522dd00576813c7c294cbd85d4f0afd6c432ac8c632f2',
    'vendor/webglripper/webglripper.js': '625f72b905e1e8be5c12f3df24b3d457b69386a7642c23068850d591fbe42482',
    'tripo-p01-worker.js': '993af0bbf3d8c7db67edc92c2eedd5a8359aff9e07dea50e4c42a357daaea017',
    'tripo-intake-core.js': 'dae2e8c92e66840c333a5e9399cbceb548566a3552313de1a2d3e591a8ed7c9a',
    'tripo-intake-worker.js': '451f3f8b5431870b9240123fdaf07251efec24f3d12f331ad2ed88d34e104de7',
    'tripo-intake-page.js': '57b0937904b99d35fe847e0e0ffb155f9bb04f5d215c8ecebfc8523bb97696fd',
    'tripo-intake.html': 'ffee527c10b47eae7daa1f954d1ac69d8be4d389f056e1723381bdebcf99bb5e',
    'tripo-intake.css': 'cd2a872e07be6967f8ead3bf145052afcce1b069bbc5c55fd52de2b4edf6a13d',
}
VENDOR_SHA = '3a488ee05d05322dd8e2293cd26388cb3bf98991696f1e3b13380b57b66f6135'


def base_stager():
    spec = importlib.util.spec_from_file_location('base_stage', BASE)
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    return baseline


def update_pins():
    baseline = base_stager()
    p034 = {name: baseline.PINS.get(name) for name in P011_FILES}
    return {'before': {'P034': p034, 'P011': P011_FILES},
            'after': {**P011_FILES, baseline.VENDOR: VENDOR_SHA}}


def stage_p011(installed, maya_scripts, root, baseline):
    baseline.plain(installed)
    baseline.plain(maya_scripts)
    baseline.verify(installed, {baseline.COHORT: baseline.PINS[baseline.COHORT]})
    cohort = json.loads((installed / baseline.COHORT).read_bytes())
    pins = {**cohort['extensionFiles'], **P011_FILES}
    baseline.verify(installed, pins)
    baseline.verify(maya_scripts, cohort['receiverFiles'])
    root.mkdir()
    for source in sorted(installed.rglob('*')):
        destination = root / source.relative_to(installed)
        if baseline.plain(source).is_dir():
            destination.mkdir()
        else:
            shutil.copyfile(source, destination)
    baseline.verify(root, pins)
    baseline.verify(installed, pins)
    baseline.verify(maya_scripts, cohort['receiverFiles'])


def stage(installed, maya_scripts, output):
    output = output.resolve()
    if output.exists() or output.is_relative_to(installed.resolve()) or output.is_relative_to(maya_scripts.resolve()):
        raise FileExistsError(output)
    baseline = base_stager()
    git = shutil.which('git')
    if not git:
        raise ValueError('Git is required to apply the reviewed browser patch')
    with tempfile.TemporaryDirectory(prefix='p012-browser-', dir=output.parent) as temp:
        root = Path(temp) / 'candidate'
        if baseline.sha(baseline.plain(installed / 'manifest.json')) == P011_FILES['manifest.json']:
            stage_p011(installed, maya_scripts, root, baseline)
        else:
            baseline.stage(installed, maya_scripts, root)
        patch = str(HERE / 'browser/normals.patch')
        apply = [git, '-c', 'core.autocrlf=true', 'apply', '--no-index']
        subprocess.run([*apply, '--check', patch], cwd=root, check=True)
        subprocess.run([*apply, patch], cwd=root, check=True)
        baseline.verify(root, update_pins()['after'])
        root.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed', type=Path)
    parser.add_argument('--maya-scripts', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--update-pins', action='store_true')
    args = parser.parse_args()
    if args.update_pins:
        print(json.dumps(update_pins()))
    elif args.installed and args.maya_scripts and args.out:
        stage(args.installed, args.maya_scripts, args.out.resolve())
    else:
        parser.error('Supply --installed, --maya-scripts and --out')

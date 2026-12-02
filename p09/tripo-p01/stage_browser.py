"""Build a separate Mesh Scout P01 unpacked Chrome extension from the accepted Windows cohort."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
VENDOR = 'vendor/webglripper/webglripper.js'
COHORT = 'recovery-machine-cohort.json'
PINS = {
    COHORT: '4eab50f83275ea7f524b6c841e61095fbf25a343affc6528f26751871f9229c4',
    VENDOR: '3e4c942df8f557c5bba27d269aa3d73ae474bee136a88189cb6fe6feea2c6dac',
    'manifest.json': '2c1919fd7889fa6fb1fbe2d454b11c06f3bc7e015f5cff58dad995d7f99a6687',
    'popup.html': '65f41318982620778e177eff723c0f53d06babf7820f3b3b8a940afa8d9cbb78',
}
FILES = ('tripo-p01-worker.js', 'tripo-intake-core.js', 'tripo-intake-worker.js',
         'tripo-intake-page.js', 'tripo-intake.html', 'tripo-intake.css')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def plain(path):
    value = path.lstat()
    if (not (stat.S_ISDIR(value.st_mode) or stat.S_ISREG(value.st_mode)) or
            getattr(value, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f'Unsupported link or special file: {path.name}')
    return path


def verify(root, pins):
    for name, expected in pins.items():
        if sha(plain(root / name)) != expected:
            raise ValueError(f'Installed source does not match the verified cohort: {name}')


def stage(installed, maya_scripts, out):
    installed = plain(installed.absolute()).resolve(strict=True)
    maya_scripts = plain(maya_scripts.absolute()).resolve(strict=True)
    out = out.resolve()
    if out.exists() or any(out == src or out.is_relative_to(src) for src in (installed, maya_scripts)):
        raise ValueError('Select a new directory outside the current installation')
    verify(installed, PINS)
    cohort = json.loads((installed / COHORT).read_bytes())
    verify(installed, cohort['extensionFiles'])
    verify(maya_scripts, cohort['receiverFiles'])
    git = shutil.which('git')
    if not git:
        raise ValueError('Git is required to apply the reviewed extension patches')
    browser = ROOT / 'browser'
    with tempfile.TemporaryDirectory(prefix='mesh-scout-p01-', dir=out.parent) as temporary:
        folder = Path(temporary) / 'extension'
        folder.mkdir()
        for source in sorted(installed.rglob('*')):
            dest = folder / source.relative_to(installed)
            if plain(source).is_dir():
                dest.mkdir()
            else:
                shutil.copyfile(source, dest)
        verify(folder, {**PINS, **cohort['extensionFiles']})
        for name in ('popup.patch', 'webglripper-geometry.patch'):
            command = [git, '-c', 'core.autocrlf=false', 'apply', '--no-index']
            subprocess.run([*command, '--check', str(browser / name)], cwd=folder, check=True)
            subprocess.run([*command, str(browser / name)], cwd=folder, check=True)
        manifest_path = folder / 'manifest.json'
        manifest = json.loads(manifest_path.read_bytes())
        manifest['background']['service_worker'] = 'tripo-p01-worker.js'
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n',
                                 encoding='utf-8', newline='\n')
        for name in FILES:
            with (folder / name).open('xb') as output:
                output.write((browser / name).read_bytes())
        verify(folder, cohort['extensionFiles'])
        verify(installed, {**PINS, **cohort['extensionFiles']})
        verify(maya_scripts, cohort['receiverFiles'])
        if out.exists():
            raise FileExistsError(out)
        folder.rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed', type=Path, required=True, help='installed Mesh Scout extension directory')
    parser.add_argument('--maya-scripts', type=Path, required=True, help='paired Maya receiver script directory')
    parser.add_argument('--out', type=Path, required=True, help='new extension stage folder, parent must already exist')
    args = parser.parse_args()
    stage(args.installed, args.maya_scripts, args.out)
    print(args.out.resolve())


if __name__ == '__main__':
    main()

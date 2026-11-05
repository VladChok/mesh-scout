"""Run one isolated P02 DCC test cohort using the stock converter and mayapy.

Use --fixtures for owned offline controls or --handoff for the Ripper worker's
four real capture manifests, GLBs and extracted PNGs.
The caller supplies an unused scratch directory. No listener or GUI is used.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
PAYLOAD = REPO / 'p09/payload/maya'
TESTS = REPO / 'p09/tests'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_glb(path):
    raw = path.read_bytes()
    magic, version, size, length, tag = struct.unpack_from('<4sIII4s', raw)
    assert (magic, version, size, tag) == (b'glTF', 2, len(raw), b'JSON')
    doc = json.loads(raw[20:20 + length])
    end = 20 + length
    nbytes, binary_tag = struct.unpack_from('<I4s', raw, end)
    binary = raw[end + 8:]
    assert binary_tag == b'BIN\0' and len(binary) == nbytes
    assert len(doc['buffers']) == 1 and 'uri' not in doc['buffers'][0]
    images = []
    for image in doc.get('images', []):
        assert 'uri' not in image and image['mimeType'] == 'image/png'
        view = doc['bufferViews'][image['bufferView']]
        offset = view.get('byteOffset', 0)
        png = binary[offset:offset + view['byteLength']]
        assert view['buffer'] == 0 and png.startswith(b'\x89PNG\r\n\x1a\n')
        assert len(png) == view['byteLength']
        images.append(hashlib.sha256(png).hexdigest())
    return doc, binary, images


def isolated_env(work):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(('MAYA_', 'MESHSCOUT_', 'BLENDER_', 'PYTHON', 'QT_'))
           and key not in ('XBMLANGPATH', 'MAYAVERSION')}
    directories = {'MAYA_APP_DIR': 'maya', 'MAYA_PROJECT': 'project', 'MAYA_SCRIPT_PATH': 'scripts',
                   'MAYA_MODULE_PATH': 'modules', 'MESHSCOUT_MAYA_IMPORT_ROOT': 'receipts',
                   'LOCALAPPDATA': 'local', 'APPDATA': 'roaming', 'TEMP': 'tmp', 'TMP': 'tmp',
                   'USERPROFILE': 'profile', 'HOME': 'profile', 'BLENDER_USER_RESOURCES': 'blender',
                   'XDG_CACHE_HOME': 'cache', 'XDG_CONFIG_HOME': 'config'}
    for key, subdir in directories.items():
        directory = work / subdir
        directory.mkdir(exist_ok=True)
        env[key] = str(directory)
    env.update(MAYA_SKIP_USERSETUP_PY='1', MAYA_DISABLE_CIP='1', MAYA_DISABLE_CER='1',
               PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1', MESHSCOUT_P02_QA_ROOT=str(work))
    return env


def run_logged(command, label, work, env, report):
    # Preserve complete merged DCC output privately. Export the same stream with
    # run/profile/install paths redacted, including on an unsuccessful exit.
    path = work / (label + '.private.log')
    with path.open('wb') as stream:
        proc = subprocess.run(command, cwd=work, env=env, stdout=stream, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    raw = path.read_bytes()
    try:
        log = raw.decode('utf-8')
    except UnicodeDecodeError:
        log = raw.decode('mbcs', errors='replace')
    redactions = [(work, '<QA>'), (REPO, '<CHECKOUT>'), (Path(command[0]).parent, '<BIN>')]
    for key in ('USERPROFILE', 'LOCALAPPDATA', 'APPDATA'):
        if os.environ.get(key):
            redactions.append((Path(os.environ[key]), '<USER_PATH>'))
    for old, new in sorted(redactions, key=lambda pair: len(str(pair[0])), reverse=True):
        for variant in (str(old), old.as_posix()):
            log = re.sub(re.escape(variant), lambda _: new, log, flags=re.I)
    log = re.sub(r'(?i)\b[A-Z]:[\\/][^\n\r\"<>|]*', '<LOCAL_PATH>', log)
    out = work / 'evidence' / (label + '.txt')
    out.write_text(log.replace('\r\r\n', '\n').replace('\r\n', '\n'), encoding='utf-8')
    report['processes'].append({'stage': label, 'executable': Path(command[0]).name,
                                'returncode': proc.returncode, 'public_log_sha256': sha(out)})
    write_json(work / 'evidence/run.json', report)
    if proc.returncode:
        raise RuntimeError(f'{label} exited {proc.returncode}, see {out.name}')
    return log


def prepare(args, work, env, report):
    inputs = work / 'inputs'
    inputs.mkdir()
    if args.fixtures:
        node = shutil.which('node')
        if not node:
            raise RuntimeError('Node required for owned P09.6 controls')
        run_logged([node, str(TESTS / 'p096_fixtures.js'), str(work / 'generated')],
                   'fixture-generator', work, env, report)
        cases = []
        for name, parts, reason in [('two-textures', 2, None),
                                    ('missing-uv', 0, 'CLEAN_SOURCE_ATTRIBUTES_HOLD'),
                                    ('missing-image', 0, 'MATERIAL_HOLD')]:
            original = work / 'generated' / (name + '.glb')
            shutil.copyfile(original, inputs / original.name)
            cases.append({'case': name, 'source_kind': 'owned-offline-P09.6-control',
                          'source_sha256': sha(original), 'parts': parts, 'expected_reason': reason})
        return cases
    cases = []
    for name, parts, image_count, reason in [('cube', 1, 1, None), ('two-parts', 2, 2, None),
                                             ('missing-uv', 1, 1, 'CLEAN_SOURCE_ATTRIBUTES_HOLD'),
                                             ('missing-texture', 1, 0, 'MATERIAL_HOLD')]:
        sidecar = args.handoff / (name + '.json')
        trace = load_json(sidecar)
        capture = trace['capture']
        assert trace['state_engine'] == 'ripper' and capture['advanced_corner_checks']
        assert capture['glb'] == name + '.glb' and len(capture['meshes']) == parts
        source = args.handoff / (name + '.glb')
        assert sha(source) == capture['sha256'], 'Capture manifest GLB SHA mismatch'
        copy = inputs / source.name
        shutil.copyfile(source, copy)
        doc, _, embedded = read_glb(copy)
        assert doc['asset']['generator'] == 'WebGL Ripper 1.3.2'
        assert len(embedded) == len(set(embedded)) == len(capture['images']) == image_count
        for i, (image, checksum) in enumerate(zip(capture['images'], embedded)):
            assert image['file'] == f'{name}-image-{i}.png'
            assert sha(args.handoff / image['file']) == image['sha256'] == checksum
        primitives = [p for m in doc['meshes'] for p in m['primitives']]
        assert all(('TEXCOORD_0' in p['attributes']) == (name != 'missing-uv') for p in primitives)
        cases.append(dict(case=name, source_kind='browser-worker-handoff', source_sha256=capture['sha256'],
                          handoff_manifest_sha256=sha(sidecar), captured_at=doc['asset']['extras']['capturedAt'],
                          parts=parts, expected_reason=reason))
    return cases


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    p.add_argument('--blender', required=True, type=Path)
    p.add_argument('--mayapy', required=True, type=Path)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--fixtures', action='store_true')
    source.add_argument('--handoff', type=Path)
    args = p.parse_args()
    work = args.work.resolve()
    assert not sys.flags.optimize and not work.exists(), 'Use a new scratch directory'
    assert args.blender.is_file() and args.blender.name.lower() == 'blender.exe'
    assert args.mayapy.is_file() and args.mayapy.name.lower() == 'mayapy.exe'
    work.mkdir(parents=True)
    (work / 'evidence').mkdir()
    env = isolated_env(work)
    report = {'started_utc': datetime.now(timezone.utc).isoformat(),
              'payload_sha256': {path.name: sha(path) for path in sorted(PAYLOAD.glob('*.py'))},
              'gui': 'NOT_RUN', 'http_transport': 'NOT_RUN', 'processes': []}
    cases = prepare(args, work, env, report)
    for row in cases:
        name = row['case']
        src = work / 'inputs' / (name + '.glb')
        _, _, row['embedded_png_sha256'] = read_glb(src)
        out = work / 'converted' / name
        log = run_logged([str(args.blender.resolve()), '--background', '--factory-startup', '--disable-autoexec',
                          '--python-exit-code', '1', '--python', str(PAYLOAD / 'maya_convert.py'),
                          '--', str(src), str(out), '--clean-maya'], 'blender-' + name, work, env, report)
        version = re.search(r'Blender (\d+\.\d+\.\d+)(?: LTS)? \(hash ([0-9a-f]+)', log)
        assert version and version[1] == '5.2.3', 'Unexpected Blender build'
        report['blender'] = {'version': version[1], 'build': version[2]}
        manifest = load_json(out / 'material_manifest.json')
        weld = load_json(out / manifest['weld_report'])
        assert sha(src) == row['source_sha256'] == manifest['source_sha256'] == weld['source_glb_sha256']
        assert sha(out / 'clean_working.glb') == manifest['working_glb_sha256'] == weld['working_glb_sha256']
        for item in manifest['images']:
            assert sha(out / 'textures' / item['name']) == item['sha256']
        assert sorted(i['sha256'] for i in manifest['images']) == sorted(set(row['embedded_png_sha256']))
        row['converted_files_sha256'] = {f.relative_to(out).as_posix(): sha(f) for f in sorted(out.rglob('*')) if f.is_file()}
        row['weld_status'] = weld['status']
        shutil.copyfile(out / manifest['weld_report'], work / 'evidence' / (name + '-weld.json'))
        shutil.copyfile(out / 'material_manifest.json', work / 'evidence' / (name + '-material.json'))
        if args.handoff and not row['expected_reason']:
            shutil.copyfile(out / 'clean_working.glb', work / 'evidence' / (name + '-working.glb'))
    write_json(work / 'cases.json', cases)
    run_logged([str(args.mayapy.resolve()), str(TESTS / 'p02_maya_capture_qa.py'), str(work)],
               'mayapy', work, env, report)
    assert all(sha(work / 'inputs' / (row['case'] + '.glb')) == row['source_sha256'] for row in cases)
    assert not list(work.rglob('*.ma')) and not list(work.rglob('*.mb'))
    report.update(cases=cases, status='PASS', scene_files_created=0, finished_utc=datetime.now(timezone.utc).isoformat())
    write_json(work / 'evidence/run.json', report)
    print('P02_DCC_PASS', len(cases))


if __name__ == '__main__':
    main()

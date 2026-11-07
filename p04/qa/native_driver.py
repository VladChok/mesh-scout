"""Prepare a fresh private QA root and run owned P03-to-FORGE fixtures.

Requires an operator-selected local config; does not discover/adopt existing jobs.
Original receipts, absolute host paths, logs and generated media stay private.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cohort(repo):
    files = list((repo / 'p04').glob('*.py')) + list((repo / 'p04/extension').glob('*.js'))
    files += list((repo / 'p04/qa').glob('*.py')) + list((repo / 'p04/qa').glob('*.cjs'))
    files += list((repo / 'p09/payload/maya').glob('*.py'))
    return {p.relative_to(repo).as_posix(): sha(p) for p in sorted(files)}


def encode(doc, binary):
    text = json.dumps(doc, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    binary += b'\0' * (-len(binary) % 4)
    return (struct.pack('<III', 0x46546c67, 2, 28 + len(text) + len(binary)) +
            struct.pack('<II', len(text), 0x4e4f534a) + text +
            struct.pack('<II', len(binary), 0x004e4942) + binary)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--local-config', type=Path, required=True)
    p.add_argument('--local-config-sha256', required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    assert sha(args.local_config) == args.local_config_sha256
    cfg = json.loads(args.local_config.read_bytes())
    repo = Path(__file__).resolve().parents[2]
    release = Path(cfg['release'])
    sys.path.insert(0, str(repo / 'p04'))
    from pins import verify_release
    verify_release(release)
    for name, pin_name in [('mayapy', 'mayapy_sha256'), ('blender', 'blender_sha256')]:
        assert sha(cfg[name]) == cfg[pin_name], name
    assert sha(Path(cfg['mayapy']).with_name('maya.exe')) == cfg['maya_exe_sha256']
    # The new root is private temporary QA state, never a user's profile or job.
    work = Path(tempfile.mkdtemp(prefix='p04qa-')).resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / 'private-root.txt').write_text(str(work), encoding='utf-8')
    for directory in ['profile', 'workspace', 'temp', 'local', 'roaming', 'blender', 'forge', 'forge/jobs']:
        (work / directory).mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ('PYTHON', 'MAYA', 'MTOA', 'ARNOLD', 'OCIO', 'QT_', 'BLENDER', 'MESHSCOUT'))}
    env.update(MAYA_APP_DIR=str(work / 'profile'), MAYA_SKIP_USERSETUP_PY='1',
               PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1', MAYA_DISABLE_CIP='1',
               MAYA_DISABLE_CER='1', LOCALAPPDATA=str(work / 'local'), APPDATA=str(work / 'roaming'),
               TEMP=str(work / 'temp'), TMP=str(work / 'temp'), BLENDER_USER_RESOURCES=str(work / 'blender'),
               PYTHONPATH=cfg['dependencies'], MESHSCOUT_MAYA_IMPORT_ROOT=str(work / 'originals'))
    subprocess.run([shutil.which('node'), str(repo / 'p09/tests/p096_fixtures.js'), str(work / 'fixtures')],
                   env=env, cwd=work, check=True, capture_output=True, timeout=30)
    subprocess.run([shutil.which('node'), str(Path(__file__).with_name('fixture.cjs')),
                    str(work / 'fixtures/p04-base.glb')], env=env, cwd=work, check=True,
                   capture_output=True, timeout=30)
    base = (work / 'fixtures/p04-base.glb').read_bytes()
    length = struct.unpack_from('<I', base, 12)[0]
    doc = json.loads(base[20:20 + length])
    binary = base[28 + length:]
    # Generate an owned diagnostic-profile fixture before treating its bytes as
    # the immutable source. This is not a conversion of an owner's original.
    doc.pop('extras', None)
    doc['materials'][0]['alphaMode'] = 'OPAQUE'
    doc['samplers'] = [dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)]
    doc['textures'][0]['sampler'] = 0
    (work / 'fixtures/p04-supported.glb').write_bytes(encode(doc, binary))
    sys.path[:0] = [str(release / 'maya-toolkit/scripts'), str(release / 'mesh-scout/p09/payload/maya')]
    from maya_toolkit.forge.diagnostic_maya import source_record
    facts = source_record(work / 'fixtures/p04-supported.glb', sha(work / 'fixtures/p04-supported.glb'))[0]
    assert facts['triangles'] == 12 and facts['texture_count'] == 1
    cases = [dict(name='supported-clean', source='p04-supported.glb', mode='clean', textures=1, meshes=1, triangles=12),
             dict(name='supported-raw', source='p04-supported.glb', mode='raw', textures=1, meshes=1, triangles=12),
             dict(name='unsupported-multi-raw', source='two-textures.glb', mode='raw', textures=2, meshes=2, triangles=24),
             dict(name='missing-image-raw', source='missing-image.glb', mode='raw', textures=0, meshes=1, triangles=12)]
    host = {k: cfg[k] for k in ('mayapy', 'mayapy_sha256', 'maya_exe_sha256', 'blender',
                               'blender_sha256', 'dependencies')}
    host.update(jobs=str(work / 'forge/jobs'), mesh_scout=str(release / 'mesh-scout'))
    host_path = work / 'host.json'
    host_path.write_text(json.dumps(host, indent=2), encoding='utf-8')
    source_cohort = cohort(repo)
    (args.out / 'source-cohort.json').write_text(json.dumps(source_cohort, indent=2) + '\n', encoding='utf-8')
    request = dict(work=str(work), repo=str(repo), release=str(release), forge_config=str(host_path),
                   python=sys.executable, cases=cases, source_cohort=source_cohort)
    request_path = work / 'request.json'
    request_path.write_text(json.dumps(request, indent=2), encoding='utf-8')
    (args.out / 'pins.json').write_text(json.dumps(dict(local_config_sha256=args.local_config_sha256,
        host_config_sha256=sha(host_path), mayapy_sha256=host['mayapy_sha256'],
        maya_exe_sha256=host['maya_exe_sha256'], blender_sha256=host['blender_sha256'],
        python_sha256=sha(sys.executable), fixture_sha256=sha(work / 'fixtures/p04-supported.glb')),
        indent=2) + '\n', encoding='utf-8')
    converter = repo / 'p09/payload/maya/maya_convert.py'
    for case in cases:
        with (work / (case['name'] + '-blender.log')).open('wb') as log:
            result = subprocess.run([cfg['blender'], '--background', '--factory-startup', '--python', str(converter),
                '--', str(work / 'fixtures' / case['source']), str(work / 'converted' / case['name']),
                '--clean-maya' if case['mode'] == 'clean' else '--raw-preserve'],
                env=env, cwd=work, stdout=log, stderr=subprocess.STDOUT, timeout=180,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        assert result.returncode == 0, case['name'] + '_CONVERTER_HOLD'
    with (work / 'mayapy.log').open('wb') as log:
        result = subprocess.run([cfg['mayapy'], '-s', '-B', str(Path(__file__).with_name('native_handoff.py')),
                str(request_path), sha(request_path)], env=env, cwd=work / 'workspace', stdout=log,
                stderr=subprocess.STDOUT, timeout=1950,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    report = work / 'native-result.json'
    assert source_cohort == cohort(repo), 'SOURCE_COHORT_CHANGED_DURING_NATIVE_QA'
    if report.is_file():
        shutil.copyfile(report, args.out / 'native-result.json')
    print(json.dumps(dict(status='COMPLETE' if result.returncode == 0 and report.is_file() else 'HOLD_NATIVE_QA',
                          exit_code=result.returncode, result_file=report.is_file())), flush=True)
    return result.returncode or int(not report.is_file())


if __name__ == '__main__':
    raise SystemExit(main())

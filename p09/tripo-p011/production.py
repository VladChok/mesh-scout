"""Local orchestration shared by the Mesh Scout Maya and Blender buttons."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from uuid import uuid4

from compare import inspect, totals


HERE = Path(__file__).resolve().parent
P01 = HERE.parent / 'tripo-p01'
MODULES = P01 / 'dependencies'
SOURCE_MODULES = HERE.parent / 'payload/maya'
MAX_BYTES = 32 * 1024 * 1024
UUID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def recent_captures(*roots):
    candidates = []
    for root in roots:
        for directory in root.glob('*'):
            if not UUID.fullmatch(directory.name) or not directory.is_dir() or directory.resolve() != directory.absolute():
                continue
            receipt, source = directory / 'receipt.json', directory / 'payload.glb'
            if not receipt.is_file() or not source.is_file() or receipt.is_symlink() or source.is_symlink():
                continue
            try:
                if receipt.stat().st_size > 512 * 1024 or source.stat().st_size > MAX_BYTES:
                    continue
                row = json.loads(receipt.read_bytes())
                digest = row.get('payload_sha256')
                if (row.get('status') != 'done' or row.get('job_id') != directory.name or
                        not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest) or
                        row.get('source_host') == 'original-glb'):
                    continue
                candidates.append((receipt.stat().st_mtime, source, digest))
            except (ValueError, OSError):
                continue
    return sorted(candidates, reverse=True)[:30]


def runtimes(blender=None, mayapy=None):
    import glob
    import winreg

    if mayapy is None:
        try:
            key_path = r'SOFTWARE\Autodesk\Maya\2026\Setup\InstallPath'
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                location, _ = winreg.QueryValueEx(key, 'MAYA_INSTALL_LOCATION')
            mayapy = Path(location) / 'bin/mayapy.exe'
        except OSError:
            pass
    if blender is None:
        paths = [Path(location) for drive in 'CDEFG' for suffix in
                 (r'\apps\steam\steamapps\common\Blender\blender.exe',
                  r'\Program Files\Blender Foundation\Blender *\blender.exe',
                  r'\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe')
                 for location in glob.glob(drive + ':' + suffix)]
        blender = next((path for path in sorted(paths, reverse=True) if path.is_file()), None)
    return dict(blender=check_exe(blender, 'blender.exe'), maya=check_exe(mayapy, 'mayapy.exe'))


def check_exe(path, name):
    if path is None:
        return None
    path = Path(path).resolve()
    return path if path.name.casefold() == name and path.is_file() else None


def isolated_environment(profile):
    env = os.environ.copy()
    for name in ('PYTHONPATH', 'PYTHONSTARTUP', 'PYTHONHOME', 'MAYA_SCRIPT_PATH', 'MAYA_MODULE_PATH',
                 'MAYA_PLUG_IN_PATH', 'MAYA_PROJECT', 'BLENDER_USER_RESOURCES', 'BLENDER_SYSTEM_SCRIPTS'):
        env.pop(name, None)
    env.update(MAYA_APP_DIR=str(profile), MAYA_SKIP_USERSETUP_PY='1', PYTHONDONTWRITEBYTECODE='1',
               PYTHONNOUSERSITE='1', BLENDER_USER_CONFIG=str(profile), BLENDER_USER_SCRIPTS=str(profile),
               BLENDER_USER_EXTENSIONS=str(profile))
    return env


def child(command, root, label):
    profile = root / ('profile-' + label)
    profile.mkdir(exist_ok=False)
    with (root / (label + '.log')).open('xb') as log:
        return subprocess.run([str(arg) for arg in command], cwd=root, env=isolated_environment(profile), stdout=log,
                              stderr=subprocess.STDOUT, timeout=650,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode


def blender_command(exe, script, *args):
    return [exe, '--background', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1',
            '--python', script, '--', *args]


def open_report(file):
    if not file.is_file():
        raise ValueError(f'Проверьте журнал выполнения · {file.parent.name}')
    return json.loads(file.read_bytes())


def import_scene(job, target, mode, tools):
    step = job / ('import-' + mode)
    step.mkdir()
    source, worker = job / 'input.glb', HERE / 'dcc_worker.py'
    if target == 'maya' and mode == 'clean':
        converted = step / 'converted'
        converted.mkdir()
        converter = (MODULES if MODULES.is_dir() else SOURCE_MODULES) / 'maya_convert.py'
        converted_status = child(blender_command(tools['blender'], converter, source, converted, '--clean-maya'), step, 'convert')
        if converted_status:
            raise ValueError(f'Конвертер отклонил входной GLB · {step / "convert.log"}')
    if target == 'maya':
        command = [tools['maya'], '-s', '-B', worker, '--', target, mode, source, step]
    else:
        command = blender_command(tools['blender'], worker, target, mode, source, step)
    child(command, step, 'readback')
    result = open_report(step / 'result.json')
    if result['status'] != 'PASS':
        raise ValueError(result['reason'])
    scene = step / ('model.ma' if target == 'maya' else 'model.blend')
    if not scene.is_file() or sha(scene) != result.get('output_sha256'):
        raise ValueError('Сохранённая сцена не прошла проверку SHA-256')
    return scene, totals(result['meshes']), result


def repair_step(job, target, mode, tools, source, previous=None, tolerance=0.0):
    out = job / ('repair-' + mode)
    # On Windows the GUI uses pythonw.exe. The saved logs belong to the repair worker.
    python = Path(sys.executable).with_name('python.exe')
    command = [python, '-B', P01 / 'repair.py', mode, '--source', source, '--out', out,
               '--mayapy' if target == 'maya' else '--blender', tools[target], '--safe-parts',
               '--tolerance-percent', str(tolerance)]
    if previous:
        command += ['--preview', previous]
    child(command, job, 'repair-' + mode)
    return open_report(out / 'report.json'), out


def preview(path, expected_sha, target, mode, tolerance, tools, output_root):
    if target == 'maya' and not tools[target]:
        raise ValueError('Для этой операции нужна Maya 2026')
    if target == 'maya' and mode == 'clean' and not tools['blender']:
        raise ValueError('Для CLEAN не найден внутренний конвертер FBX. Доступны RAW и REPAIR.')
    if (target not in {'blender', 'maya'} or mode not in {'raw', 'clean', 'repair'} or
            not tools[target] or (mode == 'clean' and not tools['blender'])):
        raise ValueError('Не найдены нужные Blender и Maya 2026')
    source = path.resolve(strict=True)
    if source.suffix.lower() != '.glb' or not source.is_file() or source.stat().st_size > MAX_BYTES:
        raise ValueError('Выберите самодостаточный статический GLB до 32 МиБ')
    output_root.mkdir(parents=True, exist_ok=True)
    job = output_root / str(uuid4())
    job.mkdir()
    staged = job / 'input.glb'
    with source.open('rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('GLB больше 32 МиБ')
    bound = hashlib.sha256(raw).hexdigest()
    if (expected_sha and expected_sha != bound) or sha(source) != bound:
        raise ValueError('Исходный файл изменился или не совпал с квитанцией')
    with staged.open('xb') as stream:
        stream.write(raw)
    source_metrics, parts = inspect(staged)
    if mode != 'repair':
        scene, after, details = import_scene(job, target, mode, tools)
        return dict(status='PASS', job=job, before=source_metrics, after=after, scene=scene, details=details,
                    scene_sha256=details['output_sha256'])
    if target == 'blender':
        primitive_keys = [(part['mesh_index'], part['node_index'], part['material']) for part in parts]
        if len(set(primitive_keys)) != len(primitive_keys):
            raise ValueError('REPAIR HOLD: исходные примитивы с одним материалом неразличимы после импорта')
    repair_source, _, raw = import_scene(job, target, 'raw', tools)
    audit, folder = repair_step(job, target, 'preview', tools, repair_source, tolerance=tolerance)
    rows = audit.get('meshes', [])
    before = totals([row['before'] for row in rows if row.get('before')]) if rows else source_metrics
    after = totals([row['after'] for row in rows if row.get('after')]) if rows else before
    result = dict(status=audit['status'], before=before, after=after, details=audit, job=job,
                  reason=audit.get('reason'), source=repair_source, plan=folder / 'report.json',
                  tolerance=tolerance, scene=None)
    if audit['result'] == 'NO_REPAIR_NEEDED':
        result['scene'] = repair_source
        result['scene_sha256'] = raw['output_sha256']
    return result


def apply(result, target, tools):
    if result['status'] != 'PASS' or result['scene'] or not result.get('plan'):
        raise ValueError('Сначала нужен подтверждённый Preview')
    report, output = repair_step(result['job'], target, 'apply', tools, result['source'], result['plan'],
                                 result['tolerance'])
    if report['status'] != 'PASS' or report['result'] != 'DCC_COPY_REOPENED':
        raise ValueError(report.get('reason') or 'Повторное чтение копии не подтверждено')
    scene = output / ('repaired.ma' if target == 'maya' else 'repaired.blend')
    if not scene.is_file() or sha(scene) != report.get('output_sha256'):
        raise ValueError('Сохранённая копия не прошла проверку SHA-256')
    return dict(result, scene=scene, scene_sha256=report['output_sha256'], details=report)

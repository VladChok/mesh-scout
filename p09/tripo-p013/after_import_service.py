"""Maya session service for verified Receiver jobs, independent of any window."""
from collections import deque
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from maya import cmds
from maya.api import OpenMaya as om
from PySide6.QtCore import QTimer

from import_job import JOB_ID, read_receipt, select_asset, stage
from presentation import file_hash, present, source_state


HERE = Path(__file__).resolve().parent
TOLERANCES = ('0', '0.001', '0.005', '0.01')
SCENES = ('Repair.mb', 'Smart Quads.mb')
ERRORS = (KeyError, OSError, RuntimeError, TypeError, ValueError)
_service = None


def maya_executable(name):
    maya_home = os.environ.get('MAYA_LOCATION')
    path = Path(maya_home) / 'bin' / name if maya_home else Path(sys.executable).with_name(name)
    if not path.is_file():
        raise ValueError('MAYA_EXECUTABLE_NOT_FOUND')
    return path


def isolated_env(profile):
    env = os.environ.copy()
    for name in ('PYTHONPATH', 'PYTHONSTARTUP', 'PYTHONHOME', 'MAYA_SCRIPT_PATH',
                 'MAYA_MODULE_PATH', 'MAYA_PLUG_IN_PATH', 'MAYA_PROJECT'):
        env.pop(name, None)
    env.update(MAYA_APP_DIR=str(profile), MAYA_SKIP_USERSETUP_PY='1', PYTHONNOUSERSITE='1')
    return env


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.pending')
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


@dataclass
class Candidate:
    path: Path
    receipt: dict
    profile: tuple
    scene: int
    receiver: object

    @property
    def id(self):
        return self.path.parent.name


@dataclass
class Active:
    candidate: Candidate
    folder: Path
    process: subprocess.Popen
    began: float
    source: dict | None
    timed_out: bool = False


class AfterImportService:
    def __init__(self, bridge, root):
        self.bridge = bridge
        self.output = root / 'p013-jobs'
        self.preferences = root / 'config' / 'p021-preferences.json'
        self.enabled, self.tolerance = True, '0'
        self.receiver = None
        self.seen = set()
        self.queue = deque()
        self.generation = 0
        self.last = self.result = self.active = None
        self.scenes = {}
        self.listener = None
        self.status = 'Жду новый импорт Mesh Scout'
        self._in_tick = False
        self._closed = False
        if self.preferences.exists():
            try:
                saved = json.loads(self.preferences.read_bytes())
                if type(saved['auto']) is not bool or saved['tolerance'] not in TOLERANCES:
                    raise ValueError('PREFERENCES_FORMAT_HOLD')
                self.enabled, self.tolerance = saved['auto'], saved['tolerance']
            except ERRORS:
                self.enabled = False
                self.status = 'HOLD · Проверьте настройки автообработки'
        self._bind_receiver(skip_pending=False)
        self.callbacks = []
        try:
            for event in (om.MSceneMessage.kBeforeNew, om.MSceneMessage.kBeforeOpen):
                self.callbacks.append(om.MSceneMessage.addCallback(event, self._new_scene))
            self.callbacks.append(om.MSceneMessage.addCallback(om.MSceneMessage.kMayaExiting, self.close))
            self.timer = QTimer()
            self.timer.setInterval(400)
            self.timer.timeout.connect(self.tick)
            self.timer.start()
        except Exception:
            for callback in self.callbacks:
                om.MMessage.removeCallback(callback)
            raise

    def _new_scene(self, *_):
        self.generation += 1
        self.queue.clear()
        self.last = None
        self._bind_receiver(skip_pending=True)

    def _bind_receiver(self, skip_pending):
        self.receiver = self.bridge._STATE['receiver']
        if self.receiver is not None:
            with self.receiver.lock:
                self.seen = {key for key, row in self.receiver.jobs.items()
                             if skip_pending or row.get('status') in ('done', 'error', 'cancelled')}
        else:
            self.seen = set()

    def close(self, *_):
        if self._closed:
            return
        self._closed = True
        self.timer.stop()
        for callback in self.callbacks:
            om.MMessage.removeCallback(callback)
        if self.active and self.active.process.poll() is None:
            self.active.process.kill()

    def settings(self, enabled, tolerance):
        if type(enabled) is not bool or tolerance not in TOLERANCES:
            raise ValueError('PREFERENCES_FORMAT_HOLD')
        write_json(self.preferences, {'auto': enabled, 'tolerance': tolerance})
        self.enabled, self.tolerance = enabled, tolerance
        if not enabled:
            self.queue.clear()
        self.say('Жду новый импорт Mesh Scout' if enabled else 'Автообработка выключена')

    def say(self, text, message=False):
        self.status = text
        if self.listener:
            self.listener()
        if message:
            try:
                cmds.inViewMessage(statusMessage=text, position='botLeft', fade=True)
            except RuntimeError:
                pass

    def _collect(self):
        receiver = self.bridge._STATE['receiver']
        if receiver is not self.receiver:
            self._new_scene()
            self._bind_receiver(skip_pending=False)
        if receiver is None:
            return
        with receiver.lock:
            records = [(key, dict(value)) for key, value in receiver.jobs.items()
                       if key not in self.seen and value.get('status') in ('done', 'error', 'cancelled')]
        for job_id, record in records:
            self.seen.add(job_id)
            if not JOB_ID.fullmatch(job_id) or record.get('status') != 'done':
                continue
            try:
                path = self.bridge.ORIGINALS / job_id / 'receipt.json'
                receipt = read_receipt(path)
                if receipt != json.loads(json.dumps(record)):
                    raise ValueError('RECEIPT_SESSION_PROOF_HOLD')
                profile = select_asset(job_id, receipt, include_shapes=True)
                job = Candidate(path, receipt, profile, self.generation, receiver)
                self.last = job
                if self.enabled and not (self.output / job_id).exists():
                    self.queue.append(job)
            except ERRORS as error:
                self.status_file(job_id, 'HOLD', str(error))
                self.say(f'HOLD · {error}', message=True)

    def _verify(self, job):
        if (job.scene != self.generation or job.receiver is not self.bridge._STATE['receiver']
                or job.path.parent.resolve() != (self.bridge.ORIGINALS / job.id).absolute()):
            raise ValueError('SOURCE_SCENE_OR_RECEIVER_CHANGED_HOLD')
        if read_receipt(job.path) != job.receipt:
            raise ValueError('RECEIPT_CHANGED_HOLD')
        raw = Path(job.receipt['model_path']).resolve(strict=True)
        if not raw.is_relative_to(job.path.parent) or file_hash(raw) != job.receipt['payload_sha256']:
            raise ValueError('IMPORTED_PAYLOAD_CHANGED_HOLD')
        if select_asset(job.id, job.receipt, include_shapes=True) != job.profile:
            raise ValueError('SOURCE_EDITED_HOLD')

    def status_file(self, job, status, reason=None, **data):
        # Accepted jobs get a persistent record separate from worker results.
        # Rejected jobs must not create a directory that looks like a valid stage.
        if JOB_ID.fullmatch(job):
            write_json(self.output / 'p021-status' / f'{job}.json',
                       dict(job=job, status=status, reason=reason, unix_time=time.time(), **data))

    def _start(self, job):
        folder = self.output / job.id
        if folder.exists():
            self.show_result(folder, existing=True)
            return
        try:
            self._verify(job)
            source = None
            try:
                source = source_state(job.profile[3])
            except ERRORS:
                # Worker still provides the verified saved copies.
                pass
            stage(job.path, folder, float(self.tolerance), True, viewport=source is not None, expected=job.receipt)
            profile = folder / 'profile'
            profile.mkdir()
            with (folder / 'maya.log').open('xb') as log:
                process = subprocess.Popen([str(maya_executable('mayapy.exe')), '-s', '-B',
                                            str(HERE / 'scene_worker.py'), str(folder)], cwd=folder,
                                           env=isolated_env(profile), stdout=log, stderr=subprocess.STDOUT,
                                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.active = Active(job, folder, process, time.monotonic(), source)
            self.status_file(job.id, 'RUNNING')
            self.say('Geometry Repair и Smart Quads обрабатывают импорт')
        except ERRORS as error:
            self.status_file(job.id, 'HOLD', str(error))
            self.say(f'HOLD · {error}', message=True)

    def manual(self):
        if self.active or self.bridge._STATE['busy'] is not None:
            self.say('Дождитесь завершения текущего импорта')
            return
        if self.last:
            self._start(self.last)
        else:
            self.say('В текущей сцене нет новых импортов Mesh Scout')

    def _report(self, folder, existing=False):
        report_path = folder / 'report.json'
        if report_path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError('WORKER_REPORT_SIZE_HOLD')
        report = json.loads(report_path.read_bytes())
        if report['status'] != 'PASS' or report['job'] != folder.name:
            raise ValueError(report.get('reason', 'WORKER_VERIFICATION_HOLD'))
        pins = report['scene_sha256']
        if 'Repair.mb' not in pins or any(name not in SCENES or (folder / name).resolve() != (folder / name).absolute()
                                         or file_hash(folder / name) != digest for name, digest in pins.items()):
            raise ValueError('SAVED_SCENE_READBACK_HOLD')
        self.result, self.scenes = folder, pins
        return report

    def show_result(self, folder, existing=False):
        self.result, self.scenes = folder, {}
        try:
            self._report(folder, existing)
            self.say('Проверенные копии импорта уже сохранены')
        except ERRORS as error:
            self.say(f'HOLD · {error}')

    def _finish(self):
        active, self.active = self.active, None
        job = active.candidate
        self.result, self.scenes = active.folder, {}
        try:
            if active.timed_out:
                raise ValueError('WORKER_TIMEOUT_HOLD')
            if active.process.returncode:
                raise ValueError('WORKER_EXIT_HOLD')
            report = self._report(active.folder)
        except ERRORS as error:
            self.status_file(job.id, 'HOLD', str(error))
            self.say(f'HOLD · {error}', message=True)
            return
        try:
            self._verify(job)
            if active.source is None or 'viewport_sha256' not in report:
                raise ValueError(report.get('viewport_reason', 'VIEWPORT_SOURCE_PROFILE_HOLD'))
            shapes = present(active.folder, report, active.source)
        except ERRORS as error:
            self.status_file(job.id, 'COPY_ONLY', str(error))
            self.say(f'Копии сохранены · HOLD в сцене · {error}', message=True)
            return
        status = 'APPLIED' if report.get('quads', {}).get('status') == 'PASS' else 'APPLIED_REPAIR'
        self.status_file(job.id, status, meshes=shapes, vertices_merged=report['vertices_merged'],
                         quads=report.get('quads', {}).get('quads', 0))
        text = f'В сцене · сшито вершин: {report["vertices_merged"]}'
        if status == 'APPLIED':
            text += f' · квадов: {report["quads"]["quads"]}'
        else:
            text += ' · Smart Quads HOLD'
        self.say(text, message=True)

    def tick(self):
        if self._in_tick or self._closed:
            return
        self._in_tick = True
        try:
            self._collect()
            if self.active:
                if self.active.process.poll() is None:
                    if not self.active.timed_out and time.monotonic() - self.active.began > 600:
                        self.active.timed_out = True
                        self.active.process.kill()
                    return
                if self.bridge._STATE['busy'] is None:
                    self._finish()
            if self.queue and self.active is None and self.bridge._STATE['busy'] is None:
                self._start(self.queue.popleft())
        except ERRORS as error:
            self.say(f'HOLD · {error}')
        finally:
            self._in_tick = False


def start():
    global _service
    if _service is None or _service._closed:
        import mesh_scout_maya

        _service = AfterImportService(mesh_scout_maya, Path(os.environ['LOCALAPPDATA']) / 'MeshScout')
    return _service

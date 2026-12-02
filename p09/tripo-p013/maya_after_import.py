"""Maya shelf tool that observes completed Receiver jobs and stages a copy."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

from maya import cmds
from PySide6.QtCore import QTimer

from import_job import JOB_ID, read_receipt, stage

HERE = Path(__file__).resolve().parent
WINDOW = 'MeshScoutAfterImport'
TOLERANCES = ('0', '0.001', '0.005', '0.01')
panel = None


class AfterImport:
    def __init__(self, receipts, output):
        self.receipts, self.output = receipts, output
        self.file_timer = QTimer()
        self.file_timer.setInterval(1000)
        self.file_timer.timeout.connect(self.tick)
        self.started = None
        self.seen = set()
        self.process = self.active = self.result = None
        self.window = cmds.window(WINDOW, title='Mesh Scout · После импорта', sizeable=False)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=8)
        self.enabled = cmds.checkBox(label='Обрабатывать новые импорты', value=False, changeCommand=self.toggle)
        self.quads = cmds.checkBox(label='Smart Quads на отдельной копии', value=True)
        self.tolerance = cmds.optionMenu(label='Допуск Geometry Repair, %')
        for value in TOLERANCES:
            cmds.menuItem(label=value)
        self.last = cmds.button(label='Обработать последний импорт', command=self.last_import)
        self.status = cmds.text(label='Готово к работе', align='left', wordWrap=True, width=370)
        self.open = cmds.button(label='Папка результата', enable=False, command=self.open_result)
        cmds.scriptJob(uiDeleted=(self.window, self.close), runOnce=True)
        cmds.showWindow(self.window)

    def say(self, text):
        if cmds.window(self.window, exists=True):
            cmds.text(self.status, edit=True, label=text)

    def toggle(self, enabled):
        self.started = time.time_ns() if enabled else None
        if enabled or self.process:
            self.file_timer.start()
        else:
            self.file_timer.stop()
        self.say('Жду новый импорт Mesh Scout' if enabled else 'Автообработка выключена')

    def close(self):
        self.toggle(False)

    def candidates(self, since):
        if not self.receipts.is_dir():
            return []
        found = []
        for directory in self.receipts.iterdir():
            if not JOB_ID.fullmatch(directory.name):
                continue
            path = directory / 'receipt.json'
            try:
                modified = path.stat().st_mtime_ns
                if since is None or modified >= since:
                    found.append((modified, path))
            except FileNotFoundError:
                continue
        return [path for _, path in sorted(found, reverse=True)]

    def take(self, since):
        for path in self.candidates(since):
            if since is not None and path.parent.name in self.seen:
                continue
            try:
                receipt = read_receipt(path)
            except (OSError, ValueError):
                # Receiver can be in the middle of writing its terminal receipt.
                continue
            if receipt.get('status') == 'done':
                return path
        return None

    def last_import(self, *_):
        if self.process:
            return
        path = self.take(None)
        if path:
            self.start(path)
        else:
            self.say('Нет завершённых импортов Mesh Scout')

    def start(self, path):
        self.seen.add(path.parent.name)
        tolerance = float(cmds.optionMenu(self.tolerance, query=True, value=True))
        quads = cmds.checkBox(self.quads, query=True, value=True)
        try:
            job = self.output / (path.parent.name + '-' + uuid4().hex[:8])
            stage(path, job, tolerance, quads)
            profile = job / 'profile'
            profile.mkdir()
            env = os.environ.copy()
            for name in ('PYTHONPATH', 'PYTHONSTARTUP', 'PYTHONHOME', 'MAYA_SCRIPT_PATH',
                         'MAYA_MODULE_PATH', 'MAYA_PLUG_IN_PATH', 'MAYA_PROJECT'):
                env.pop(name, None)
            env.update(MAYA_APP_DIR=str(profile), MAYA_SKIP_USERSETUP_PY='1', PYTHONNOUSERSITE='1')
            maya_home = os.environ.get('MAYA_LOCATION')
            exe = Path(maya_home) / 'bin/mayapy.exe' if maya_home else Path(sys.executable).with_name('mayapy.exe')
            if not exe.is_file():
                raise ValueError('MAYAPY_NOT_FOUND')
            with (job / 'maya.log').open('xb') as log:
                self.process = subprocess.Popen([str(exe), '-s', '-B', str(HERE / 'scene_worker.py'), str(job)],
                                                cwd=job, env=env, stdout=log, stderr=subprocess.STDOUT,
                                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.active = job, time.monotonic()
            self.file_timer.start()
            self.say('Проверяю сшивку в отдельном процессе Maya…')
        except (KeyError, OSError, RuntimeError, ValueError) as error:
            self.say(f'HOLD · {error}')

    def tick(self):
        if self.process:
            status = self.process.poll()
            job, began = self.active
            if status is None:
                if time.monotonic() - began > 600:
                    self.process.kill()
                return
            self.process = None
            self.result = job
            try:
                report = json.loads((job / 'report.json').read_bytes())
                if report['status'] == 'PASS':
                    quad = report.get('quads', {})
                    text = f'Копия сохранена · сшито вершин: {report["vertices_merged"]}'
                    text += f' · HOLD: {report["held_parts"]}' if report['held_parts'] else ''
                    if quad.get('status') == 'PASS':
                        text += f' · квадов: {quad["quads"]}'
                    elif quad:
                        text += ' · Smart Quads HOLD'
                    self.say(text)
                else:
                    self.say('HOLD · ' + report.get('reason', 'Maya не подтвердила копию'))
            except (KeyError, OSError, ValueError):
                self.say('HOLD · Maya не записала подтверждение. Откройте журнал.')
            if cmds.window(self.window, exists=True):
                cmds.button(self.open, edit=True, enable=True)
        if self.started is not None:
            try:
                path = self.take(self.started)
                if path:
                    self.start(path)
            except (OSError, RuntimeError, ValueError) as error:
                self.say(f'HOLD · {error}')
        else:
            self.file_timer.stop()

    def open_result(self, *_):
        if self.result:
            os.startfile(self.result)


def show():
    global panel
    from mesh_scout_maya import ORIGINALS

    if cmds.window(WINDOW, exists=True):
        cmds.showWindow(WINDOW)
        return
    if panel and panel.process:
        cmds.warning('Mesh Scout: дождитесь завершения уже запущенной копии.')
        return
    output = Path(os.environ['LOCALAPPDATA']) / 'MeshScout/p013-jobs'
    panel = AfterImport(ORIGINALS, output)

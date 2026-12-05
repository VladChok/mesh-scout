"""Settings and manual controls for the existing Maya After Import shelf."""
import os
from pathlib import Path
import subprocess
from tempfile import mkdtemp

from maya import cmds

from after_import_service import SCENES, TOLERANCES, isolated_env, maya_executable, start
from presentation import file_hash


WINDOW = 'MeshScoutAfterImport'
panel = None


class AfterImportPanel:
    def __init__(self, service):
        self.service = service
        self.window = cmds.window(WINDOW, title='Mesh Scout · После импорта', sizeable=False)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=8)
        self.enabled = cmds.checkBox(label='Обрабатывать новые импорты', value=service.enabled,
                                     changeCommand=self.settings)
        self.tolerance = cmds.optionMenu(label='Допуск Geometry Repair, %', changeCommand=self.settings)
        for value in TOLERANCES:
            cmds.menuItem(label=value)
        cmds.optionMenu(self.tolerance, edit=True, value=service.tolerance)
        cmds.button(label='Обработать последний импорт', command=lambda *_: service.manual())
        self.status = cmds.text(label='', align='left', wordWrap=True, width=390)
        self.open = cmds.button(label='Папка результата', command=self.open_result)
        self.open_scenes = {name: cmds.button(label=f'Открыть {name}',
                            command=lambda *_, name=name: self.open_scene(name)) for name in SCENES}
        cmds.scriptJob(uiDeleted=(self.window, self.close), runOnce=True)
        cmds.showWindow(self.window)
        self.service.listener = self.refresh
        self.refresh()

    def refresh(self):
        if cmds.window(self.window, exists=True):
            cmds.text(self.status, edit=True, label=self.service.status)
            cmds.button(self.open, edit=True, enable=self.service.result is not None)
            for name, button in self.open_scenes.items():
                cmds.button(button, edit=True, enable=name in self.service.scenes)

    def close(self):
        self.service.listener = None

    def settings(self, *_):
        try:
            self.service.settings(cmds.checkBox(self.enabled, query=True, value=True),
                                  cmds.optionMenu(self.tolerance, query=True, value=True))
        except (OSError, ValueError) as error:
            cmds.checkBox(self.enabled, edit=True, value=self.service.enabled)
            cmds.optionMenu(self.tolerance, edit=True, value=self.service.tolerance)
            self.service.say(f'HOLD · {error}')

    def open_result(self, *_):
        if self.service.result:
            os.startfile(self.service.result)

    def open_scene(self, name):
        service = self.service
        if not service.result or name not in service.scenes:
            return
        scene = service.result / name
        try:
            if file_hash(scene) != service.scenes[name]:
                raise ValueError('Копия изменилась после проверки')
            profile = Path(mkdtemp(dir=service.result, prefix='view-profile-'))
            subprocess.Popen([str(maya_executable('maya.exe')), '-file', str(scene)], cwd=service.result,
                             env=isolated_env(profile))
        except (OSError, ValueError) as error:
            service.say(f'HOLD · {error}')


def show():
    global panel
    if cmds.window(WINDOW, exists=True):
        cmds.showWindow(WINDOW)
        return panel
    panel = AfterImportPanel(start())
    return panel

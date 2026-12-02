"""Start the versioned workbench from a DCC button without a console."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def launch(target, blender=None):
    if target not in ('maya', 'blender', 'quads'):
        raise ValueError('Unsupported DCC target')
    py = shutil.which('py.exe')
    if not py:
        fallback = Path(os.environ['LOCALAPPDATA']) / 'Programs/Python/Launcher/py.exe'
        py = str(fallback) if fallback.is_file() else None
    if not py:
        raise RuntimeError('Нужен Python 3.11+ с Python Launcher для Windows')
    quiet = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    runtime = subprocess.check_output([py, '-3', '-c',
                                       'import pathlib, sys; print(pathlib.Path(sys.executable).with_name("pythonw.exe"))'],
                                      text=True, encoding='utf-8', env=dict(os.environ, PYTHONIOENCODING='utf-8'),
                                      timeout=8, creationflags=quiet).strip()
    launcher = Path(runtime)
    if launcher.name.casefold() != 'pythonw.exe' or not launcher.is_file():
        raise RuntimeError('Python Launcher не нашёл pythonw.exe')
    script = 'quad_tool.py' if target == 'quads' else 'workbench.py'
    cmd = [str(launcher), '-B', str(Path(__file__).with_name(script))]
    if target != 'quads':
        cmd.append(target)
    if blender:
        cmd += ['--blender', blender]
    subprocess.Popen(cmd, creationflags=quiet)


if __name__ == '__main__':
    launch(sys.argv[1])

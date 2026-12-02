"""Exercise all three modes through the real Tk buttons and isolated DCCs."""
import json
from pathlib import Path
import sys
import time
import tkinter as tk

from workbench import Workbench


def wait(root, check):
    deadline = time.monotonic() + 180
    while not check():
        if time.monotonic() > deadline:
            raise TimeoutError('Native action timed out')
        root.update()
        time.sleep(.04)


def run(source, out):
    evidence = {}
    root = tk.Tk()
    root.withdraw()
    for target in ('maya', 'blender'):
        host = tk.Toplevel(root)
        host.withdraw()
        ui = Workbench(host, target, out)
        for index, mode in enumerate(('raw', 'clean', 'repair')):
            ui.choose(source)
            ui.radios[index].invoke()
            assert ui.mode.get() == mode
            ui.run_button.invoke()
            assert ui.busy
            wait(root, lambda: not ui.busy)
            result = ui.result
            assert result and result['status'] == 'PASS', (target, mode, ui.status.get())
            if mode == 'repair':
                assert not result['scene'] and ui.apply_button.instate(['!disabled'])
                ui.apply_button.invoke()
                wait(root, lambda: not ui.busy)
                result = ui.result
            assert result and result['scene'].is_file() and ui.open_button.instate(['!disabled']), ui.status.get()
            evidence[target + '-' + mode] = {key: result[key] for key in ('before', 'after')}
            print(target, mode, 'PASS', result['before']['vertices'], result['after']['vertices'], flush=True)
        host.destroy()
    root.destroy()
    return evidence


if __name__ == '__main__':
    source, output = map(lambda text: Path(text).resolve(), sys.argv[1:])
    data = run(source, output)
    (output / 'native-qa.json').write_text(json.dumps(data, indent=2), encoding='utf-8')

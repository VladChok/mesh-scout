"""Mesh Scout operator interface shared by the Maya shelf and Blender sidebar."""
import argparse
import os
from pathlib import Path
from queue import Empty, Queue
from tempfile import mkdtemp
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, ttk

import production


class Workbench:
    def __init__(self, root, target, out, blender=None):
        self.root, self.target, self.out = root, target, out
        self.tools = production.runtimes(blender=blender)
        self.source, self.result, self.busy = None, None, False
        self.answer = Queue()
        self.mode = tk.StringVar(value='repair')
        self.tolerance = tk.StringVar(value='0')
        self.source_text = tk.StringVar(value='Выберите оригинал или завершённый захват')
        self.status = tk.StringVar(value='Готово к работе')
        self.hint = tk.StringVar()
        title = 'Maya 2026' if target == 'maya' else 'Blender'
        root.title(f'Mesh Scout P01.2 · {title}')
        root.minsize(670, 560)
        root.configure(bg='#182026')
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', background='#182026', foreground='#e8eeee', font=('Segoe UI', 10))
        style.configure('TButton', padding=(12, 7), background='#2c3942')
        style.map('TButton', background=[('active', '#435666'), ('disabled', '#212b33')],
                  foreground=[('disabled', '#7c8a91')])
        style.configure('Accent.TButton', background='#eaa56e', foreground='#182026')
        style.map('Accent.TButton', background=[('active', '#ffbf8e'), ('disabled', '#2c3942')])
        style.configure('TLabel', background='#182026', foreground='#e8eeee')
        style.configure('Hint.TLabel', foreground='#aabac0')
        style.configure('Title.TLabel', font=('Segoe UI Semibold', 23))
        style.configure('Treeview', fieldbackground='#202c34', background='#202c34', foreground='#edf1f1', rowheight=25)
        style.configure('Treeview.Heading', background='#2c3942', foreground='#edf1f1')
        card = ttk.Frame(root, padding=22)
        card.pack(fill='both', expand=True)
        ttk.Label(card, text='Mesh Scout', style='Title.TLabel').pack(anchor='w')
        ttk.Label(card, text=f'{title} · Подготовка 3D-модели', style='Hint.TLabel').pack(anchor='w', pady=(0, 15))
        row = ttk.Frame(card)
        row.pack(fill='x')
        self.select = ttk.Button(row, text='Выбрать GLB…', command=self.pick)
        self.select.pack(side='left')
        self.recent = ttk.Button(row, text='Из недавних захватов…', command=self.pick_recent)
        self.recent.pack(side='left', padx=(8, 0))
        self.reference = ttk.Button(row, text='Сверить нормали с оригиналом…', command=self.restore_normals)
        self.reference.pack(side='left', padx=(8, 0))
        ttk.Label(card, textvariable=self.source_text, style='Hint.TLabel', wraplength=600).pack(anchor='w', pady=(6, 12))
        options = ttk.Frame(card)
        options.pack(fill='x')
        self.radios = []
        for label in ('RAW', 'CLEAN', 'REPAIR'):
            button = ttk.Radiobutton(options, text=label, value=label.lower(), variable=self.mode, command=self.reset)
            button.pack(side='left', padx=(0, 16))
            self.radios.append(button)
        ttk.Label(options, text='Допуск сшивки, %').pack(side='right', padx=6)
        self.tol = ttk.Combobox(options, values=('0', '0.001', '0.005', '0.01'), textvariable=self.tolerance,
                                state='readonly', width=8)
        self.tol.pack(side='right')
        self.tol.bind('<<ComboboxSelected>>', lambda _: self.reset())
        ttk.Label(card, textvariable=self.hint, style='Hint.TLabel', wraplength=600).pack(anchor='w', pady=(6, 10))
        self.table = ttk.Treeview(card, columns=('metric', 'before', 'after'), show='headings', height=6, selectmode='none')
        for col, label, width in [('metric', 'Показатель', 260), ('before', 'До', 100), ('after', 'После', 100)]:
            self.table.heading(col, text=label)
            self.table.column(col, width=width, anchor='w' if col == 'metric' else 'e')
        self.table.pack(fill='both', expand=True)
        ttk.Label(card, textvariable=self.status, wraplength=600).pack(anchor='w', pady=(10, 8))
        action = ttk.Frame(card)
        action.pack(fill='x')
        self.run_button = ttk.Button(action, text='Проверить и подготовить', style='Accent.TButton', command=self.preview)
        self.run_button.pack(side='left')
        self.apply_button = ttk.Button(action, text='Применить к копии', command=self.apply)
        self.apply_button.pack(side='left', padx=8)
        self.open_button = ttk.Button(action, text='Открыть в DCC', command=self.open_scene)
        self.open_button.pack(side='right')
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.reset()

    def sync(self):
        for widget in (self.select, self.recent, *self.radios):
            widget.configure(state='disabled' if self.busy else 'normal')
        self.tol.configure(state='readonly' if not self.busy and self.mode.get() == 'repair' else 'disabled')
        self.run_button.configure(state='normal' if self.source and not self.busy else 'disabled')
        self.reference.configure(state='normal' if self.source and not self.busy else 'disabled')
        passed = not self.busy and self.result and self.result['status'] == 'PASS'
        self.apply_button.configure(state='normal' if passed and not self.result.get('scene') else 'disabled')
        self.open_button.configure(state='normal' if passed and self.result.get('scene') else 'disabled')

    def reset(self):
        self.result = None
        self.status.set('Готово к работе')
        self.hint.set({'raw': 'Исходный статический GLB · нативный импорт в новую сцену',
                       'clean': 'Штатный Clean · при неоднозначности выводится HOLD',
                       'repair': 'Сначала Preview. Допуск разрешает проверенные стыки внутри части, Apply создаёт копию.'}[self.mode.get()])
        self.metrics({}, {})
        self.sync()

    def metrics(self, before, after):
        for key in self.table.get_children():
            self.table.delete(key)
        for label, key in (('Части / примитивы', 'parts'), ('Вершины', 'vertices'), ('Треугольники', 'triangles'),
                           ('Открытые рёбра', 'boundary_edges'), ('UV-острова', 'uv_shells'), ('Неманифолдные рёбра', 'nonmanifold_edges')):
            self.table.insert('', 'end', values=(label, before.get(key, '—'), after.get(key, '—')))

    def choose(self, path, sha=None, provenance='квитанция'):
        self.source = (path, sha)
        self.source_text.set(f'{path.name} · {sha[:12]}… ({provenance})' if sha else path.name)
        self.reset()

    def pick(self):
        name = filedialog.askopenfilename(title='Выберите официальный GLB или сохранённый захват', filetypes=[('GLB', '*.glb')])
        if name:
            self.choose(Path(name))

    def pick_recent(self):
        documents = Path.home() / 'Documents'
        candidates = production.recent_captures(documents / 'MeshScoutImportsMaya', documents / 'MeshScoutImports')
        if not candidates:
            self.status.set('Завершённых захватов с GLB и квитанцией пока нет')
            return
        from datetime import datetime
        popup = tk.Toplevel(self.root)
        popup.title('Завершённые захваты Mesh Scout')
        popup.transient(self.root)
        popup.grab_set()
        choices = tk.Listbox(popup, width=60, height=min(10, len(candidates)), font=('Segoe UI', 10), exportselection=False)
        choices.pack(fill='both', expand=True, padx=16, pady=(16, 0))
        for stamp, path, digest in candidates:
            date = datetime.fromtimestamp(stamp).strftime('%d.%m.%Y %H:%M')
            choices.insert('end', f'{date}   {path.parent.name[:8]}   SHA {digest[:12]}')
        choices.selection_set(0)

        def select(_event=None):
            if choices.curselection():
                _, path, digest = candidates[choices.curselection()[0]]
                self.choose(path, digest)
                popup.destroy()
        ttk.Button(popup, text='Использовать выбранный', command=select).pack(anchor='e', padx=16, pady=(8, 16))
        choices.bind('<Double-1>', select)
        choices.bind('<Return>', select)
        choices.focus_set()

    def preview(self):
        if self.busy or not self.source:
            return
        self.result = None
        self.metrics({}, {})
        self.start(production.preview, (*self.source, self.target, self.mode.get(), float(self.tolerance.get()), self.tools, self.out))

    def restore_normals(self):
        if self.busy or not self.source:
            return
        reference = filedialog.askopenfilename(title='Официальный GLB той же модели', filetypes=[('GLB', '*.glb')])
        if not reference:
            return
        from reference_normals import restore

        def task():
            self.out.mkdir(parents=True, exist_ok=True)
            src, expected = self.source
            if expected and production.sha(src) != expected:
                raise ValueError('SHA захвата отличается от квитанции')
            folder = Path(mkdtemp(prefix='normals-', dir=self.out))
            output = folder / 'capture-authored-normals.glb'
            evidence = restore(Path(reference), src, output)
            return {'fixed_glb': output, 'corners': evidence['normal_corner_pairs']}

        self.start(task, ())

    def apply(self):
        if not self.busy and self.result:
            self.start(production.apply, (self.result, self.target, self.tools))

    def start(self, action, args):
        self.busy = True
        self.status.set('Читаю и проверяю сцену в отдельном процессе…')
        self.sync()

        def run():
            try:
                self.answer.put((action(*args), None))
            except Exception as error:
                self.answer.put((None, str(error)))
        threading.Thread(target=run, daemon=True).start()
        self.root.after(100, self.receive)

    def receive(self):
        try:
            result, error = self.answer.get_nowait()
        except Empty:
            self.root.after(100, self.receive)
            return
        self.busy = False
        if result and 'fixed_glb' in result:
            self.choose(result['fixed_glb'], production.sha(result['fixed_glb']), 'сверены нормали')
            self.status.set(f'Сверено {result["corners"]} угловых нормалей. Выбрана исправленная копия GLB.')
            return
        self.result = result
        if error:
            self.status.set('HOLD · ' + error)
        else:
            self.metrics(result['before'], result['after'] if result['status'] == 'PASS' else {})
            text = ('HOLD · ' + (result.get('reason') or 'Неоднозначная геометрия') if result['status'] == 'HOLD'
                    else 'Копия проверена и готова к открытию' if result['scene'] else 'Preview пройден · можно применить к копии')
            if result.get('details', {}).get('held_parts') and result['status'] == 'PASS':
                count = len(result['details']['held_parts'])
                text += f'\nPARTIAL · частей в HOLD: {count}. Эти части сохранят исходную геометрию.'
            tolerance = result.get('tolerance')
            if tolerance:
                detail = result['details']
                deviation = detail.get('max_vertex_displacement_local', 0)
                text += f'\nДопуск {tolerance}% · пар с зазором: {detail.get("approximate_paired_edges", 0)} · сдвиг не более {deviation:.3g} лок. ед.'
            if result.get('details', {}).get('warning'):
                text += '\n' + result['details']['warning']
            self.status.set(text)
        self.sync()

    def open_scene(self):
        scene = self.result['scene']
        dcc = self.tools[self.target]
        try:
            if production.sha(scene) != self.result['scene_sha256']:
                raise ValueError('Проверенная копия изменилась')
            cmd = ([dcc.with_name('maya.exe'), '-file', scene] if self.target == 'maya'
                   else [dcc, '--factory-startup', '--disable-autoexec', scene])
            profile = Path(mkdtemp(prefix='view-profile-', dir=self.result['job']))
            subprocess.Popen([str(arg) for arg in cmd], cwd=self.result['job'],
                             env=production.isolated_environment(profile))
        except (OSError, ValueError) as error:
            self.status.set(str(error))

    def close(self):
        if not self.busy:
            self.root.destroy()
        else:
            self.status.set('Обработка ещё идёт. Окно можно закрыть после сохранения результата.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=('maya', 'blender'))
    parser.add_argument('--blender', type=Path)
    parser.add_argument('--jobs', type=Path, default=Path(os.environ['LOCALAPPDATA']) / 'MeshScout' / 'p011-jobs')
    args = parser.parse_args()
    root = tk.Tk()
    Workbench(root, args.target, args.jobs, args.blender)
    root.mainloop()

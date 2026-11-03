bl_info = {
    'name': 'Mesh Scout Blender Bridge',
    'author': 'Mesh Scout',
    'version': (0, 9, 0),
    'blender': (4, 0, 0),
    'location': '3D View > Sidebar > Mesh Scout',
    'description': 'Import and convert downloaded Mesh Scout WebGL/3D models locally',
    'category': 'Import-Export',
}

import json
import os
from pathlib import Path
import subprocess
import uuid
import secrets
import time
import queue
from datetime import datetime
from .receiver import Receiver

import bpy
from bpy.props import BoolProperty, EnumProperty, PointerProperty, StringProperty

from .converter import import_model
from .watch_core import DownloadWatcher, discover


class _Session:
    def __init__(self):
        self.watcher = None
        self.watching = False
        self.last_watch_poll = 0.0
        self.root = ''
        self.queue = []
        self.running = None
        self.last_file = ''
        self.last_blend = ''
        self.last_report = ''
        self.direct_report = {}
        self.status = 'Ожидание. Включи наблюдение или импортируй файл.'


SESSION = _Session()
if globals().get('RECEIVER'):
    RECEIVER.close()
RECEIVER = None
LAST_COLLECTION = None


def _credentials():
    config = Path(bpy.utils.user_resource('CONFIG'))
    config.mkdir(parents=True, exist_ok=True)
    path = config / 'mesh-scout-pair.json'
    return path


def _autostart_config():
    path = Path(bpy.utils.user_resource('CONFIG')) / 'mesh-scout-autostart.json'
    try:
        return json.loads(path.read_text(encoding='utf-8')).get('enabled') is True
    except (OSError, ValueError, TypeError):
        return False


def _set_autostart(enabled):
    path = Path(bpy.utils.user_resource('CONFIG')) / 'mesh-scout-autostart.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'enabled': bool(enabled)}), encoding='utf-8')


def _autostart_receiver():
    global RECEIVER
    if RECEIVER is not None or not _autostart_config():
        return None
    try:
        pair = json.loads(_credentials().read_text(encoding='utf-8'))
        options = bpy.context.scene.mesh_scout_bridge
        RECEIVER = Receiver(pair['origin'], pair['token'],
            import_root=os.environ.get('MESH_SCOUT_IMPORT_ROOT') or bpy.path.abspath(options.originals_dir))
        SESSION.status = 'Mesh Scout: Bridge 127.0.0.1:17553 запущен автоматически.'
    except OSError as exc:
        SESSION.status = 'Bridge автозапуск HOLD: порт 17553 занят или недоступен: ' + str(exc)[:100]
    except Exception as exc:
        SESSION.status = 'Bridge автозапуск HOLD: ' + str(exc)[:140]
    return None  # One-shot; existing Blender main timer handles import jobs.


class MESHSCOUT_OT_autostart(bpy.types.Operator):
    bl_idname = 'mesh_scout.toggle_autostart'
    bl_label = 'Автозапуск Bridge: переключить'

    def execute(self, context):
        enabled = not _autostart_config()
        _set_autostart(enabled)
        SESSION.status = 'Автозапуск Bridge: ' + ('ВКЛ' if enabled else 'ВЫКЛ') + ' (со следующего запуска Blender)'
        return {'FINISHED'}


def _direct_tick():
    global LAST_COLLECTION
    if RECEIVER is None:
        return
    RECEIVER.expire()
    try:
        jid, path, host = RECEIVER.queue.get_nowait()
    except queue.Empty:
        return
    if RECEIVER.jobs[jid]['status'] == 'cancelled':
        return
    RECEIVER.jobs[jid]['status'] = 'importing'
    before = set(bpy.data.objects)
    collection = None
    try:
        import_model(bpy, path, pack_images=bpy.context.scene.mesh_scout_bridge.pack_import_images)
        added = set(bpy.data.objects) - before
        meshes = [o for o in added if o.type == 'MESH']
        if not meshes:
            raise ValueError('Importer created no meshes')
        collection = bpy.data.collections.new('Mesh Scout / ' + host + ' / ' + datetime.now().strftime('%H:%M:%S'))
        bpy.context.scene.collection.children.link(collection)
        for obj in added:
            for old in list(obj.users_collection):
                old.objects.unlink(obj)
            collection.objects.link(obj)
        materials = {m for o in meshes for m in o.data.materials if m}
        images = {n.image for m in materials if m.use_nodes for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image}
        warnings = RECEIVER.jobs[jid].get('warnings', [])
        for image in images:
            if len(image.pixels) > 0:
                if bpy.context.scene.mesh_scout_bridge.pack_import_images and not image.packed_file:
                    image.pack()
            else:
                warnings.append('Missing image: ' + image.name[:80])
        linked = set()
        for material in materials:
            if not material.use_nodes:
                continue
            reachable = {n for n in material.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output}
            changed = True
            while changed:
                before_count = len(reachable)
                for link in material.node_tree.links:
                    if link.is_valid and link.to_node in reachable:
                        reachable.add(link.from_node)
                changed = len(reachable)!=before_count
            linked.update(n.image for n in reachable if n.type=='TEX_IMAGE' and n.image and n.image.has_data)
        for image in images-linked:
            if image.has_data:
                warnings.append('Unlinked texture retained: '+image.name[:80])
        for mesh in meshes:
            mesh.data.calc_loop_triangles()
        stats = dict(unlinked_images=len(images-linked), triangles=sum(len(o.data.loop_triangles) for o in meshes), uv_layers=sum(len(o.data.uv_layers) for o in meshes), collection=collection.name, meshes=len(meshes), vertices=sum(len(o.data.vertices) for o in meshes),
                     materials=len(materials), images=len(images), missing_assets=sum('Missing ' in w or 'Unverified sampler' in w or 'Texture unsupported' in w or 'Texture readback' in w for w in warnings), linked_images=len(linked),
                     uv=sum(bool(o.data.uv_layers) for o in meshes))
        RECEIVER.jobs[jid].update(status='done', result='PARTIAL' if warnings else 'PASS', warnings=warnings, **stats)
        collection['mesh_scout_job_id'] = jid
        collection['mesh_scout_source_host'] = host
        collection['mesh_scout_originals'] = RECEIVER.jobs[jid].get('originals_dir','')
        SESSION.direct_report = RECEIVER.jobs[jid].copy()
        LAST_COLLECTION = collection
        SESSION.status = 'Импортировано: ' + json.dumps(stats, ensure_ascii=False)
        if warnings:
            SESSION.status += ' · Частично: ' + '; '.join(warnings)
        for area in bpy.context.screen.areas if bpy.context.screen else []:
            area.tag_redraw()
    except Exception as exc:
        for obj in set(bpy.data.objects) - before:
            bpy.data.objects.remove(obj, do_unlink=True)
        if collection:
            bpy.data.collections.remove(collection)
        RECEIVER.jobs[jid].update(status='error', error='Importer: ' + str(exc)[:180])
        SESSION.status = RECEIVER.jobs[jid]['error']
    finally:
        RECEIVER.write_receipt(jid)
        RECEIVER.release(jid)


class MESHSCOUT_OT_bridge(bpy.types.Operator):
    bl_idname = 'mesh_scout.direct_bridge'
    bl_label = 'Start / Stop Bridge'

    def execute(self, context):
        global RECEIVER
        if RECEIVER:
            RECEIVER.close()
            RECEIVER = None
            SESSION.status = 'Bridge остановлен'
            return {'FINISHED'}
        try:
            pair = json.loads(_credentials().read_text())
            RECEIVER = Receiver(pair['origin'], pair['token'], import_root=os.environ.get('MESH_SCOUT_IMPORT_ROOT') or bpy.path.abspath(context.scene.mesh_scout_bridge.originals_dir))
            SESSION.status = 'Bridge: 127.0.0.1:17553 · подключён'
            return {'FINISHED'}
        except OSError as exc:
            self.report({'ERROR'}, 'Bridge: порт 17553 занят; останови Bridge в другом Blender.' if getattr(exc, 'winerror', None) == 10048 else 'Сначала Pair Extension: ' + str(exc)[:120])
            return {'CANCELLED'}
        except Exception as exc:
            self.report({'ERROR'}, 'Pair Extension: ' + str(exc)[:160])
            return {'CANCELLED'}


class MESHSCOUT_OT_pair(bpy.types.Operator):
    bl_idname = 'mesh_scout.pair_extension'
    bl_label = 'Pair Extension / скопировать код'

    def execute(self, context):
        import re
        global RECEIVER
        extid = context.scene.mesh_scout_bridge.extension_id.strip()
        if not re.fullmatch('[a-p]{32}', extid):
            self.report({'ERROR'}, 'Вставь ID расширения из chrome://extensions')
            return {'CANCELLED'}
        if RECEIVER:
            RECEIVER.close()
            RECEIVER = None
        token = secrets.token_urlsafe(32)
        _credentials().write_text(json.dumps(dict(origin='chrome-extension://' + extid, token=token)))
        context.window_manager.clipboard = token
        SESSION.status = 'Код скопирован. Вставь в Mesh Scout, затем Start Bridge.'
        return {'FINISHED'}


class MESHSCOUT_OT_remove_direct(bpy.types.Operator):
    bl_idname = 'mesh_scout.remove_direct'
    bl_label = 'Удалить последний импорт'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        global LAST_COLLECTION
        if LAST_COLLECTION and LAST_COLLECTION.name in bpy.data.collections:
            for obj in list(LAST_COLLECTION.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(LAST_COLLECTION)
            LAST_COLLECTION = None
        return {'FINISHED'}


def _prefs(context):
    if not context.scene:
        raise RuntimeError('Нет активной сцены.')
    return context.scene.mesh_scout_bridge


def _formats(settings):
    return sorted(settings.formats)


def _latest(settings):
    files = discover(bpy.path.abspath(settings.download_dir))
    if not files:
        raise RuntimeError('Файлы Mesh Scout не найдены. Проверь папку загрузок.')
    return files[0]


def _import_gui(path):
    if path.suffix.lower() == '.zip':
        raise RuntimeError('ZIP-пакет сначала конвертируй в GLB или BLEND.')
    before = {obj.as_pointer() for obj in bpy.data.objects}
    import_model(bpy, path)
    added = [o for o in bpy.data.objects if o.as_pointer() not in before]
    if not added:
        raise RuntimeError('Импорт не создал объектов.')
    SESSION.status = f'Импортировано {len(added)} объектов: {path.name[:45]}'
    SESSION.last_file = str(path)
    return added


def _enqueue(path, settings):
    if len(SESSION.queue) >= 25:
        SESSION.status = 'Очередь конвертации заполнена (25).'
        return
    key = str(path)
    if SESSION.running and SESSION.running['input'] == key:
        return
    if any(job['input'] == key for job in SESSION.queue):
        return
    target = Path(bpy.path.abspath(settings.output_dir)).expanduser().resolve()
    SESSION.queue.append({'input': key, 'output': str(target), 'formats': _formats(settings)})
    SESSION.status = f'Очередь: {len(SESSION.queue)}; следующий: {path.name[:38]}'


def _start_job(job):
    script = Path(__file__).with_name('converter.py')
    root = Path(job['output'])
    logs = root / '_bridge_logs'
    logs.mkdir(parents=True, exist_ok=True)
    job_id = uuid.uuid4().hex[:10]
    report = logs / (job_id + '.json')
    logfile = logs / (job_id + '.log')
    cmd = [bpy.app.binary_path, '--background', '--factory-startup', '--disable-autoexec',
           '--python', str(script), '--', '--input', job['input'], '--out-dir', str(root),
           '--formats', ','.join(job['formats']), '--report', str(report)]
    with logfile.open('wb') as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, close_fds=True)
    return {'process': proc, 'report': str(report), 'log': str(logfile), **job}


def _tick_job():
    running = SESSION.running
    if running is not None:
        code = running['process'].poll()
        if code is None:
            return
        SESSION.running = None
        try:
            info = json.loads(Path(running['report']).read_text(encoding='utf-8'))
            SESSION.last_report = running['report']
        except Exception:
            info = {'status': 'error', 'message': f'Проверь лог: {running["log"]}'}
        if code == 0 and info.get('status') == 'ok':
            SESSION.last_blend = info.get('files', {}).get('BLEND', '')
            stats = info.get('stats', {})
            SESSION.status = (f'Готово: {len(info.get("files", {}))} формат(а), '
                              f'{stats.get("meshes", 0)} мешей. {Path(running["input"]).name[:30]}')
        else:
            SESSION.status = 'Ошибка: ' + str(info.get('message') or 'Смотри отчёт конвертера.')[:115]
    if SESSION.running is None and SESSION.queue:
        job = SESSION.queue.pop(0)
        try:
            SESSION.running = _start_job(job)
            SESSION.status = 'Blender конвертирует в фоне: ' + Path(job['input']).name[:55]
        except Exception as exc:
            SESSION.status = 'Не удалось запустить Blender: ' + str(exc)[:100]


def _timer():
    # All bpy calls here run on Blender's main thread. Converter runs separately.
    try:
        _direct_tick()
        scene = bpy.context.scene
        if scene is not None and SESSION.watching and SESSION.watcher and time.monotonic() - SESSION.last_watch_poll >= 2.0:
            SESSION.last_watch_poll = time.monotonic()
            settings = scene.mesh_scout_bridge
            root = bpy.path.abspath(settings.download_dir)
            if root != SESSION.root:
                SESSION.watcher = DownloadWatcher(root)
                SESSION.watcher.prime()
                SESSION.root = root
            for path in SESSION.watcher.poll():
                SESSION.last_file = str(path)
                if settings.auto_import and path.suffix.lower() != '.zip':
                    try:
                        _import_gui(path)
                    except Exception as exc:
                        SESSION.status = 'Импорт: ' + str(exc)[:110]
                if settings.auto_convert:
                    _enqueue(path, settings)
        _tick_job()
    except Exception as exc:
        SESSION.status = 'Bridge: ' + str(exc)[:110]
    return 0.5  # Poll at low frequency; no background thread accesses bpy.


class MESHSCOUT_Settings(bpy.types.PropertyGroup):
    show_advanced: BoolProperty(name='Расширенные настройки', default=False)
    originals_dir: StringProperty(name='Originals folder', subtype='DIR_PATH', default=str(Path.home()/'Documents'/'MeshScoutImports'))
    pack_import_images: BoolProperty(name='Pack external images', default=True)
    extension_id: StringProperty(name="Chrome Extension ID", default="")
    download_dir: StringProperty(name='Папка загрузок', subtype='DIR_PATH',
        default=str(Path.home() / 'Downloads'),
        description='Папка Chrome Downloads; ищем mesh-scout-gpu-*.glb и MeshScout/**/*')
    output_dir: StringProperty(name='Результаты', subtype='DIR_PATH',
        default=str(Path.home() / 'Documents' / 'MeshScoutConverted'))
    auto_import: BoolProperty(name='Автоимпорт в сцену', default=True,
        description='Импортирует новый файл в открытую сцену Blender. Не сохраняет её.')
    auto_convert: BoolProperty(name='Автоконвертация (фон)', default=True,
        description='Запускает отдельный Blender для создания файлов без изменения текущей сцены.')
    formats: EnumProperty(name='Форматы', options={'ENUM_FLAG'},
        items=[('BLEND', '.blend', 'Blender project', 1),
               ('GLB', '.glb', 'glTF binary', 2),
               ('FBX', '.fbx', 'Autodesk FBX', 4),
               ('OBJ', '.obj', 'Wavefront OBJ', 8),
               ('STL', '.stl', 'STL mesh', 16),
               ('USD', '.usd', 'USD', 32)], default={'BLEND', 'FBX'})


class MESHSCOUT_OT_watch(bpy.types.Operator):
    bl_idname = 'mesh_scout.watch'
    bl_label = 'Старт / Стоп наблюдения'
    bl_description = 'Начать или остановить слежение за новыми загрузками Mesh Scout'

    def execute(self, context):
        if SESSION.watching:
            SESSION.watching = False
            SESSION.watcher = None
            SESSION.status = 'Наблюдение выключено. Очередь конвертации сохранена.'
        else:
            settings = _prefs(context)
            root = bpy.path.abspath(settings.download_dir)
            if not Path(root).is_dir():
                self.report({'ERROR'}, 'Укажи существующую папку Downloads.')
                return {'CANCELLED'}
            SESSION.root = root
            SESSION.watcher = DownloadWatcher(root)
            SESSION.watcher.prime()  # Don't unexpectedly import hundreds of old downloads.
            SESSION.watching = True
            SESSION.status = 'Слежение включено. Новые GLB будут обработаны после записи.'
        return {'FINISHED'}


class MESHSCOUT_OT_import_latest(bpy.types.Operator):
    bl_idname = 'mesh_scout.import_latest'
    bl_label = 'Импортировать последний'
    bl_description = 'Импортирует найденную модель в текущую сцену без сохранения файла'

    def execute(self, context):
        try:
            path = _latest(_prefs(context))
            _import_gui(path)
            self.report({'INFO'}, SESSION.status)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc)[:250]); return {'CANCELLED'}


class MESHSCOUT_OT_convert_latest(bpy.types.Operator):
    bl_idname = 'mesh_scout.convert_latest'
    bl_label = 'Конвертировать последний'
    bl_description = 'Запускает отдельный фоновый Blender; текущий .blend не изменяется'

    def execute(self, context):
        try:
            settings = _prefs(context)
            if not settings.formats:
                raise RuntimeError('Выбери хотя бы один выходной формат.')
            latest = _latest(settings)
            _enqueue(latest, settings)
            self.report({'INFO'}, 'Файл добавлен в очередь конвертации.')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc)[:250]); return {'CANCELLED'}




class MESHSCOUT_OT_import_file(bpy.types.Operator):
    bl_idname = 'mesh_scout.import_file'
    bl_label = 'Выбрать модель для импорта'
    bl_description = 'Импортировать конкретный GLB, GLTF, FBX, OBJ, STL, PLY, DAE, USD'
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default='*.glb;*.gltf;*.fbx;*.obj;*.stl;*.ply;*.dae;*.usd;*.usdc;*.usdz', options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            _import_gui(Path(self.filepath))
            self.report({'INFO'}, SESSION.status)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc)[:250]); return {'CANCELLED'}


class MESHSCOUT_OT_convert_file(bpy.types.Operator):
    bl_idname = 'mesh_scout.convert_file'
    bl_label = 'Выбрать модель для конвертации'
    bl_description = 'Конвертировать выбранный файл или Mesh Scout ZIP фоновым Blender'
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default='*.glb;*.gltf;*.fbx;*.obj;*.stl;*.ply;*.dae;*.usd;*.usdc;*.usdz;*.zip', options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            path = Path(self.filepath)
            if not path.is_file():
                raise ValueError('Файл не найден.')
            settings = _prefs(context)
            if not settings.formats:
                raise ValueError('Выбери хотя бы один выходной формат.')
            _enqueue(path, settings)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc)[:250]); return {'CANCELLED'}


class MESHSCOUT_OT_open_blend(bpy.types.Operator):
    bl_idname = 'mesh_scout.open_converted_blend'
    bl_label = 'Открыть .blend отдельно'
    bl_description = 'Открывает готовый .blend в НОВОМ окне Blender, не закрывая текущий проект'

    def execute(self, context):
        path = Path(SESSION.last_blend)
        if not path.is_file() or path.suffix.lower() != '.blend':
            self.report({'ERROR'}, 'Сначала создай .blend через конвертер.')
            return {'CANCELLED'}
        try:
            subprocess.Popen([bpy.app.binary_path, '--disable-autoexec', str(path)],
                             stdin=subprocess.DEVNULL, close_fds=True)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc)[:250]); return {'CANCELLED'}


class MESHSCOUT_OT_open_folder(bpy.types.Operator):
    bl_idname = 'mesh_scout.open_output_folder'
    bl_label = 'Открыть папку результатов'
    bl_description = 'Показывает файлы конвертации в проводнике'

    def execute(self, context):
        folder = Path(bpy.path.abspath(_prefs(context).output_dir)).expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == 'nt':
                os.startfile(str(folder))
            elif os.uname().sysname == 'Darwin':
                subprocess.Popen(['open', str(folder)])
            else:
                subprocess.Popen(['xdg-open', str(folder)])
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc)[:250]); return {'CANCELLED'}


class MESHSCOUT_PT_sidebar(bpy.types.Panel):
    bl_label = 'Mesh Scout · Blender Bridge'
    bl_idname = 'MESHSCOUT_PT_sidebar'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Mesh Scout'

    def draw(self, context):
        layout = self.layout
        settings = _prefs(context)
        box = layout.box()
        box.label(text='Mesh Scout → Blender', icon='IMPORT')
        box.label(text='● Подключён · 127.0.0.1:17553' if RECEIVER else '○ Ожидание · Blender Bridge OFF')
        box.operator('mesh_scout.direct_bridge', text='Остановить' if RECEIVER else 'Запустить Bridge')
        box.prop(settings, 'pack_import_images', text='Сохранить текстуры внутри .blend')
        report = SESSION.direct_report
        if report:
            box.label(text=f"{report.get('meshes',0)} мешей · {report.get('images',0)} текстур")
            box.label(text=f"UV: {report.get('uv',0)} · Привязано: {report.get('linked_images',0)}")
            box.operator('mesh_scout.remove_direct', text='Удалить последний импорт')
        box.label(text='Текущая сцена не сохраняется автоматически.')
        layout.prop(settings, 'show_advanced', text='Настройки / диагностика')
        if not settings.show_advanced:
            return

        box = layout.box()
        box.label(text='Подключение и безопасность')
        box.prop(settings, 'extension_id')
        box.prop(settings, 'originals_dir')
        box.label(text='Автозапуск: ' + ('ВКЛ' if _autostart_config() else 'ВЫКЛ'))
        box.operator('mesh_scout.toggle_autostart')
        box.operator('mesh_scout.pair_extension')
        box = layout.box()
        box.label(text='Импорт из загрузок (резервный режим)')
        box.prop(settings, 'download_dir', text='')
        row = box.row(align=True)
        row.operator('mesh_scout.watch', text='Стоп' if SESSION.watching else 'Следить')
        row.operator('mesh_scout.import_latest', text='Импорт')
        box.operator('mesh_scout.import_file', text='Выбрать файл')
        box.prop(settings, 'auto_import')
        box.prop(settings, 'auto_convert')
        box = layout.box()
        box.label(text='Фоновая конвертация')
        box.prop(settings, 'output_dir', text='')
        box.prop(settings, 'formats')
        box.operator('mesh_scout.convert_latest', text='Последний')
        box.operator('mesh_scout.convert_file', text='Выбрать файл / ZIP')
        row = box.row(align=True)
        row.operator('mesh_scout.open_converted_blend', text='Открыть .blend')
        row.operator('mesh_scout.open_output_folder', text='Папка')
        box = layout.box()
        box.label(text='Состояние')
        for i in range(0, min(len(SESSION.status), 150), 36):
            box.label(text=SESSION.status[i:i+36])
        if report:
            for warning in report.get('warnings', [])[:4]:
                box.label(text=str(warning)[:36])


CLASSES = (MESHSCOUT_OT_autostart, MESHSCOUT_OT_bridge, MESHSCOUT_OT_pair, MESHSCOUT_OT_remove_direct, MESHSCOUT_Settings, MESHSCOUT_OT_watch, MESHSCOUT_OT_import_latest,
           MESHSCOUT_OT_convert_latest, MESHSCOUT_OT_import_file,
           MESHSCOUT_OT_convert_file, MESHSCOUT_OT_open_blend,
           MESHSCOUT_OT_open_folder, MESHSCOUT_PT_sidebar)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mesh_scout_bridge = PointerProperty(type=MESHSCOUT_Settings)
    if not bpy.app.timers.is_registered(_timer):
        bpy.app.timers.register(_timer, first_interval=2.0, persistent=True)
    if _autostart_config() and not bpy.app.timers.is_registered(_autostart_receiver):
        bpy.app.timers.register(_autostart_receiver, first_interval=1.0)


def unregister():
    global RECEIVER
    if RECEIVER:
        RECEIVER.close()
        RECEIVER = None
    SESSION.watching = False
    if bpy.app.timers.is_registered(_timer):
        bpy.app.timers.unregister(_timer)
    if bpy.app.timers.is_registered(_autostart_receiver):
        bpy.app.timers.unregister(_autostart_receiver)
    if hasattr(bpy.types.Scene, 'mesh_scout_bridge'):
        del bpy.types.Scene.mesh_scout_bridge
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

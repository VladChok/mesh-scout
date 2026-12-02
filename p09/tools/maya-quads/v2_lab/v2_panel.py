"""Experimental component authoring for the Maya-only Smart Quads V2 stand."""

from collections import Counter
from dataclasses import dataclass, field
import hashlib
import importlib
from importlib.util import module_from_spec, spec_from_file_location
import json
import math
from pathlib import Path
import sys

from maya import cmds
from maya.api import OpenMaya as om

HERE = Path(__file__).resolve().parent
from .hybrid_pairing import hybrid_matching
from .quad_pairing import edge, pair_map


WINDOW = 'MeshScoutSmartQuadsV2Lab'
V1_SOURCE = HERE.parent / 'MeshScout_Quads.py'
V1_SHA256 = '89f9c78052bb350f44ca2dbdaa60ccbdd36858fc8e45edd645ddded9d2a62ce6'
NETWORKX_WHEEL = HERE / 'donors/networkx-3.5-py3-none-any.whl'
NETWORKX_SHA256 = '0030d386a9a06dee3565298b4a734b68589749a544acbb6c412dc9e2489ec6ec'


def load_baseline():
    packaged = HERE / 'deps/MeshScout_Quads.py'
    source = packaged if packaged.is_file() else V1_SOURCE
    try:
        with source.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    except OSError:
        raise RuntimeError('Базовый MeshScout_Quads.py отсутствует в стенде.') from None
    if digest != V1_SHA256:
        raise RuntimeError('SHA‑256 базового MeshScout_Quads.py не совпадает с манифестом стенда.')
    spec = spec_from_file_location('_mesh_scout_v2_lab_baseline', source)
    if spec is None or spec.loader is None:
        raise RuntimeError('Не удалось загрузить базовый MeshScout_Quads.py.')
    baseline = module_from_spec(spec)
    spec.loader.exec_module(baseline)
    return baseline


ms = load_baseline()


def load_matching_dependency():
    loaded = sys.modules.get('networkx')
    if loaded is not None:
        if getattr(loaded, '__version__', None) != '3.5' or not str(getattr(loaded, '__file__', '')).startswith(
                str(NETWORKX_WHEEL)):
            raise ValueError('Откройте стенд в отдельном сеансе Maya с проверенным NetworkX 3.5.')
        return
    try:
        with NETWORKX_WHEEL.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    except OSError:
        raise ValueError('Проверенный NetworkX 3.5 отсутствует в папке donors.') from None
    if digest != NETWORKX_SHA256:
        raise ValueError('SHA‑256 NetworkX 3.5 не совпадает с манифестом стенда.')
    wheel = str(NETWORKX_WHEEL)
    sys.path.insert(0, wheel)
    try:
        importlib.import_module('networkx')
    finally:
        sys.path.remove(wheel)


def geometry_stamp(path):
    mesh = om.MFnMesh(path)
    counts, vertices = mesh.getVertices()
    data = (list(counts), list(vertices), [tuple(p) for p in mesh.getPoints(om.MSpace.kObject)])
    return hashlib.sha256(json.dumps(data, allow_nan=False).encode()).hexdigest()


def selected_components(component_type):
    selection = om.MGlobal.getActiveSelectionList()
    if not selection.length():
        raise ValueError('Выделите компоненты одной сетки.')
    path = None
    ids = set()
    for i in range(selection.length()):
        try:
            current, component = selection.getComponent(i)
        except (RuntimeError, TypeError):
            raise ValueError('Выделите компоненты одной полигональной сетки.') from None
        if not current.hasFn(om.MFn.kMesh) or component.isNull() or component.apiType() != component_type:
            raise ValueError('Выделение должно содержать только компоненты нужного типа.')
        if current.isInstanced() or cmds.getAttr(current.fullPathName() + '.intermediateObject'):
            raise ValueError('Выберите обычную полигональную сетку без инстансов.')
        if path is not None and current != path:
            raise ValueError('За один проход можно обработать одну сетку.')
        path = current
        ids.update(om.MFnSingleIndexedComponent(component).getElements())
    if not ids:
        raise ValueError('В выделении нет компонентов.')
    return path, ids


@dataclass
class Marks:
    uuid: str | None = None
    stamp: str | None = None
    keep_edges: set = field(default_factory=set)
    remove_diagonals: set = field(default_factory=set)
    guide_faces: set = field(default_factory=set)

    def check(self, path):
        uid = om.MFnDependencyNode(path.node()).uuid().asString()
        stamp = geometry_stamp(path)
        if self.uuid is not None:
            if self.uuid != uid:
                raise ValueError('Пометки относятся к другой сетке. Сбросьте их перед сменой объекта.')
            if self.stamp != stamp:
                raise ValueError('Сетка менялась после разметки. Сбросьте пометки и выделите компоненты заново.')
        return uid, stamp

    def path(self):
        if self.uuid is None:
            raise ValueError('Сначала отметьте рёбра, направляющие квады или выделите область.')
        shapes = cmds.ls(self.uuid, long=True, type='mesh') or []
        if len(shapes) != 1:
            raise ValueError('Исходная сетка отсутствует. Сбросьте пометки.')
        path = ms._path(shapes[0])
        if path.isInstanced() or cmds.getAttr(path.fullPathName() + '.intermediateObject'):
            raise ValueError('Статус исходной сетки изменился. Проверьте инстансы и промежуточные формы.')
        self.check(path)
        return path

    def mark_edges(self, keep):
        path, ids = selected_components(om.MFn.kMeshEdgeComponent)
        uid, stamp = self.check(path)
        mesh = om.MFnMesh(path)
        picked = {edge(*mesh.getEdgeVertices(i)) for i in ids}
        wanted = self.keep_edges if keep else self.remove_diagonals
        opposite = self.remove_diagonals if keep else self.keep_edges
        if picked & opposite:
            raise ValueError('Часть рёбер уже помечена противоположной командой.')
        wanted.update(picked)
        self.uuid, self.stamp = uid, stamp

    def mark_guides(self):
        path, ids = selected_components(om.MFn.kMeshPolygonComponent)
        uid, stamp = self.check(path)
        mesh = om.MFnMesh(path)
        if any(mesh.polygonVertexCount(i) != 4 for i in ids):
            raise ValueError('Для Guide Quads выделите существующие четырёхугольники.')
        self.guide_faces.update(ids)
        self.uuid, self.stamp = uid, stamp


def matrix_equal(left, right):
    return all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(left, right))


def shader_names(source):
    labels = [om.MFnDependencyNode(node).name() for node in source.shaders]
    return tuple(labels[index] if index >= 0 else None for index in source.shader_ids)


def source_state(mesh):
    return (mesh.faces, mesh.edges, mesh.tess, tuple(tuple(p) for p in mesh.points),
            tuple(tuple(n) for n in mesh.normals), mesh.normal_ids, mesh.locked, mesh.uv, mesh.colors,
            shader_names(mesh), tuple(mesh.path.inclusiveMatrix()))


def verify_copy(source, target, rows):
    joined = ms._check_edges(source, target.fn, rows)
    if not matrix_equal(source.path.inclusiveMatrix(), target.path.inclusiveMatrix()):
        raise ValueError('Проверка мировой матрицы не прошла.')
    corners = ms._corner_map(source, rows)
    old_shaders = shader_names(source)
    if shader_names(target) != tuple(old_shaders[owners[0]] for _, owners in rows):
        raise ValueError('Проверка назначений материалов не прошла.')
    if set(source.uv) != set(target.uv) or set(source.colors) != set(target.colors):
        raise ValueError('Изменились наборы UV или цветов вершин.')
    for name in source.uv:
        if tuple(map(tuple, source.fn.getUVs(name))) != tuple(map(tuple, target.fn.getUVs(name))):
            raise ValueError('Изменились значения UV.')
    for name in source.colors:
        if tuple(map(tuple, source.fn.getColors(name))) != tuple(map(tuple, target.fn.getColors(name))):
            raise ValueError('Изменились значения цветов вершин.')
    for face, (_, owners) in enumerate(rows):
        if target.tess[face] != tuple(sorted(tri for owner in owners for tri in source.tess[owner])):
            raise ValueError('Изменилась рендер-триангуляция.')
        for corner, (old_face, old_corner) in enumerate(corners[face]):
            old = source.normals[source.normal_ids[old_face][old_corner]]
            new = target.normals[target.normal_ids[face][corner]]
            if not ms._close_normal(old, new):
                raise ValueError('Изменились нормали поверхности.')
            for old_tables, new_tables in ((source.uv, target.uv), (source.colors, target.colors)):
                for name, table in old_tables.items():
                    previous = table[old_face]
                    current = new_tables[name][face]
                    if bool(previous) != bool(current) or (previous and previous[old_corner] != current[corner]):
                        raise ValueError('Изменились угловые данные сетки.')
    return joined


def work_scene(path):
    shape = path.fullPathName()
    nodes = cmds.listHistory(shape, pruneDagObjects=True) or []
    if any(cmds.objectType(node, isAType='geometryFilter') for node in nodes):
        raise ValueError('V2 рассчитана на статические сетки. История деформации удержана.')
    source = ms._Source(shape)
    if ms._history_pairs(source) is not None:
        raise ValueError('Есть история Triangulate. Откройте рабочий Smart Quads для точного восстановления.')
    return source


@dataclass(frozen=True)
class PlannedCopy:
    source: object
    eligible: dict
    region: set | None
    target_keys: set
    result: object


@dataclass(frozen=True)
class EdgePreview:
    plan: PlannedCopy
    before: tuple
    uid: str
    active_selection: object
    visible_components: tuple

    def is_displayed(self):
        return tuple(om.MGlobal.getActiveSelectionList().getSelectionStrings()) == self.visible_components

    def restore_selection(self):
        if self.is_displayed():
            om.MGlobal.setActiveSelectionList(self.active_selection, om.MGlobal.kReplaceList)


def plan_copy(marks, *, region_only=False):

    load_matching_dependency()
    region = None
    if region_only:
        path, region = selected_components(om.MFn.kMeshPolygonComponent)
        marks.check(path)
    else:
        path = marks.path()
    source = work_scene(path)
    eligible = {key: faces for key, (smooth, faces) in source.edges.items()
                if source.joinable(key, smooth, faces, capture_normals=True)}
    loops = ms._exportable_pairs(source, eligible)
    target_keys = set(marks.remove_diagonals)
    result = hybrid_matching(source, eligible, loops, keep_edges=marks.keep_edges,
                             remove_diagonals=target_keys, guide_faces=marks.guide_faces, region_faces=region)
    return PlannedCopy(source, eligible, region, target_keys, result)


def highlight_preview(plan):
    source = plan.source
    before = source_state(source)
    uid = om.MFnDependencyNode(source.path.node()).uuid().asString()
    restore = om.MGlobal.getActiveSelectionList()
    indices = []
    edge_it = om.MItMeshEdge(source.path)
    while not edge_it.isDone():
        if edge(edge_it.vertexId(0), edge_it.vertexId(1)) in plan.result.selected:
            indices.append(edge_it.index())
        edge_it.next()
    if len(indices) != len(plan.result.selected):
        raise ValueError('Список рёбер изменился. Обновите Preview.')
    components = om.MFnSingleIndexedComponent()
    component = components.create(om.MFn.kMeshEdgeComponent)
    components.addElements(indices)
    selection = om.MSelectionList()
    selection.add((source.path, component))
    om.MGlobal.setActiveSelectionList(selection, om.MGlobal.kReplaceList)
    visible = tuple(om.MGlobal.getActiveSelectionList().getSelectionStrings())
    return EdgePreview(plan, before, uid, restore, visible)


def build_hybrid_copy(marks, *, region_only=False):
    return build_plan(plan_copy(marks, region_only=region_only))


def build_plan(plan, *, exact_preview=False):
    source, eligible, region, target_keys, result = (
        plan.source, plan.eligible, plan.region, plan.target_keys, plan.result)
    path = source.path
    rejected = Counter(result.rejected)
    data = dict(output=None, joined=0, rejected=rejected, skipped_components=result.skipped_components)
    if not result.selected:
        return data

    selection = om.MGlobal.getActiveSelectionList()
    shape = path.fullPathName()
    source_parent = shape.rsplit('|', 1)[0]
    target_node = None
    source_before = source_state(source)
    undo = cmds.undoInfo(query=True, state=True)
    if undo:
        cmds.undoInfo(openChunk=True, chunkName='Smart Quads V2 Lab')
    try:
        label = source_parent.rsplit('|', 1)[-1].rsplit(':', 1)[-1]
        target_node = cmds.createNode('transform', name=f':{label}_SmartQuadsV2#')
        cmds.xform(target_node, worldSpace=True, matrix=list(path.inclusiveMatrix()))
        for pivot in ('rotatePivot', 'scalePivot'):
            value = cmds.xform(source_parent, query=True, worldSpace=True, **{pivot: True})
            cmds.xform(target_node, worldSpace=True, preserve=True, **{pivot: value})
        matched = pair_map(result.selected, result.candidates)
        fn, rows = ms._build_surface(target_node, source, ms._plan(source, matched))
        ms._transfer(source, fn, rows)
        copy = ms._Source(fn.fullPathName())
        restored = set(source.edges).difference(copy.edges)
        if not target_keys.issubset(restored):
            raise ValueError('Maya удержала часть отмеченных диагоналей при повторной триангуляции.')
        if exact_preview and restored != result.selected:
            raise ValueError('Maya удержала часть подсвеченных диагоналей. Копия не создана.')
        if not restored.issubset(result.selected) or source_state(ms._Source(shape)) != source_before:
            raise ValueError('Не удалось подтвердить неизменность исходной сетки и выбранных рёбер.')
        if region is not None and any(not set(eligible[key]).issubset(region) for key in restored):
            raise ValueError('Проверка границ выделенной области не прошла.')
        joined = verify_copy(source, copy, rows)
        if joined:
            data.update(output=target_node, joined=joined)
        else:
            cmds.delete(target_node)
        rejected['maya_recheck'] += len(result.selected) - joined
        return data
    except Exception:
        if target_node and cmds.objExists(target_node):
            cmds.delete(target_node)
        raise
    finally:
        om.MGlobal.setActiveSelectionList(selection, om.MGlobal.kReplaceList)
        if undo:
            cmds.undoInfo(closeChunk=True)


class Panel:
    def __init__(self):
        self.marks = Marks()
        self.preview = None
        self.window = cmds.window(WINDOW, title='Smart Quads V2 · Лаборатория', sizeable=True)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=7, width=400)
        cmds.text(label='Пометки для одной полигональной сетки', align='left')
        self.keep = cmds.button(label='Keep Edge · сохранить выделенные рёбра',
                                command=lambda *_: self.action(self.marks.mark_edges, True))
        self.remove = cmds.button(label='Remove Diagonal · проверить выделенные диагонали',
                                  command=lambda *_: self.action(self.marks.mark_edges, False))
        self.guides = cmds.button(label='Guide Quads · использовать выделенные квады',
                                  command=lambda *_: self.action(self.marks.mark_guides))
        self.counts = cmds.text(align='left', label='Рёбра 0   ·   Диагонали 0   ·   Квады 0')
        cmds.separator()
        self.preview_region = cmds.button(label='Preview выделенных граней',
                                          command=lambda *_: self.show_preview(True))
        self.preview_full = cmds.button(label='Preview всей размеченной сетки',
                                        command=lambda *_: self.show_preview(False))
        cmds.button(label='Убрать Preview', command=self.cancel_preview)
        self.region = cmds.button(label='Копия сетки · обработать только выделенные грани',
                                  annotation='Грани вне выделения останутся в копии без изменений.',
                                  command=lambda *_: self.apply(True))
        self.full = cmds.button(label='Проверенная копия всей размеченной сетки', command=lambda *_: self.apply(False))
        cmds.button(label='Сбросить пометки', command=self.clear)
        self.status = cmds.text(label='Выделите рёбра, квады или грани для обработки.', align='left',
                                wordWrap=True, width=390)
        self.scene_callbacks = [om.MSceneMessage.addCallback(event, self.scene_changed)
                                for event in (om.MSceneMessage.kAfterNew, om.MSceneMessage.kAfterOpen)]
        cmds.scriptJob(uiDeleted=(self.window, self.close), runOnce=True)
        cmds.showWindow(self.window)

    def message(self, text):
        cmds.text(self.status, edit=True, label=text)
        marks = self.marks
        label = (f'Рёбра {len(marks.keep_edges)}   ·   Диагонали {len(marks.remove_diagonals)}'
                 f'   ·   Квады {len(marks.guide_faces)}')
        cmds.text(self.counts, edit=True, label=label)

    def action(self, method, *args):
        try:
            self.reset_preview()
            method(*args)
        except (IndexError, KeyError, ValueError, RuntimeError, TypeError) as error:
            self.message(f'HOLD · {error}')
        else:
            self.message('Пометки добавлены.')

    def clear(self, *_):
        self.reset_preview()
        self.scene_changed()

    def scene_changed(self, *_):
        self.preview = None
        self.marks = Marks()
        if cmds.text(self.status, exists=True):
            self.message('Пометки сброшены.')

    def reset_preview(self):
        preview, self.preview = self.preview, None
        if preview:
            preview.restore_selection()

    def cancel_preview(self, *_):
        self.reset_preview()
        self.message('Preview закрыт.')

    def show_preview(self, region_only):
        try:
            self.reset_preview()
            plan = plan_copy(self.marks, region_only=region_only)
            if not plan.result.selected:
                self.message('HOLD · Нет подтверждённых пар для Preview.')
                return None
            self.preview = highlight_preview(plan)
        except (IndexError, KeyError, ValueError, RuntimeError, TypeError) as error:
            self.message(f'HOLD · {error}')
            return None
        self.message(f'Preview · Подсвечено диагоналей {len(plan.result.selected)}.')
        return self.preview

    def close(self, *_):
        self.reset_preview()
        for callback in self.scene_callbacks:
            om.MMessage.removeCallback(callback)
        self.scene_callbacks.clear()

    def apply(self, region_only):
        try:
            preview = self.preview
            if preview is None:
                result = build_hybrid_copy(self.marks, region_only=region_only)
            else:
                if region_only != (preview.plan.region is not None):
                    raise ValueError('Выберите действие для области, показанной в Preview.')
                displayed = preview.is_displayed()
                self.reset_preview()
                if not displayed:
                    raise ValueError('Выделение изменилось. Обновите Preview.')
                shapes = cmds.ls(preview.uid, long=True, type='mesh') or []
                if len(shapes) != 1:
                    raise ValueError('Исходная сетка для Preview отсутствует.')
                source = work_scene(ms._path(shapes[0]))
                if (source.path.isInstanced() or cmds.getAttr(shapes[0] + '.intermediateObject') or
                        source_state(source) != preview.before):
                    raise ValueError('Сетка изменилась после Preview. Обновите подсветку.')
                plan = PlannedCopy(source, preview.plan.eligible, preview.plan.region,
                                   preview.plan.target_keys, preview.plan.result)
                result = build_plan(plan, exact_preview=True)
        except (IndexError, KeyError, ValueError, RuntimeError, TypeError) as error:
            self.message(f'HOLD · {error}')
            return None
        summary = f'Создана копия {result["output"]} · квадов {result["joined"]}' if result['output'] else (
            'HOLD · Нет подтверждённых пар для копии.')
        held = sum(result['rejected'].values())
        groups = len(result['skipped_components'])
        if held or groups:
            summary += f' · отклонений {held} · удержано областей {groups}'
        self.message(summary)
        return result


def show():
    if cmds.window(WINDOW, exists=True):
        cmds.showWindow(WINDOW)
        return None
    return Panel()


def show_artist_panel():
    window = ms.show()
    layouts = [name for name in cmds.lsUI(long=True, type='columnLayout') or []
               if name.rpartition('|')[0].rsplit('|', 1)[-1] == window]
    if len(layouts) != 1:
        raise RuntimeError('Не найдена основная панель Smart Quads.')
    button = cmds.button('MeshScoutV2ArtistEntry', parent=layouts[0], label='Smart Quads V2 · ручной режим',
                         annotation='Preview и ручные пометки для копии сетки.', command=lambda *_: show())
    return window, button

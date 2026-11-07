# -*- coding: utf-8 -*-
"""Drag into Maya's viewport to make a static quad copy of selected polygon meshes."""
from collections import defaultdict
from math import cos, isfinite, radians
from pathlib import Path
from tempfile import TemporaryDirectory

import maya.api.OpenMaya as om
import maya.cmds as cmds

_CORNER_LIMIT = cos(radians(15))


def _path(name):
    selection = om.MSelectionList()
    selection.add(name)
    return selection.getDagPath(0)


def _rows(counts, values):
    values = list(values)
    offset = 0
    result = []
    for count in counts:
        result.append(tuple(values[offset:offset + count]))
        offset += count
    return result


def _edge(a, b):
    return (a, b) if a < b else (b, a)


def _oriented(triangle):
    i = triangle.index(min(triangle))
    return tuple(triangle[i:] + triangle[:i])


def _tessellation(fn):
    counts, vertices = fn.getTriangles()
    by_face = _rows([3 * n for n in counts], vertices)
    return [tuple(sorted(_oriented(row[i:i + 3]) for i in range(0, len(row), 3))) for row in by_face]


def _close_normal(a, b):
    return (a - b).length() <= 1e-5


class _Source:
    def __init__(self, shape):
        self.path = _path(shape)
        fn = self.fn = om.MFnMesh(self.path)
        if fn.getHoles() or fn.getInvisibleFaces():
            raise ValueError("В меше есть отверстия внутри граней или невидимые грани: " + shape)
        self.points = fn.getPoints()
        self.faces = _rows(*fn.getVertices())
        self.tess = _tessellation(fn)
        self.normals = fn.getNormals()
        self.normal_ids = _rows(*fn.getNormalIds())
        self.locked = [fn.isNormalLocked(i) for i in range(len(self.normals))]
        self.uv = {name: _rows(*fn.getAssignedUVs(name)) for name in fn.getUVSetNames()}
        self.colors = {name: [tuple(fn.getColorIndex(i, j, name) for j in range(len(face)))
                              for i, face in enumerate(self.faces)] for name in fn.getColorSetNames()}
        self.shaders, self.shader_ids = fn.getConnectedShaders(self.path.instanceNumber())
        self.edges = {}
        it = om.MItMeshEdge(self.path)
        while not it.isDone():
            key = _edge(it.vertexId(0), it.vertexId(1))
            self.edges[key] = (fn.isEdgeSmooth(it.index()), tuple(it.getConnectedFaces()))
            it.next()
        self.explicit = bool(self.locked) and all(self.locked) and not any(smooth for smooth, _ in self.edges.values())

    def joinable(self, key, smooth, faces, capture_normals):
        if len(faces) != 2 or not (smooth or (capture_normals and self.explicit)):
            return False
        a, b = faces
        fa, fb = self.faces[a], self.faces[b]
        if len(fa) != 3 or len(fb) != 3 or self.shader_ids[a] != self.shader_ids[b]:
            return False
        if len(set(fa + fb)) != 4:
            return False
        u, v = key
        if (fa[(fa.index(u) + 1) % 3] == v) == (fb[(fb.index(u) + 1) % 3] == v):
            return False
        for vertex in key:
            i, j = fa.index(vertex), fb.index(vertex)
            if not _close_normal(self.normals[self.normal_ids[a][i]], self.normals[self.normal_ids[b][j]]):
                return False
            for table in (*self.uv.values(), *self.colors.values()):
                left, right = table[a], table[b]
                if bool(left) != bool(right) or (left and left[i] != right[j]):
                    return False
        return True


def _new_shape(transform, points, faces):
    builder = om.MFnMesh()
    mesh = builder.create(points, [len(f) for f in faces], [v for f in faces for v in f],
                          parent=_path(transform).node())
    return om.MFnMesh(om.MDagPath.getAPathTo(mesh))


def _exportable_pairs(source, eligible):
    """Check Maya's initial/file-load split before it chooses between neighbors."""
    if not eligible:
        return {}
    points = []
    candidates = []
    for key, (a, b) in eligible.items():
        u, v = key
        fa, fb = source.faces[a], source.faces[b]
        if fa[(fa.index(u) + 1) % 3] != v:
            u, v = v, u
        outer_a = next(x for x in fa if x not in key)
        outer_b = next(x for x in fb if x not in key)
        loop = (u, outer_b, v, outer_a)
        ring = [source.points[i] for i in loop]
        directions = [ring[(j + 1) % 4] - ring[j] for j in range(4)]
        lengths = [d.length() for d in directions]
        if min(lengths) == 0 or max(lengths) > 10 * min(lengths):
            continue
        normal = (ring[2] - ring[0]) ^ (ring[3] - ring[1])
        if any((directions[j - 1] ^ d) * normal <= 0 or
               abs(directions[j - 1] * d) > _CORNER_LIMIT * lengths[j - 1] * lengths[j]
               for j, d in enumerate(directions)):
            continue
        for shift in (0, 1):
            cycle = loop[shift:] + loop[:shift]
            candidates.append((key, cycle))
            points.extend(source.points[vid] for vid in cycle)
    if not candidates:
        return {}
    data = om.MFnMeshData().create()
    geometry = om.MFnMesh().create(points, [4] * len(candidates), list(range(len(points))), parent=data)
    probe = om.MFnMesh(geometry)
    split = _tessellation(probe)
    accepted = {}
    for i, (key, loop) in enumerate(candidates):
        local = 4 * i
        if len(split[i]) == 2:
            diag = {loop[x - local] for x in set(split[i][0]).intersection(split[i][1])}
            if diag == set(key):
                accepted.setdefault(key, loop)
    return accepted


def _pairs(source, angle, capture_normals):
    """Only permit native Quadrangulate to consider edges with compatible corner data."""
    eligible = {key: faces for key, (smooth, faces) in source.edges.items()
                if source.joinable(key, smooth, faces, capture_normals)}
    loops = _exportable_pairs(source, eligible)
    if not loops:
        return {}
    scratch = cmds.createNode("transform", name=":meshScoutQuadScratch#")
    try:
        work = _new_shape(scratch, source.points, source.faces)
        edges = range(work.numEdges)
        work.setEdgeSmoothings(list(edges), [_edge(*work.getEdgeVertices(i)) in loops for i in edges])
        work.cleanupEdgeSmoothing()
        work.updateSurface()
        cmds.polyQuad(scratch, angle=str(angle) + "deg", keepHardEdges=True, keepTextureBorders=True,
                      keepGroupBorder=True, worldSpace=False, constructionHistory=False)
        shape = cmds.listRelatives(scratch, shapes=True, noIntermediate=True, fullPath=True)[0]
        proposed = _rows(*om.MFnMesh(_path(shape)).getVertices())
    finally:
        cmds.delete(scratch)
    original_quads = {frozenset(f) for f in source.faces if len(f) == 4}
    result = {}
    for face in proposed:
        if len(face) != 4 or frozenset(face) in original_quads:
            continue
        candidates = []
        for u, v in ((face[0], face[2]), (face[1], face[3])):
            key = _edge(u, v)
            if key in loops and set(loops[key]) == set(face):
                candidates.append(key)
        if len(candidates) == 1:
            key = candidates[0]
            a, b = sorted(eligible[key])
            if a not in result and b not in result:
                result[a] = (loops[key], (a, b))
                result[b] = None
    return result


def _plan(source, pairs):
    rows = []
    for i, face in enumerate(source.faces):
        item = pairs.get(i, (face, (i,)))
        if item is not None:
            rows.append(item)
    return rows


def _build_surface(transform, source, rows):
    """Keep each original render triangle, including the diagonal of a curved quad."""
    for attempt in range(2):
        fn = _new_shape(transform, source.points, [face for face, _ in rows])
        initial_tess = _tessellation(fn)
        # Check the file-load split and the split Maya recomputes on editing.
        cmds.setAttr(fn.fullPathName() + ".quadSplit", 2)
        fn.setPoints(source.points)
        fn.updateSurface()
        tess = _tessellation(fn)
        fixes = []
        changed = False
        for i, (face, owners) in enumerate(rows):
            wanted = tuple(sorted(tri for owner in owners for tri in source.tess[owner]))
            if tess[i] == wanted and initial_tess[i] == wanted:
                fixes.append((face, owners))
            elif len(owners) == 2 and attempt == 0:
                fixes.extend((source.faces[owner], (owner,)) for owner in owners)
                changed = True
            else:
                raise ValueError("Maya изменила поверхность исходной грани.")
        if not changed:
            return fn, rows
        cmds.delete(fn.fullPathName())
        rows = fixes
    raise RuntimeError("Не удалось сохранить триангуляцию поверхности.")


def _corner_map(source, rows):
    result = []
    for face, owners in rows:
        by_vertex = {v: (owner, i) for owner in reversed(owners)
                     for i, v in enumerate(source.faces[owner])}
        result.append([by_vertex[v] for v in face])
    return result


def _transfer(source, target, rows):
    corners = _corner_map(source, rows)
    target.syncObject()
    initial = target.getUVSetNames()
    if initial and source.uv and initial[0] not in source.uv:
        cmds.polyUVSet(target.fullPathName(), rename=True, uvSet=initial[0], newUVSet=next(iter(source.uv)))
        target.syncObject()
    for name, table in source.uv.items():
        if name not in target.getUVSetNames():
            target.createUVSet(name)
        u, v = source.fn.getUVs(name)
        target.setUVs(u, v, name)
        mapped = [[table[f][j] for f, j in refs] if table[refs[0][0]] else [] for refs in corners]
        target.assignUVs([len(row) for row in mapped], [x for row in mapped for x in row], name)
        measured = _rows(*target.getAssignedUVs(name))
        if measured != list(map(tuple, mapped)):
            raise ValueError("Изменились назначения UV в наборе " + name)
    if source.uv:
        target.setCurrentUVSetName(source.fn.currentUVSetName())
    for name, table in source.colors.items():
        rep = source.fn.getColorRepresentation(name)
        target.createColorSet(name, source.fn.isColorClamped(name), rep)
        target.setColors(source.fn.getColors(name), name, rep)
        target.assignColors([table[f][j] for refs in corners for f, j in refs], name)
    if source.colors:
        target.setCurrentColorSetName(source.fn.currentColorSetName())
        cmds.setAttr(target.fullPathName() + ".displayColors", cmds.getAttr(source.fn.fullPathName() + ".displayColors"))

    edges = list(range(target.numEdges))
    target.setEdgeSmoothings(edges, [source.edges.get(_edge(*target.getEdgeVertices(i)), (True, ()))[0] for i in edges])
    target.cleanupEdgeSmoothing()
    target.updateSurface()
    normal_refs = [source.normal_ids[f][j] for refs in corners for f, j in refs]
    _, ids = target.getNormalIds()
    calculated = target.getNormals()
    nf, nv, vectors = [], [], []
    offset = 0
    for face_id, (face, _) in enumerate(rows):
        for vertex in face:
            n = normal_refs[offset]
            if source.locked[n] or not _close_normal(source.normals[n], calculated[ids[offset]]):
                vectors.append(om.MVector(source.normals[n]))
                nf.append(face_id)
                nv.append(vertex)
            offset += 1
    if vectors:
        target.setFaceVertexNormals(vectors, nf, nv)
    final_normals = target.getNormals()
    _, final_ids = target.getNormalIds()
    if len(final_ids) != len(normal_refs) or any(not _close_normal(final_normals[a], source.normals[b])
                                                 for a, b in zip(final_ids, normal_refs)):
        raise ValueError("Maya изменила нормали поверхности.")

    groups = defaultdict(list)
    for i, (_, owners) in enumerate(rows):
        groups[source.shader_ids[owners[0]]].append(i)
    shape = target.fullPathName()
    for slot, faces in groups.items():
        if slot >= 0:
            sg = om.MFnDependencyNode(source.shaders[slot]).name()
            members = shape if len(faces) == len(rows) else [f"{shape}.f[{i}]" for i in faces]
            cmds.sets(members, edit=True, forceElement=sg)


def _linear_quads(dst, source):
    """Linear face division on the original surface, with face-local interpolation."""
    if all(len(f) == 4 for f in source.faces):
        rows = [(face, (i,)) for i, face in enumerate(source.faces)]
        target, rows = _build_surface(dst, source, rows)
        _transfer(source, target, rows)
        return target.numPolygons
    rows = [(tri, (i,)) for i, tris in enumerate(source.tess) for tri in tris]
    parents = {frozenset(tri): owners[0] for tri, owners in rows}
    if len(parents) != len(rows):
        raise ValueError("В модели есть наложенные треугольники с одинаковыми вершинами.")
    target = _new_shape(dst, source.points, [tri for tri, _ in rows])
    _transfer(source, target, rows)
    name = target.fullPathName()
    cmds.polySubdivideFacet(name, divisions=1, mode=0, constructionHistory=False)
    cmds.delete(name, constructionHistory=True)
    target = om.MFnMesh(_path(name))
    counts, verts = target.getVertices()
    faces = _rows(counts, verts)
    if len(faces) != 3 * len(rows) or any(n != 4 for n in counts):
        raise ValueError("Maya не построила четыре угла у каждой грани.")
    n_old = len(source.points)
    endpoints = defaultdict(set)
    for i in range(target.numEdges):
        a, b = target.getEdgeVertices(i)
        if (a < n_old) != (b < n_old):
            endpoints[max(a, b)].add(min(a, b))

    desired_normals = []
    uv_in = {n: source.fn.getUVs(n) for n in source.uv}
    uv_out = {n: (list(u), list(v), {}, [], []) for n, (u, v) in uv_in.items()}
    color_in = {n: source.fn.getColors(n) for n in source.colors}
    color_out = {n: target.getColors(n) for n in source.colors}
    color_values = {n: {} for n in source.colors}
    out_shaders, out_ids = target.getConnectedShaders(0)
    points = target.getPoints()
    for i, face in enumerate(faces):
        old = [v for v in face if v < n_old]
        triangle = frozenset(v for mid in face for v in endpoints.get(mid, ()))
        if len(old) != 1 or triangle not in parents:
            raise ValueError("Не найдена исходная грань после деления.")
        parent = parents[triangle]
        for n, table in source.uv.items():
            uv_out[n][3].append(4 if table[parent] else 0)
        src_slot, out_slot = source.shader_ids[parent], out_ids[i]
        if ((src_slot < 0) != (out_slot < 0) or
                (src_slot >= 0 and source.shaders[src_slot] != out_shaders[out_slot])):
            raise ValueError("Изменилось назначение материала.")
        for local, vertex in enumerate(face):
            contributors = (vertex,) if vertex < n_old else sorted(endpoints.get(vertex) or triangle)
            ids = [source.faces[parent].index(v) for v in contributors]
            w = 1.0 / len(ids)
            pos = om.MVector()
            normal = om.MVector()
            for v, j in zip(contributors, ids):
                pos += om.MVector(source.points[v]) * w
                normal += om.MVector(source.normals[source.normal_ids[parent][j]]) * w
            # Add Divisions may use a weighted face center. Use the same
            # barycentric weights for geometry, texture coordinates and shading.
            points[vertex] = om.MPoint(pos)
            desired_normals.append(normal.normal() if normal.length() > 1e-8 else None)
            for n, (out_u, out_v, new_ids, _, assignments) in uv_out.items():
                src_uv = source.uv[n][parent]
                if not src_uv:
                    continue
                old_ids = tuple(src_uv[j] for j in ids)
                if len(old_ids) == 1:
                    assignments.append(old_ids[0])
                    continue
                # Equal coordinates on two UV islands still have different IDs.
                # Share a midpoint only when both endpoint assignments agree.
                key = (vertex, old_ids)
                if key not in new_ids:
                    new_ids[key] = len(out_u)
                    for output, original in zip((out_u, out_v), uv_in[n]):
                        output.append(sum(original[k] * w for k in old_ids))
                assignments.append(new_ids[key])
            for n, table in source.colors.items():
                old_ids = [table[parent][j] for j in ids]
                if min(old_ids) >= 0:
                    k = target.getColorIndex(i, local, n)
                    value = tuple(sum(color_in[n][k0][axis] * w for k0 in old_ids) for axis in range(4))
                    previous = color_values[n].setdefault(k, value)
                    if k < 0 or any(abs(a-b) > 1e-6 for a,b in zip(value, previous)):
                        raise ValueError("Maya объединила разные цвета вершин " + n)
    target.setPoints(points)
    target.updateSurface()
    for n, (u, v, _, counts, assignments) in uv_out.items():
        target.clearUVs(n)
        target.syncObject()
        if n not in target.getUVSetNames():
            target.createUVSet(n)
        try:
            target.setUVs(u, v, n)
        except RuntimeError as exc:
            raise ValueError(f"UV {name} {n}: current {target.numUVs(n)}, new {len(u)}") from exc
        target.assignUVs(counts, assignments, n)
        if target.getUvShellsIds(n)[0] != source.fn.getUvShellsIds(n)[0]:
            raise ValueError("Изменилось число UV-островов в наборе " + n)
    for n, palette in color_out.items():
        for index, value in color_values[n].items():
            palette[index] = om.MColor(value)
        target.setColors(palette, n, source.fn.getColorRepresentation(n))
    normals = target.getNormals()
    _, normal_ids = target.getNormalIds()
    vectors, face_ids, vertex_ids = [], [], []
    for corner, desired in enumerate(desired_normals):
        if desired is not None and (desired - om.MVector(normals[normal_ids[corner]])).length() > 1e-5:
            vectors.append(desired)
            face_ids.append(corner // 4)
            vertex_ids.append(verts[corner])
    if vectors:
        target.setFaceVertexNormals(vectors, face_ids, vertex_ids)
    actual_normals = target.getNormals()
    _, actual_ids = target.getNormalIds()
    if any(wanted is not None and (om.MVector(actual_normals[index]) - wanted).length() > 1.5e-5
           for index, wanted in zip(actual_ids, desired_normals)):
        raise ValueError("Не удалось сохранить нормали при делении.")
    return len(faces)


def _mesh_selection(nodes):
    shapes = []
    for node in nodes:
        if "." in node:
            raise ValueError("Переключись в Object Mode и выдели объект или группу.")
        if cmds.nodeType(node) == "mesh":
            found = [node]
        else:
            found = cmds.listRelatives(node, allDescendents=True, type="mesh", fullPath=True) or []
        shapes.extend(s for s in found if not cmds.getAttr(s + ".intermediateObject"))
    shapes = list(dict.fromkeys(shapes))
    if not shapes:
        raise ValueError("Выдели модель в Maya.")
    return shapes


def build_copies(nodes=None, angle=30, capture_normals=True, hide_source=False, all_quads=False):
    """Create independent static meshes at the selected objects' world transforms."""
    angle = float(angle)
    if not isfinite(angle) or not 0 <= angle <= 180:
        raise ValueError("Угол должен быть от 0 до 180 градусов.")
    selection = cmds.ls(selection=True, long=True) or []
    shapes = _mesh_selection(selection if nodes is None else nodes)
    made, hidden, reports = [], [], []
    cmds.undoInfo(openChunk=True, chunkName="Mesh Scout Quads")
    try:
        for name in shapes:
            src = _Source(name)
            parent = cmds.listRelatives(name, parent=True, fullPath=True)[0]
            label = parent.rsplit("|", 1)[-1].rsplit(":", 1)[-1] + ("_AllQuads" if all_quads else "_Quads")
            dst = cmds.createNode("transform", name=":" + label)
            dst = cmds.ls(dst, long=True)[0]
            made.append(dst)
            cmds.xform(dst, worldSpace=True, matrix=list(src.path.inclusiveMatrix()))
            for pivot in ("rotatePivot", "scalePivot"):
                value = cmds.xform(parent, query=True, worldSpace=True, **{pivot: True})
                cmds.xform(dst, worldSpace=True, preserve=True, **{pivot: value})
            if all_quads:
                reports.append({"mesh": dst, "joined": 0, "quads": _linear_quads(dst, src), "triangles": 0})
            else:
                pairs = _pairs(src, angle, capture_normals)
                target, rows = _build_surface(dst, src, _plan(src, pairs))
                _transfer(src, target, rows)
                reports.append({"mesh": dst, "joined": sum(len(ids) == 2 for _, ids in rows),
                                "quads": sum(len(face) == 4 for face, _ in rows),
                                "triangles": sum(len(face) == 3 for face, _ in rows)})
        if hide_source:
            for name in shapes:
                plug = name + ".visibility"
                if (not _path(name).isInstanced() and not cmds.referenceQuery(name, isNodeReferenced=True)
                        and cmds.getAttr(plug, settable=True) and cmds.getAttr(plug)):
                    cmds.setAttr(plug, False)
                    hidden.append(plug)
        cmds.select(made, replace=True)
        return reports
    except Exception:
        for plug in hidden:
            cmds.setAttr(plug, True)
        for node in reversed(made):
            if cmds.objExists(node):
                cmds.delete(node)
        if selection:
            cmds.select(selection, replace=True)
        else:
            cmds.select(clear=True)
        raise
    finally:
        cmds.undoInfo(closeChunk=True)


def export_fbx(nodes, filename, overwrite=False):
    """Export the quad faces and their textures using the installed Maya FBX plug-in."""
    import maya.mel as mel
    path = Path(filename)
    if not path.is_absolute() or path.suffix.lower() != ".fbx":
        raise ValueError("Выбери файл с расширением .fbx.")
    if path.exists() and not overwrite:
        raise FileExistsError(str(path))
    if not nodes or not all(cmds.objExists(node) for node in nodes):
        raise ValueError("Сначала создай квад-копию.")
    if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
        cmds.loadPlugin("fbxmaya", quiet=True)
    selection = cmds.ls(selection=True, long=True) or []
    mel.eval("FBXPushSettings;")
    try:
        mel.eval("FBXResetExport;")
        for setting, value in {"Triangulate": "false", "SmoothMesh": "false", "SmoothingGroups": "true",
                               "EmbeddedTextures": "true", "Cameras": "false", "Lights": "false",
                               "GenerateLog": "false"}.items():
            mel.eval(f"FBXExport{setting} -v {value};")
        cmds.select(nodes, replace=True)
        with TemporaryDirectory(prefix=".meshscout-", dir=str(path.parent)) as temp:
            output = Path(temp) / path.name
            cmds.file(str(output), type="FBX export", exportSelected=True, force=True)
            if not output.is_file() or not output.stat().st_size:
                raise RuntimeError("Maya не записала FBX.")
            if overwrite:
                output.replace(path)
            else:
                # On Windows rename refuses a destination created since the initial check.
                output.rename(path)
    finally:
        try:
            mel.eval("FBXPopSettings;")
        finally:
            if selection:
                cmds.select(selection, replace=True)
            else:
                cmds.select(clear=True)
    return str(path)


def show():
    window = "MeshScoutQuadTool"
    if cmds.window(window, exists=True):
        cmds.deleteUI(window)
    cmds.window(window, title="Mesh Scout · Квады", sizeable=True, widthHeight=(370, 205))
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnAttach=("both", 10))
    def change_mode(mode):
        lite = mode == 1
        cmds.floatSliderGrp(angle, edit=True, enable=lite)
        cmds.checkBox(capture, edit=True, enable=lite)
        cmds.text(status, edit=True, label="Выдели модель или группу." if lite else
                  "Каждый исходный треугольник даст 3 квада.")
    mode = cmds.radioButtonGrp(numberOfRadioButtons=2, labelArray2=["Объединить пары", "100% квадов"],
                               select=1, columnWidth2=(165, 160),
                               changeCommand=lambda *_: change_mode(cmds.radioButtonGrp(mode, query=True, select=True)))
    angle = cmds.floatSliderGrp(label="Угол сгиба", field=True, value=30, minValue=0, maxValue=90,
                                fieldMaxValue=180, precision=0, columnWidth3=(80, 40, 190))
    capture = cmds.checkBox(label="Учитывать явные нормали захвата", value=True)
    hide = cmds.checkBox(label="Скрыть исходник после создания копии", value=True)
    status = cmds.text(label="Выдели модель или группу.", align="left", wordWrap=True)
    result_uuids = []

    def build(*_):
        result_uuids.clear()
        cmds.button(save, edit=True, enable=False)
        try:
            rows = build_copies(angle=cmds.floatSliderGrp(angle, q=True, value=True),
                                capture_normals=cmds.checkBox(capture, q=True, value=True),
                                hide_source=cmds.checkBox(hide, q=True, value=True),
                                all_quads=cmds.radioButtonGrp(mode, q=True, select=True) == 2)
            result_uuids[:] = [cmds.ls(row["mesh"], uuid=True)[0] for row in rows]
            cmds.button(save, edit=True, enable=True)
            message = "Квадов: {}. Треугольников: {}.".format(
                sum(row["quads"] for row in rows), sum(row["triangles"] for row in rows))
        except (ValueError, RuntimeError) as exc:
            message = str(exc)
            cmds.warning(message)
        cmds.text(status, edit=True, label=message)

    def save_copy(*_):
        try:
            roots = [name for uid in result_uuids for name in (cmds.ls(uid, long=True) or [])]
            if len(roots) != len(result_uuids):
                raise ValueError("Состав копии изменился. Создай её снова.")
            files = cmds.fileDialog2(fileMode=0, caption="Экспорт квад-копии", fileFilter="FBX (*.fbx)")
            if files:
                export_fbx(roots, files[0], overwrite=True)
                cmds.text(status, edit=True, label="Сохранён " + Path(files[0]).name)
        except (OSError, ValueError, RuntimeError) as exc:
            cmds.text(status, edit=True, label=str(exc))
            cmds.warning(str(exc))

    cmds.button(label="Собрать квады на копии", height=34, command=build)
    save = cmds.button(label="Сохранить копию в FBX…", enable=False, command=save_copy)
    cmds.showWindow(window)
    return window


def onMayaDroppedPythonFile(*_):
    show()

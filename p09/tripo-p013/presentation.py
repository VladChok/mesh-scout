"""Transfer only verified polygon data to the live Maya scene."""
from collections import defaultdict
import hashlib
import json
import math

from maya import cmds
from maya.api import OpenMaya as om
from mesh_scout_clean_maya import _fn

from import_job import shading_proof


MAX_TRANSFER = 128 * 1024 * 1024
DISPLAY = ('castsShadows', 'receiveShadows', 'doubleSided', 'opposite',
           'primaryVisibility', 'visibleInReflections', 'visibleInRefractions',
           'overrideEnabled', 'overrideColor', 'overrideDisplayType', 'template', 'lodVisibility')


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def mesh_data(path):
    fn = _fn(path)
    if fn.isInstanced() or fn.getColorSetNames():
        raise ValueError('PRESENT_INSTANCE_OR_COLOR_SET_HOLD')
    counts, indices = fn.getVertices()
    face_triangles, triangles = fn.getTriangles()
    normals = fn.getNormals(om.MSpace.kObject)
    _, normal_ids = fn.getNormalIds()
    uvs = {}
    for name in fn.getUVSetNames():
        u, v = fn.getUVs(name)
        c, ids = fn.getAssignedUVs(name)
        uvs[name] = [list(u), list(v), list(c), list(ids)]
    shaders, slots = fn.getConnectedShaders(0)
    names = [om.MFnDependencyNode(shader).name() for shader in shaders]
    groups = [names[i] if i >= 0 else None for i in slots]
    smooth = sorted([*sorted(fn.getEdgeVertices(i)), fn.isEdgeSmooth(i)] for i in range(fn.numEdges))
    return dict(points=[list(p)[:3] for p in fn.getPoints(om.MSpace.kObject)],
                counts=list(counts), indices=list(indices), triangles=[list(face_triangles), list(triangles)],
                uvs=uvs, current_uv=fn.currentUVSetName(), normals=[list(normals[i]) for i in normal_ids],
                locks=[fn.isNormalLocked(i) for i in normal_ids], smooth=smooth, groups=groups,
                split=cmds.getAttr(path + '.quadSplit'),
                matrix=cmds.xform(path.rsplit('|', 1)[0], query=True, matrix=True, worldSpace=True))


def _command_state(shape):
    return {key: cmds.getAttr(f'{shape}.{key}') for key in DISPLAY}


def source_state(shapes):
    return {shape: dict(mesh=mesh_data(shape), display=_command_state(shape)) for shape in shapes}


def export_transfer(folder, source_to_result, scene):
    data = {source: mesh_data(result) for source, result in source_to_result.items()}
    raw = json.dumps({'scene': scene, 'parts': data}, allow_nan=False, separators=(',', ':')).encode()
    if len(raw) > MAX_TRANSFER:
        raise ValueError('PRESENT_SIZE_HOLD')
    path = folder / 'viewport.json'
    with path.open('xb') as stream:
        stream.write(raw)
    return hashlib.sha256(raw).hexdigest()


def _new_mesh(parent, data, made):
    # The mesh is created from numeric data under the same owned transform.
    # Never import commands, scripts, connections, or materials from the worker.
    owner = om.MSelectionList().add(parent).getDependNode(0)
    obj = om.MFnMesh().create([om.MPoint(*point) for point in data['points']], data['counts'],
                             data['indices'], parent=owner)
    shape = om.MFnDagNode(obj).fullPathName()
    uid, = cmds.ls(shape, uuid=True)
    made.append(uid)
    cmds.setAttr(shape + '.visibility', False)
    cmds.rename(shape, ':MeshScoutProcessedShape#')
    return _node(uid)


def _assign_attributes(shape, data):
    fn = _fn(shape)
    uvs = data['uvs']
    initial = fn.getUVSetNames()
    if initial and uvs and initial[0] not in uvs:
        cmds.polyUVSet(shape, rename=True, uvSet=initial[0], newUVSet=next(iter(uvs)))
        fn.syncObject()
    for name, (u, v, counts, ids) in uvs.items():
        if name not in fn.getUVSetNames():
            fn.createUVSet(name)
        if u:
            fn.setUVs(u, v, name)
        fn.assignUVs(counts, ids, name)
    if uvs:
        fn.setCurrentUVSetName(data['current_uv'])
    by_edge = {(a, b): flag for a, b, flag in data['smooth']}
    edge_ids = list(range(fn.numEdges))
    flags = [by_edge[tuple(sorted(fn.getEdgeVertices(i)))] for i in edge_ids]
    fn.setEdgeSmoothings(edge_ids, flags)
    fn.cleanupEdgeSmoothing()
    _, ids = fn.getNormalIds()
    normals = list(fn.getNormals(om.MSpace.kObject))
    for index, direction in zip(ids, data['normals']):
        normals[index] = om.MFloatVector(*direction)
    fn.setNormals(normals, om.MSpace.kObject)
    faces = [face for face, count in enumerate(data['counts']) for _ in range(count)]
    locked = [(face, v, direction) for face, v, direction, lock in
              zip(faces, data['indices'], data['normals'], data['locks']) if lock]
    if locked:
        f, v, directions = zip(*locked)
        fn.lockFaceVertexNormals(f, v)
        fn.setFaceVertexNormals([om.MVector(*direction) for direction in directions], f, v, om.MSpace.kObject)
        fn.setEdgeSmoothings(edge_ids, flags)
        fn.cleanupEdgeSmoothing()


def _static_source(shape):
    dag = om.MSelectionList().add(shape).getDagPath(0)
    if (not dag.isVisible() or not cmds.getAttr(shape + '.visibility', settable=True)
            or cmds.referenceQuery(shape, isNodeReferenced=True)
            or cmds.listAttr(shape, userDefined=True) or cmds.listConnections(shape, type='displayLayer')
            or any(cmds.listConnections(shape + '.' + attr, source=True, destination=False)
                   for attr in ('inMesh', 'visibility', *DISPLAY))
            or any(cmds.listConnections(shape + '.' + attr, source=False, destination=True)
                   for attr in ('outMesh', 'worldMesh'))
            or any(cmds.nodeType(group) != 'shadingEngine' for group in cmds.listSets(object=shape) or [])):
        raise ValueError('PRESENT_NONSTATIC_OR_LOCKED_SOURCE_HOLD')


def _vectors_match(a, b, tolerance):
    return len(a) == len(b) and all(math.dist(x, y) <= tolerance for x, y in zip(a, b))


def _verify(actual, expected):
    for key in ('counts', 'indices', 'triangles', 'uvs', 'current_uv', 'locks', 'smooth', 'groups', 'split'):
        if actual[key] != expected[key]:
            raise ValueError('PRESENT_READBACK_' + key.upper() + '_HOLD')
    for key, tolerance in (('points', 1e-6), ('normals', 1e-5)):
        if not _vectors_match(actual[key], expected[key], tolerance):
            raise ValueError('PRESENT_READBACK_' + key.upper() + '_HOLD')
    if math.dist(actual['matrix'], expected['matrix']) > 1e-7:
        raise ValueError('PRESENT_READBACK_TRANSFORM_HOLD')


def _node(uid):
    matches = cmds.ls(uid, long=True) or []
    if len(matches) != 1:
        raise ValueError('PRESENT_NODE_MISSING_OR_AMBIGUOUS')
    return matches[0]


class Presentation:
    """An undoable visibility exchange over exact scene-owned mesh pairs."""

    def __init__(self, folder, report, source):
        self.source = source
        self.created = []
        scene = report.get('viewport_scene')
        path = folder / 'viewport.json'
        if (scene not in ('Repair.mb', 'Smart Quads.mb') or path.resolve() != path.absolute()
                or path.stat().st_size > MAX_TRANSFER or file_hash(folder / scene) != report['scene_sha256'][scene]):
            raise ValueError('PRESENT_WORKER_FILES_HOLD')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != report['viewport_sha256']:
            raise ValueError('PRESENT_TRANSFER_HASH_HOLD')
        transfer = json.loads(raw)
        if transfer['scene'] != scene or transfer['parts'].keys() != source.keys():
            raise ValueError('PRESENT_PARTS_HOLD')
        self.parts = transfer['parts']
        self.textures = shading_proof(source)['textures']

    def _validate(self):
        current = source_state(self.source)
        if current != self.source or shading_proof(self.source)['textures'] != self.textures:
            raise ValueError('PRESENT_SOURCE_CHANGED_HOLD')
        selection = cmds.ls(selection=True, long=True) or []
        if any('.' in item and item.split('.', 1)[0] in (*self.source, *(s.rsplit('|', 1)[0] for s in self.source))
               for item in selection):
            raise ValueError('PRESENT_SOURCE_COMPONENT_EDIT_HOLD')
        for original, data in self.parts.items():
            _static_source(original)
            prior = current[original]['mesh']
            if (math.dist(data['matrix'], prior['matrix']) > 1e-7 or
                    None in data['groups'] or not set(data['groups']).issubset(prior['groups'])):
                raise ValueError('PRESENT_TRANSFORM_OR_MATERIAL_HOLD')

    def apply(self):
        self._validate()
        selection = om.MGlobal.getActiveSelectionList()
        was_modified = cmds.file(query=True, modified=True)
        made = []
        visible = {}
        cmds.undoInfo(stateWithoutFlush=False)
        try:
            for original, data in self.parts.items():
                parent = original.rsplit('|', 1)[0]
                shape = _new_mesh(parent, data, made)
                cmds.setAttr(shape + '.quadSplit', data['split'])
                _assign_attributes(shape, data)
                by_group = defaultdict(list)
                for face, group in enumerate(data['groups']):
                    by_group[group].append(f'{shape}.f[{face}]')
                for group, faces in by_group.items():
                    cmds.sets(shape if len(faces) == len(data['groups']) else faces, edit=True, forceElement=group)
                for key, value in self.source[original]['display'].items():
                    cmds.setAttr(f'{shape}.{key}', value)
                _verify(mesh_data(shape), data)
            if shading_proof([_node(uid) for uid in made])['textures'] != self.textures:
                raise ValueError('PRESENT_TEXTURE_READBACK_HOLD')
        except Exception:
            for uid in reversed(made):
                cmds.delete(_node(uid))
            if not was_modified:
                cmds.file(modified=False)
            raise
        finally:
            cmds.undoInfo(stateWithoutFlush=True)
        self.created = [_node(uid) for uid in made]
        # The verified shapes are kept hidden by Undo and reused by Redo.
        # Only the visibility exchange enters Maya's normal undo queue.
        targets = dict.fromkeys(self.source, False)
        targets.update(dict.fromkeys(self.created, True))
        cmds.undoInfo(openChunk=True, chunkName='Mesh Scout processed mesh')
        try:
            for shape, value in targets.items():
                visible[shape] = not value
                cmds.setAttr(shape + '.visibility', value)
        except Exception:
            cmds.undoInfo(closeChunk=True)
            cmds.undoInfo(stateWithoutFlush=False)
            try:
                for shape, old in visible.items():
                    if cmds.getAttr(shape + '.visibility') != old:
                        cmds.setAttr(shape + '.visibility', old)
                for shape in self.created:
                    if cmds.objExists(shape):
                        cmds.delete(shape)
                if not was_modified:
                    cmds.file(modified=False)
            finally:
                cmds.undoInfo(stateWithoutFlush=True)
            raise
        else:
            cmds.undoInfo(closeChunk=True)
        finally:
            om.MGlobal.setActiveSelectionList(selection)


def present(job, report, source):
    if not cmds.undoInfo(query=True, state=True):
        raise ValueError('PRESENT_UNDO_DISABLED_HOLD')
    operation = Presentation(job, report, source)
    operation.apply()
    return operation.created

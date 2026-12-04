"""Keep Maya transforms and shading graphs while replacing static mesh topology."""
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name='python')

import maya.api.OpenMaya as om
import maya.cmds as cmds

from mesh_scout_clean_maya import _fn, mesh_snapshot
from mesh_scout_clean_topology import edges


SHAPE_ATTRS = ('visibility', 'castsShadows', 'receiveShadows', 'doubleSided', 'opposite',
               'primaryVisibility', 'visibleInReflections', 'visibleInRefractions', 'overrideEnabled',
               'overrideColor', 'overrideDisplayType', 'template', 'lodVisibility', 'holdOut')


def load(path):
    cmds.file(str(path), open=True, force=True, executeScriptNodes=False, loadReferenceDepth='none')
    if cmds.file(query=True, reference=True) or cmds.ls(type='script') or cmds.ls(type='unknown'):
        # Maya creates these stock time-configuration nodes even in empty scenes.
        script_nodes = set(cmds.ls(type='script') or []) - {'sceneConfigurationScriptNode', 'uiConfigurationScriptNode'}
        if cmds.file(query=True, reference=True) or script_nodes or cmds.ls(type='unknown'):
            raise ValueError('MAYA_REFERENCES_OR_SCRIPT_NODES_HOLD')
    if cmds.ls(type=('skinCluster', 'blendShape', 'animCurve')):
        raise ValueError('ANIMATED_OR_RIGGED_SCENE_HOLD')


def objects():
    return sorted(n for n in cmds.ls(dag=True, allPaths=True, long=True, type='mesh') or []
                  if not cmds.getAttr(n + '.intermediateObject'))


def state(name):
    result = mesh_snapshot(name)
    fn = _fn(name)
    result['points'] = [list(point)[:3] for point in fn.getPoints(om.MSpace.kObject)]
    table = fn.getNormals(om.MSpace.kObject)
    _, ids = fn.getNormalIds()
    result['normals'] = [list(table[index]) for index in ids]
    result['normal_locks'] = [fn.isNormalLocked(index) for index in ids]
    shaders, slots = fn.getConnectedShaders(0)
    groups = [om.MFnDependencyNode(node).name() for node in shaders]
    result['materials'] = [groups[index] if index >= 0 else None for index in slots]
    parent = name.rsplit('|', 1)[0]
    result['matrix'] = cmds.xform(parent, query=True, worldSpace=True, matrix=True)
    result['pivots'] = [cmds.xform(parent, query=True, objectSpace=True, **{mode: True})
                        for mode in ('rotatePivot', 'scalePivot')]
    result['uv_settings'] = fn.currentUVSetName()
    iterator = om.MItMeshEdge(fn.object())
    sharp = []
    while not iterator.isDone():
        if not fn.isEdgeSmooth(iterator.index()):
            sharp.append(tuple(sorted((iterator.vertexId(0), iterator.vertexId(1)))))
        iterator.next()
    result['sharp'] = sorted(sharp)
    result['shape_attrs'] = {attr: cmds.getAttr(f'{name}.{attr}') for attr in SHAPE_ATTRS
                             if cmds.attributeQuery(attr, node=name, exists=True)}
    return result


def check_writable(name):
    fn = _fn(name)
    if (fn.isInstanced() or fn.getColorSetNames() or cmds.listAttr(name, userDefined=True) or
            cmds.listConnections(name + '.inMesh', source=True, destination=False) or
            cmds.listConnections(name + '.outMesh', source=False, destination=True) or
            cmds.listConnections(name + '.worldMesh', source=False, destination=True) or
            any(cmds.nodeType(group) != 'shadingEngine' for group in (cmds.listSets(object=name) or [])) or
            cmds.listConnections(name, type='displayLayer') or
            any(cmds.listConnections(f'{name}.{attr}', source=True, destination=False)
                for attr in SHAPE_ATTRS if cmds.attributeQuery(attr, node=name, exists=True))):
        raise ValueError('MAYA_MESH_HAS_NONSTATIC_OR_CUSTOM_DATA')
    if any(not bool(v) for v in state(name)['materials']):
        raise ValueError('MAYA_UNASSIGNED_FACES_HOLD')


def write(name, before, representatives, faces, remap):
    parent_name, shape_name = name.rsplit('|', 1)
    selection = om.MSelectionList().add(parent_name)
    parent = selection.getDependNode(0)
    indices = [vertex for face in faces for vertex in face]
    fn = om.MFnMesh()
    shape = fn.create([om.MPoint(*before['points'][v]) for v in representatives],
                      before['counts'], indices, parent=parent)
    shape_path = om.MFnDagNode(shape).fullPathName()
    if before['uvs'] and 'map1' not in before['uvs']:
        fn.renameUVSet('map1', next(iter(before['uvs'])))
    for uv_name, uv in before['uvs'].items():
        if uv_name not in fn.getUVSetNames():
            fn.createUVSet(uv_name)
        if uv['ids']:
            fn.setUVs(uv['u'], uv['v'], uv_name)
            fn.assignUVs(uv['counts'], uv['ids'], uv_name)
    fn.setCurrentUVSetName(_fn(name).currentUVSetName())
    corner_normals = iter(before['normals'])
    normal_by_face = [{vertex: next(corner_normals) for vertex in face} for face in faces]
    adjacency = edges(faces)
    sharp = {tuple(sorted((remap[a], remap[b]))) for a, b in before['sharp']}
    iterator = om.MItMeshEdge(shape)
    smoothing = []
    while not iterator.isDone():
        a, b = iterator.vertexId(0), iterator.vertexId(1)
        key = tuple(sorted((a, b)))
        connected = adjacency[key]
        smooth = key not in sharp and (len(connected) == 1 or all(
            normal_by_face[connected[0][0]][v] == normal_by_face[connected[1][0]][v] for v in (a, b)))
        smoothing.append((iterator.index(), smooth))
        fn.setEdgeSmoothing(iterator.index(), smooth)
        iterator.next()
    fn.cleanupEdgeSmoothing()
    _, ids = fn.getNormalIds()
    table = list(fn.getNormals(om.MSpace.kObject))
    for normal_id, normal in zip(ids, before['normals']):
        table[normal_id] = om.MFloatVector(*normal)
    fn.setNormals(table, om.MSpace.kObject)
    locked = [(face, vertex, normal) for face, vertex, normal, is_locked in zip(
        (i for i, row in enumerate(faces) for _ in row), indices, before['normals'], before['normal_locks'])
        if is_locked]
    if locked:
        lock_faces, lock_vertices, lock_values = zip(*locked)
        fn.lockFaceVertexNormals(lock_faces, lock_vertices)
        fn.setFaceVertexNormals([om.MVector(*n) for n in lock_values], lock_faces, lock_vertices,
                                om.MSpace.kObject)
        # Maya can harden shared edges when it stores explicit face-vertex normals.
        for edge, smooth in smoothing:
            if fn.isEdgeSmooth(edge) != smooth:
                fn.setEdgeSmoothing(edge, smooth)
        fn.cleanupEdgeSmoothing()
    by_group = {}
    for face, group in enumerate(before['materials']):
        by_group.setdefault(group, []).append(f'{shape_path}.f[{face}]')
    for group, members in by_group.items():
        cmds.sets(shape_path if len(members) == len(faces) else members, edit=True, forceElement=group)
    for attr, value in before['shape_attrs'].items():
        cmds.setAttr(f'{shape_path}.{attr}', value)
    cmds.delete(name)
    cmds.rename(shape_path, ':' + shape_name)


def texture_hashes():
    from repair_scene import file_hash

    result = {}
    groups = {om.MFnDependencyNode(shader).name() for mesh in objects()
              for shader in _fn(mesh).getConnectedShaders(0)[0]}
    upstream = [node for group in groups for plug in ('surfaceShader', 'displacementShader', 'volumeShader')
                for node in (cmds.listConnections(f'{group}.{plug}', source=True, destination=False) or [])]
    visited = set()
    while upstream:
        node = upstream.pop()
        if node in visited:
            continue
        visited.add(node)
        if cmds.nodeType(node) != 'file':
            upstream.extend(cmds.listConnections(node, source=True, destination=False) or [])
            continue
        # Raw FBX may leave an unused legacy file node alongside the actual
        # linked texture. Keep that node as-is and hash the active inputs.
        if cmds.getAttr(node + '.uvTilingMode') or cmds.getAttr(node + '.useFrameExtension'):
            raise ValueError('MAYA_TEXTURE_SEQUENCE_OR_UDIM_HOLD')
        path = Path(cmds.getAttr(node + '.fileTextureName') or '')
        if not path.is_absolute():
            raise ValueError('MAYA_TEXTURE_REQUIRES_ABSOLUTE_PATH')
        result[node] = file_hash(path)
    return result


def save(path):
    cmds.file(rename=str(path))
    cmds.file(save=True, force=True, type='mayaAscii')


version = cmds.about(version=True) + ' (' + cmds.about(cutIdentifier=True) + ')'
suffix = '.ma'

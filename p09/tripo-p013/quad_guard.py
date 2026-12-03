"""Verify Smart Quads V1 edge incidence in the disposable After Import worker."""
from collections import defaultdict

import MeshScout_Quads as quads


def edge_incidence(mesh):
    edges = defaultdict(list)
    it = quads.om.MItMeshEdge(mesh.getPath())
    while not it.isDone():
        key = quads._edge(it.vertexId(0), it.vertexId(1))
        edges[key].append(it.numConnectedFaces())
        it.next()
    return {key: tuple(sorted(uses)) for key, uses in edges.items()}


def changed_incidence(source, target):
    """Quad recovery may only remove an ordinary two-face diagonal."""
    return {key for key, uses in target.items() if source.get(key) != uses} | {
        key for key, uses in source.items() if key not in target and uses != (2,)}


def verified_surface(transform, source, rows, original_edges):
    for _ in range(4):
        target, rows = quads._build_surface(transform, source, rows)
        changed = changed_incidence(original_edges, edge_incidence(target))
        if not changed:
            return target, rows
        affected = {vertex for edge in changed for vertex in edge}
        retained = []
        for face, owners in rows:
            if len(owners) == 2 and affected.intersection(face):
                retained.extend((source.faces[owner], (owner,)) for owner in owners)
            else:
                retained.append((face, owners))
        if len(retained) == len(rows):
            break
        quads.cmds.delete(target.fullPathName())
        rows = retained
    raise ValueError('QUADS_EDGE_INCIDENCE_CHANGED')


def build_verified_copies(shapes, edges):
    """Build V1 copies with one extra guard, before the worker saves anything."""
    cmds = quads.cmds
    result = {}
    for shape in shapes:
        source = quads._Source(shape)
        pairs, _, _ = quads._choose(source, 30, True, True)
        parent = shape.rsplit('|', 1)[0]
        label = parent.rsplit('|', 1)[-1].rsplit(':', 1)[-1] + '_Quads'
        transform = cmds.ls(cmds.createNode('transform', name=':' + label), long=True)[0]
        cmds.xform(transform, worldSpace=True, matrix=list(source.path.inclusiveMatrix()))
        for pivot in ('rotatePivot', 'scalePivot'):
            value = cmds.xform(parent, query=True, worldSpace=True, **{pivot: True})
            cmds.xform(transform, worldSpace=True, preserve=True, **{pivot: value})
        target, rows = verified_surface(transform, source, quads._plan(source, pairs), edges[shape])
        quads._transfer(source, target, rows)
        quads._check_edges(source, target, rows)
        result[shape] = {'shape': target.fullPathName(), 'quads': sum(len(face) == 4 for face, _ in rows),
                         'triangles': sum(len(face) == 3 for face, _ in rows)}
    for shape in shapes:
        cmds.setAttr(shape + '.visibility', False)
    return result

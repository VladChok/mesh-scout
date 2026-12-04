"""Native edge incidence for Maya quad-copy verification."""
from collections import defaultdict

from maya.api import OpenMaya as om


def edge_incidence(mesh):
    edges = defaultdict(list)
    it = om.MItMeshEdge(mesh.getPath())
    while not it.isDone():
        key = tuple(sorted((it.vertexId(0), it.vertexId(1))))
        edges[key].append(it.numConnectedFaces())
        it.next()
    return {key: tuple(sorted(uses)) for key, uses in edges.items()}


def changed_incidence(source, target):
    """Quad recovery may remove only an ordinary two-face diagonal."""
    return {key for key, uses in target.items() if source.get(key) != uses} | {
        key for key, uses in source.items() if key not in target and uses != (2,)}

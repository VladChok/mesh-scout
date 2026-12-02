"""Independent normal policies for the manual Maya V2 copy."""

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
import math


class NormalPolicy(StrEnum):
    STRICT = 'Strict Preserve'
    LOCK = 'Lock & Preserve'
    EDITABLE = 'Editable Smooth'


DESCRIPTIONS = {
    NormalPolicy.STRICT: 'Сохраняет исходные направления и блокировки нормалей.',
    NormalPolicy.LOCK: 'Фиксирует направления нормалей на копии, в том числе при редактировании.',
    NormalPolicy.EDITABLE: 'Maya пересчитывает незаблокированные нормали. Шейдинг может измениться.',
}

NORMAL_TOLERANCE = 1e-5


@dataclass(frozen=True)
class NormalChange:
    corners: int
    different: int
    max_degrees: float
    rms_degrees: float
    newly_locked: int
    newly_unlocked: int


def compare(source, target):
    """Compare equally ordered face corners, not Maya's normal slot indices."""
    if len(source) != len(target):
        raise ValueError('Изменилось число угловых нормалей.')
    angles = []
    different = newly_locked = newly_unlocked = 0
    for (before, locked_before), (after, locked_after) in zip(source, target):
        a, b, c = before
        x, y, z = after
        if not all(math.isfinite(value) for value in (*before, *after)) or not (
                math.hypot(*before) and math.hypot(*after)):
            raise ValueError('Обнаружена нулевая или недопустимая нормаль.')
        cross = math.hypot(b * z - c * y, c * x - a * z, a * y - b * x)
        angles.append(math.degrees(math.atan2(cross, a * x + b * y + c * z)))
        different += math.dist(before, after) > NORMAL_TOLERANCE
        newly_locked += bool(locked_after and not locked_before)
        newly_unlocked += bool(locked_before and not locked_after)
    rms = math.sqrt(math.fsum(angle * angle for angle in angles) / len(angles)) if angles else 0.0
    return NormalChange(len(angles), different, max(angles, default=0.0), rms, newly_locked, newly_unlocked)


def check_policy(policy, change, locked_count):
    if policy != NormalPolicy.EDITABLE and change.different:
        raise ValueError('Изменились направления угловых нормалей.')
    if policy == NormalPolicy.STRICT and (change.newly_locked or change.newly_unlocked):
        raise ValueError('Strict Preserve: изменились блокировки угловых нормалей.')
    if policy == NormalPolicy.LOCK and locked_count != change.corners:
        raise ValueError('Lock & Preserve: Maya не зафиксировала все направления.')
    if policy == NormalPolicy.EDITABLE and locked_count:
        raise ValueError('Editable Smooth: на копии остались заблокированные нормали.')


def source_normals(source, corners):
    ids = [source.normal_ids[face][corner] for refs in corners for face, corner in refs]
    return [(tuple(source.normals[index]), source.locked[index]) for index in ids]


def read_normals(mesh):
    return [(tuple(mesh.normals[n]), mesh.locked[n]) for row in mesh.normal_ids for n in row]


def transfer_attributes(source, target, rows, corners):
    """Copy non-normal data before Maya computes or locks the new normals."""
    from maya import cmds
    from maya.api import OpenMaya as om

    original_shape = source.fn.fullPathName()
    shape = target.fullPathName()
    target.syncObject()
    initial = target.getUVSetNames()
    if initial and source.uv and initial[0] not in source.uv:
        cmds.polyUVSet(shape, rename=True, uvSet=initial[0], newUVSet=next(iter(source.uv)))
        target.syncObject()
    for name, table in source.uv.items():
        if name not in target.getUVSetNames():
            target.createUVSet(name)
        target.setUVs(*source.fn.getUVs(name), name)
        mapped = [[table[face][corner] for face, corner in refs] if table[refs[0][0]] else []
                  for refs in corners]
        target.assignUVs([len(row) for row in mapped], [i for row in mapped for i in row], name)
    if source.uv:
        target.setCurrentUVSetName(source.fn.currentUVSetName())
    for name, table in source.colors.items():
        representation = source.fn.getColorRepresentation(name)
        target.createColorSet(name, source.fn.isColorClamped(name), representation)
        target.setColors(source.fn.getColors(name), name, representation)
        target.assignColors([table[f][c] for refs in corners for f, c in refs], name)
    if source.colors:
        target.setCurrentColorSetName(source.fn.currentColorSetName())
        cmds.setAttr(shape + '.displayColors', cmds.getAttr(original_shape + '.displayColors'))

    groups = defaultdict(list)
    for i, (_, owners) in enumerate(rows):
        groups[source.shader_ids[owners[0]]].append(i)
    for slot, faces in groups.items():
        if slot >= 0:
            sg = om.MFnDependencyNode(source.shaders[slot]).name()
            members = shape if len(faces) == len(rows) else [f'{shape}.f[{i}]' for i in faces]
            cmds.sets(members, edit=True, forceElement=sg)

    smooth = [source.edges[tuple(sorted(target.getEdgeVertices(i)))][0] for i in range(target.numEdges)]
    target.setEdgeSmoothings(list(range(target.numEdges)), smooth)
    target.cleanupEdgeSmoothing()
    cmds.setAttr(shape + '.vertexNormalMethod', cmds.getAttr(original_shape + '.vertexNormalMethod'))
    target.updateSurface()


def preserve_locked(target, rows, expected):
    from maya.api import OpenMaya as om

    addresses = [(face, vertex) for face, (loop, _) in enumerate(rows) for vertex in loop]
    if len(addresses) != len(expected):
        raise ValueError('Lock & Preserve: Maya изменила число угловых нормалей.')
    by_vertex = defaultdict(list)
    for (face, vertex), (direction, _) in zip(addresses, expected):
        by_vertex[vertex].append((face, direction))
    shared, split = {}, []
    for vertex, corners in by_vertex.items():
        first = corners[0][1]
        if all(math.dist(direction, first) <= NORMAL_TOLERANCE for _, direction in corners):
            shared[vertex] = om.MVector(*first)
        else:
            split.extend((face, vertex, om.MVector(*direction)) for face, direction in corners)
    if split:
        target.setFaceVertexNormals([direction for _, _, direction in split],
                                    [face for face, _, _ in split], [vertex for _, vertex, _ in split])
    if shared:
        target.setVertexNormals(list(shared.values()), list(shared))
    target.updateSurface()

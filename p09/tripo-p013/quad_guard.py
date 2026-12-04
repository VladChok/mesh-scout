"""Verify Smart Quads V1 edge incidence in the disposable After Import worker."""
import MeshScout_Quads as quads
from v2_lab.mesh_incidence import changed_incidence, edge_incidence
from v2_lab.quad_pairing import candidate_table, clear_choices


def keep_clear_pairs(source, proposed):
    eligible = {key: faces for key, (smooth, faces) in source.edges.items()
                if source.joinable(key, smooth, faces, True)}
    loops = quads._exportable_pairs(source, eligible)
    clear = clear_choices(candidate_table(source, eligible, loops)[0])
    result = {}
    for row in proposed.values():
        if row is None:
            continue
        _, (a, b) = row
        diagonal = tuple(sorted(set(source.faces[a]).intersection(source.faces[b])))
        if diagonal in clear:
            result.update({a: row, b: None})
    return result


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
        pairs, mode, _ = quads._choose(source, 30, True, True)
        if pairs and mode == 'estimated':
            pairs = keep_clear_pairs(source, pairs)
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

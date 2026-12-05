"""Bind a new receiver receipt to the exact Maya nodes it created."""
import hashlib
import json
from pathlib import Path
import re

from maya import cmds
from maya.api import OpenMaya as om

# The live panel runs in the Receiver's Maya session. Use its snapshot format
# without putting the worker's bundled modules ahead of the installed Receiver.
from mesh_scout_clean_maya import _fn, mesh_snapshot

JOB_ID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z')
UUID = re.compile(r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\Z')


def snapshot_hash(mesh):
    return hashlib.sha256(json.dumps(mesh_snapshot(mesh), sort_keys=True, allow_nan=False).encode()).hexdigest()


def shading_proof(meshes):
    assignments = {}
    groups = set()
    for shape in meshes:
        fn = _fn(shape)
        nodes, indices = fn.getConnectedShaders(0)
        names = [om.MFnDependencyNode(node).name() for node in nodes]
        assignments[shape] = [names[index] if index >= 0 else None for index in indices]
        groups.update(names)
    stack = [node for group in groups for plug in ('surfaceShader', 'displacementShader', 'volumeShader')
             for node in cmds.listConnections(f'{group}.{plug}', source=True, destination=False) or []]
    textures = {}
    visited = set()
    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        if cmds.nodeType(node) != 'file':
            stack.extend(cmds.listConnections(node, source=True, destination=False) or [])
            continue
        path = Path(cmds.getAttr(node + '.fileTextureName') or '')
        if (not path.is_absolute() or cmds.getAttr(node + '.uvTilingMode') or
                cmds.getAttr(node + '.useFrameExtension')):
            raise ValueError('SHADING_TEXTURE_PROFILE_HOLD')
        with path.open('rb') as stream:
            textures[node] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'assignments': assignments, 'textures': textures}


def read_receipt(path):
    if (not JOB_ID.fullmatch(path.parent.name) or path.resolve() != path.absolute()
            or path.stat().st_size > 1024 * 1024):
        raise ValueError('RECEIPT_PATH_OR_SIZE_HOLD')
    receipt = json.loads(path.read_bytes())
    if not isinstance(receipt, dict):
        raise ValueError('RECEIPT_FORMAT_HOLD')
    return receipt


def select_asset(job_id, receipt, *, include_shapes=False):
    journal = receipt['transaction_journal']
    namespace = 'MS_' + job_id.replace('-', '')
    digest = receipt['payload_sha256']
    clean = receipt.get('clean_delivered') is True
    proof = receipt.get('clean_maya_receipt' if clean else 'raw_maya_receipt') or {}
    if (receipt.get('status') != 'done' or receipt.get('job_id') != job_id or
            journal.get('job_id') != job_id or journal.get('namespace') != namespace or
            receipt.get('maya_namespace') != namespace or not re.fullmatch('[0-9a-f]{64}', digest) or
            proof.get('source_glb_sha256') != digest or (not clean and receipt.get('raw_delivered') is not True)):
        raise ValueError('RECEIPT_ASSET_PROOF_HOLD')
    owned = set(journal['owned']) - set(journal.get('deleted_uuids', ()))
    if not owned or len(owned) > 1000 or not all(UUID.fullmatch(uid) for uid in owned):
        raise ValueError('RECEIPT_OWNERSHIP_HOLD')
    nodes = set()
    for uid in owned:
        matches = cmds.ls(uid, long=True) or []
        if len(matches) != 1:
            raise ValueError('SOURCE_NODE_MISSING_OR_AMBIGUOUS')
        nodes.add(matches[0])
    meshes = sorted(node for node in nodes if cmds.nodeType(node) == 'mesh' and
                    not cmds.getAttr(node + '.intermediateObject'))
    parents = {mesh.rsplit('|', 1)[0] for mesh in meshes}
    for shape in meshes:
        if cmds.referenceQuery(shape, isNodeReferenced=True) or not (cmds.getAttr(shape + '.visibility')):
            raise ValueError('SOURCE_REFERENCED_OR_HIDDEN')
    roots = set()
    for parent in parents:
        while parent.count('|') > 1 and parent.rsplit('|', 1)[0] in nodes:
            parent = parent.rsplit('|', 1)[0]
        descendant = set(cmds.listRelatives(parent, allDescendents=True, fullPath=True) or [])
        if parent.count('|') != 1 or parent not in nodes or not descendant.issubset(nodes):
            raise ValueError('SOURCE_HIERARCHY_CHANGED')
        if any(cmds.nodeType(node) not in ('mesh', 'transform') for node in descendant):
            raise ValueError('SOURCE_HIERARCHY_HOLD')
        roots.add(parent)
    if (not meshes or len(meshes) != receipt['meshes'] or
            sum(cmds.polyEvaluate(mesh, vertex=True) for mesh in meshes) != receipt['vertices']):
        raise ValueError('SOURCE_TOPOLOGY_CHANGED')
    hashes = {name: snapshot_hash(name) for name in meshes}
    if clean and hashes != {
            row['name']: row['face_corner_data_sha256'] for row in proof['meshes']}:
        # Receiver's legacy hash serializes exactly the same mesh snapshot.
        raise ValueError('SOURCE_CORNER_DATA_CHANGED')
    result = sorted(roots), sorted(hashes.values()), shading_proof(meshes)
    return (*result, meshes) if include_shapes else result


def stage(receipt_path, job_dir, tolerance, quads, *, viewport=False, expected=None):
    receipt = read_receipt(receipt_path)
    job_id = receipt_path.parent.name
    if expected is not None and receipt != expected:
        raise ValueError('RECEIPT_CHANGED_HOLD')
    roots, hashes, shading = select_asset(job_id, receipt)
    job_dir.mkdir(parents=True)
    scene = job_dir / 'source.mb'
    previous = om.MGlobal.getActiveSelectionList()
    try:
        selected = om.MSelectionList()
        for root in roots:
            selected.add(root)
        om.MGlobal.setActiveSelectionList(selected)
        cmds.file(str(scene), exportSelected=True, type='mayaBinary', preserveReferences=False)
    finally:
        om.MGlobal.setActiveSelectionList(previous)
    with scene.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    (job_dir / 'request.json').write_text(json.dumps({'job': job_id, 'source_sha256': digest,
                                                       'meshes': hashes, 'shading': shading,
                                                       'tolerance': tolerance, 'quads': quads, 'viewport': viewport}),
                                           encoding='utf-8')

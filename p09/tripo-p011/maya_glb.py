"""Native Maya scene construction for validated static GLB core data."""
import math

from compare import glb_document, read_profile
from p05.geometry_input import _active_nodes


def _material(cmds, doc, binary, folder, index):
    if index is None:
        return 'initialShadingGroup'
    material = doc['materials'][index]
    if (material.get('extensions') or material.get('alphaMode', 'OPAQUE') != 'OPAQUE' or
            any(key in material for key in ('normalTexture', 'occlusionTexture', 'emissiveTexture', 'emissiveFactor'))):
        raise ValueError('Maya RAW HOLD · материал вне статического профиля BaseColor')
    params = material.get('pbrMetallicRoughness', {})
    if 'metallicRoughnessTexture' in params:
        raise ValueError('Maya RAW HOLD · карта metallic/roughness вне нативного профиля')
    shader = cmds.shadingNode('standardSurface', asShader=True, name=f'MeshScout_material{index + 1}')
    group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f'{shader}SG')
    cmds.connectAttr(shader + '.outColor', group + '.surfaceShader')
    cmds.setAttr(shader + '.metalness', params.get('metallicFactor', 1))
    cmds.setAttr(shader + '.specularRoughness', params.get('roughnessFactor', 1))
    rgb = params.get('baseColorFactor', [1, 1, 1, 1])[:3]
    cmds.setAttr(shader + '.baseColor', *rgb, type='double3')
    sampler = params.get('baseColorTexture')
    if sampler:
        if sampler.get('texCoord', 0) or sampler.get('extensions'):
            raise ValueError('Maya RAW HOLD · неподдерживаемая привязка текстуры')
        image = doc['images'][doc['textures'][sampler['index']]['source']]
        view = doc['bufferViews'][image['bufferView']]
        start = view.get('byteOffset', 0)
        payload = binary[start:start + view['byteLength']]
        suffix = {'image/png': '.png', 'image/jpeg': '.jpg'}.get(image['mimeType'])
        if not suffix or len(payload) != view['byteLength'] or not payload:
            raise ValueError('Maya RAW HOLD · некорректная вложенная текстура')
        file = folder / f'baseColor-{index + 1}{suffix}'
        file.write_bytes(payload)
        texture = cmds.shadingNode('file', asTexture=True, name=f'MeshScout_BaseColor{index + 1}')
        place = cmds.shadingNode('place2dTexture', asUtility=True, name=f'MeshScout_UV{index + 1}')
        cmds.connectAttr(place + '.outUV', texture + '.uvCoord')
        cmds.connectAttr(place + '.outUvFilterSize', texture + '.uvFilterSize')
        cmds.setAttr(texture + '.fileTextureName', str(file), type='string')
        cmds.setAttr(texture + '.colorSpace', 'sRGB', type='string')
        color = texture + '.outColor'
        if list(rgb) != [1, 1, 1]:
            tint = cmds.shadingNode('multiplyDivide', asUtility=True, name=f'MeshScout_ColorFactor{index + 1}')
            cmds.connectAttr(color, tint + '.input1')
            cmds.setAttr(tint + '.input2', *rgb, type='double3')
            color = tint + '.output'
        cmds.connectAttr(color, shader + '.baseColor')
    return group


def assemble(source, folder):
    import maya.api.OpenMaya as om
    import maya.cmds as cmds

    raw = source.read_bytes()
    doc, binary = glb_document(raw)
    parts = read_profile(raw, doc, binary)
    materials, anchors = {}, {}
    matrices = {i: m for i, _node, m in _active_nodes(doc, lambda: None)}
    for serial, part in enumerate(parts, 1):
        node_id = part['node_index']
        source_mesh = doc['meshes'][part['mesh_index']]['primitives'][part['primitive_index']]
        if set(source_mesh['attributes']) - {'POSITION', 'NORMAL', 'TEXCOORD_0'}:
            raise ValueError('Maya RAW HOLD · цвет или тангенты вершин требуют отдельной поддержки')
        basis = matrices[node_id]
        rows = list(zip(*[list(row[:3]) for row in basis]))
        scene_matrix = [v for row in rows for v in (*row, 0)] + [basis[k][3] * 100 for k in range(3)] + [1]
        if node_id not in anchors:
            anchors[node_id] = cmds.createNode('transform', name=f'MeshScout_Part_{node_id:03d}')
            cmds.xform(anchors[node_id], matrix=scene_matrix, worldSpace=True)
        anchor = anchors[node_id]
        matrix = om.MMatrix(scene_matrix)
        local = matrix.inverse()
        points = [om.MPoint(*(dimension * 100 for dimension in point)) * local for point in part['positions']]
        faces = part['triangles']
        indices = [v for face in faces for v in face]
        mesh = om.MFnMesh()
        shape = mesh.create(points, [3] * len(faces), indices, parent=om.MSelectionList().add(anchor).getDependNode(0))
        name = cmds.rename(om.MFnDagNode(shape).fullPathName(), f'MeshScout_Shape_{serial:03d}')
        if part['uvs']:
            xyz = part['uvs']
            mesh.setUVs([p[0] for p in xyz], [1.0 - p[1] for p in xyz], 'map1')
            mesh.assignUVs([3] * len(faces), indices, 'map1')
        if part['normals']:
            normals = []
            for normal in part['normals']:
                local_normal = tuple(sum(value * column for value, column in zip(normal, row)) for row in rows)
                length = math.sqrt(sum(value * value for value in local_normal))
                normals.append(om.MVector(*(value / length for value in local_normal)))
            face_ids = [i for i in range(len(faces)) for _ in range(3)]
            mesh.lockFaceVertexNormals(face_ids, indices)
            mesh.setFaceVertexNormals([normals[i] for i in indices], face_ids, indices, om.MSpace.kObject)
            values = mesh.getNormals(om.MSpace.kObject)
            _, normal_ids = mesh.getNormalIds()
            if len(normal_ids) != len(indices) or any(sum(a * b for a, b in zip(values[idx], normals[vertex])) < .99999
                                                     for idx, vertex in zip(normal_ids, indices)):
                raise ValueError('Maya RAW HOLD · нормали не прошли нативное чтение')
        material = part['material']
        if material not in materials:
            materials[material] = _material(cmds, doc, binary, folder, material)
        cmds.sets(name, edit=True, forceElement=materials[material])
        expected = [p for face in faces for p in face]
        if list(mesh.getVertices()[1]) != expected or mesh.numVertices != len(points):
            raise ValueError('Maya RAW HOLD · индексы не прошли нативное чтение')
    return 'Maya · прямой статический GLB · BaseColor / UV / нормали'

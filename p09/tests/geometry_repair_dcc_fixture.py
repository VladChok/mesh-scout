"""Create owned static, textured DCC inputs using the shared UV-seam cube."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_geometry_repair import uv_cube


PARTS = ('Torso', 'Head', 'LeftArm', 'RightArm', 'LeftLeg', 'RightLeg', 'Accessory')
CENTERS = ((0, 0, 4), (0, 0, 6), (-2, 0, 4), (2, 0, 4), (-1, 0, 2), (1, 0, 2), (0, 0, 8))


def blender(out, texture):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    image = bpy.data.images.load(str(texture))
    image.pack()
    for i, (name, center) in enumerate(zip(PARTS, CENTERS)):
        points, faces, uvs = uv_cube()
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        layer = mesh.uv_layers.new(name='FixtureUV')
        for dest, uv in zip(layer.data, [uv for face in uvs for uv in face]):
            dest.uv = uv
        material_name = 'FixtureMaterial' + str(i % 2)
        material = bpy.data.materials.new(material_name) if i < 2 else bpy.data.materials[material_name]
        if i < 2:
            material.use_nodes = True
            sampler = material.node_tree.nodes.new('ShaderNodeTexImage')
            sampler.image = image
            material.node_tree.links.new(sampler.outputs['Color'], material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        obj.location = center
        bpy.context.scene.collection.objects.link(obj)
        if not i:
            obj.scale.x = -1
    bpy.ops.wm.save_as_mainfile(filepath=str(out))


def maya(out, texture):
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.api.OpenMaya as om
    import maya.cmds as cmds

    groups = []
    for i in range(2):
        shader = cmds.shadingNode('standardSurface', asShader=True, name=f'FixtureShader{i}')
        group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f'FixtureSG{i}')
        sampler = cmds.shadingNode('file', asTexture=True, name=f'FixtureTexture{i}')
        cmds.setAttr(sampler + '.fileTextureName', str(texture), type='string')
        cmds.connectAttr(sampler + '.outColor', shader + '.baseColor')
        cmds.connectAttr(shader + '.outColor', group + '.surfaceShader')
        groups.append(group)
    for i, (name, (x, y, z)) in enumerate(zip(PARTS, CENTERS)):
        points, faces, uvs = uv_cube()
        transform = cmds.createNode('transform', name=name)
        parent = om.MSelectionList().add(transform).getDependNode(0)
        fn = om.MFnMesh()
        shape = fn.create([om.MPoint(*point) for point in points], [3] * len(faces),
                          [v for face in faces for v in face], parent=parent)
        pairs = [uv for face in uvs for uv in face]
        fn.setUVs([u for u, v in pairs], [v for u, v in pairs], 'map1')
        fn.assignUVs([3] * len(faces), list(range(len(pairs))), 'map1')
        cmds.sets(om.MFnDagNode(shape).fullPathName(), edit=True, forceElement=groups[i % 2])
        cmds.setAttr(transform + '.translate', x, z, -y)
        cmds.xform(transform, objectSpace=True, pivots=(0, 0.25, 0))
        if not i:
            cmds.setAttr(transform + '.scaleX', -1)
    cmds.file(rename=str(out))
    cmds.file(save=True, force=True, type='mayaAscii')
    maya.standalone.uninitialize()


if __name__ == '__main__':
    dcc, output, image = sys.argv[sys.argv.index('--') + 1:]
    {'maya': maya, 'blender': blender}[dcc](Path(output).resolve(), Path(image).resolve(strict=True))

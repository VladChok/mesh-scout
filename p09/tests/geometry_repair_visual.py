"""Render trusted QA scenes in their DCC and read back wire edges for comparison."""
import json
from pathlib import Path
import shutil
import sys


def maya(source, output):
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.api.OpenMaya as om
    import maya.cmds as cmds

    cmds.file(str(source), open=True, force=True, executeScriptNodes=False, loadReferenceDepth='none')
    cmds.workspace(str(output.parent), openWorkspace=True)
    camera, shape = cmds.camera(name='QA_RepairCamera', orthographic=True, orthographicWidth=12)
    target = cmds.spaceLocator(name='QA_RepairTarget')[0]
    cmds.xform(camera, translation=(12, 11, 22))
    cmds.xform(target, translation=(0, 5, 0))
    cmds.delete(cmds.aimConstraint(target, camera, aimVector=(0, 0, -1), upVector=(0, 1, 0)))
    cmds.setAttr(shape + '.farClipPlane', 250)
    cmds.setAttr('defaultRenderGlobals.imageFormat', 32)
    path = Path(cmds.ogsRender(camera=camera, currentFrame=True, noRenderView=True, width=800, height=650))
    shutil.move(path, output.with_suffix('.png'))
    wire = []
    for name in cmds.ls(dag=True, type='mesh', long=True):
        dag = om.MSelectionList().add(name).getDagPath(0)
        iterator = om.MItMeshEdge(dag)
        while not iterator.isDone():
            points = [list(iterator.point(i, om.MSpace.kWorld))[:3] for i in range(2)]
            wire.append({'points': [(x, -z, y) for x, y, z in points], 'boundary': iterator.onBoundary()})
            iterator.next()
    maya.standalone.uninitialize()
    return wire


def blender(source, output):
    import bpy
    from mathutils import Vector

    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    camera = bpy.data.objects.new('QA_RepairCamera', bpy.data.cameras.new('QA_RepairCamera'))
    scene.collection.objects.link(camera)
    camera.location = (12, -22, 11)
    camera.rotation_euler = (Vector((0, 0, 5)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 12
    scene.camera = camera
    scene.render.resolution_x = 800
    scene.render.resolution_y = 650
    scene.render.resolution_percentage = 100
    scene.display.shading.color_type = 'TEXTURE'
    scene.display.shading.show_cavity = True
    for material in bpy.data.materials:
        if material.node_tree:
            sampler = next((n for n in material.node_tree.nodes if n.type == 'TEX_IMAGE'), None)
            if sampler:
                material.node_tree.nodes.active = sampler
    scene.render.filepath = str(output.with_suffix('.png'))
    bpy.ops.render.render(write_still=True)
    from collections import Counter

    wire = []
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        counts = Counter(e for face in obj.data.polygons for e in face.edge_keys)
        for edge in obj.data.edges:
            wire.append({'points': [list(obj.matrix_world @ obj.data.vertices[i].co) for i in edge.vertices],
                         'boundary': counts[edge.key] == 1})
    return wire


if __name__ == '__main__':
    runtime, source_file, target = sys.argv[sys.argv.index('--') + 1:]
    target = Path(target).resolve()
    rows = {'maya': maya, 'blender': blender}[runtime](Path(source_file).resolve(strict=True), target)
    target.with_suffix('.json').write_text(json.dumps(rows), encoding='utf-8')

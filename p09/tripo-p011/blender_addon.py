"""Blender entry point copied into the P01.1 add-on archive."""
bl_info = {'name': 'Mesh Scout Production', 'author': 'Mesh Scout Contributors', 'version': (0, 11, 1),
           'blender': (4, 5, 0), 'location': '3D View > Sidebar > Mesh Scout', 'category': 'Import-Export'}

from pathlib import Path
import runpy
import subprocess

import bpy


class MESHSCOUT_OT_production_workbench(bpy.types.Operator):
    bl_idname = 'meshscout.production_workbench'
    bl_label = 'RAW / CLEAN / REPAIR'

    def execute(self, _context):
        try:
            action = Path(__file__).resolve().parent / 'kit/p09/tripo-p011/launch.py'
            runpy.run_path(str(action))['launch']('blender', bpy.app.binary_path)
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


class VIEW3D_PT_mesh_scout_production(bpy.types.Panel):
    bl_label = 'Mesh Scout · Production'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Mesh Scout'

    def draw(self, _context):
        self.layout.operator(MESHSCOUT_OT_production_workbench.bl_idname, icon='MESH_DATA')


CLASSES = (MESHSCOUT_OT_production_workbench, VIEW3D_PT_mesh_scout_production)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

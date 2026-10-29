import bpy
bpy.context.preferences.view.show_splash = False
import json
import sys
import shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
import importlib
pair = json.loads((ROOT / 'qa-work/qa-pair.json').read_text())
repo_dir = ROOT / 'qa-work/blender-extension-qa'
repo_dir.mkdir(exist_ok=True)
bpy.ops.preferences.extension_repo_add(name='MeshScoutQA', type='LOCAL', use_custom_directory=True, custom_directory=str(repo_dir))
repo = next(r for r in bpy.context.preferences.extensions.repos if r.name == 'MeshScoutQA')
installed = bpy.ops.extensions.package_install_files(filepath=str(ROOT / 'mesh_scout_blender_bridge_addon.zip'), repo=repo.module, enable_on_install=True)
addon = importlib.import_module('bl_ext.' + repo.module + '.mesh_scout_bridge')
default_off = addon.RECEIVER is None
if __import__('os').environ.get('MESH_SCOUT_QA_PORT'):
    production_receiver=addon.Receiver
    def qa_receiver(origin,token,**kwargs):
        return production_receiver(origin,token,port=int(__import__('os').environ['MESH_SCOUT_QA_PORT']),**kwargs)
    addon.Receiver=qa_receiver
bpy.context.scene.mesh_scout_bridge.extension_id = pair['origin'].split('//')[1]
old_clipboard = bpy.context.window_manager.clipboard
paired = bpy.ops.mesh_scout.pair_extension()
pair = json.loads(addon._credentials().read_text())
(ROOT / 'qa-work/qa-pair.json').write_text(json.dumps(pair))
bpy.context.window_manager.clipboard = old_clipboard
started = bpy.ops.mesh_scout.direct_bridge()
handler = addon.RECEIVER.server.RequestHandlerClass
original_dispatch = handler.do_POST
def diagnose_request(self):
    with (ROOT/'qa-work/receiver-diagnostic.jsonl').open('a') as f:
        f.write(json.dumps(dict(origin=self.headers.get('Origin'),host=self.headers.get('Host'),
             origin_matches=self.headers.get('Origin')==addon.RECEIVER.origin,
             token_matches=self.headers.get('Authorization')=='Bearer '+addon.RECEIVER.token))+'\n')
    return original_dispatch(self)
handler.do_POST = diagnose_request
evidence = ROOT / 'qa-output'
evidence.mkdir(exist_ok=True)
(evidence / 'addon-install.json').write_text(json.dumps(dict(install=list(installed), pair=list(paired), start=list(started), default_off=default_off, version='0.6.0')))
real_import = addon.import_model
transfer_count = 0


def import_with_artifact(api, model, **kwargs):
    global transfer_count
    transfer_count += 1
    payload = model if model.suffix == '.glb' else model.parent.parent / 'payload.zip'
    shutil.copyfile(payload, evidence / ('transfer-%02d' % transfer_count + payload.suffix))
    return real_import(api, model, **kwargs)


addon.import_model = import_with_artifact
initial = [o.name for o in bpy.data.objects]
snapshot_started = False
(ROOT / 'qa-work/blender-ready').write_text('ready')


def record():
    global snapshot_started
    action = ROOT / 'qa-work/qa-action'
    if action.exists():
        command = action.read_text().strip()
        action.unlink()
        if command == 'stop' and addon.RECEIVER:
            bpy.ops.mesh_scout.direct_bridge()
            (ROOT / 'qa-work/bridge-stopped').write_text('stopped')
        elif command == 'fbx':
            before=set(bpy.data.objects)
            fbx=Path(__import__('os').environ['MESH_SCOUT_TEST_FBX'])
            bpy.ops.import_scene.fbx(filepath=str(fbx),use_image_search=False)
            added=set(bpy.data.objects)-before
            meshes=[o for o in added if o.type=='MESH']
            (evidence/'SID-FBX-GUI.json').write_text(json.dumps(dict(meshes=len(meshes),vertices=sum(len(o.data.vertices) for o in meshes),uv_layers=sum(len(o.data.uv_layers) for o in meshes),initial_preserved=all(n in bpy.data.objects for n in initial),source=str(fbx))))
        elif command == 'screenshots':
            set_view()
        elif command == 'save-proof':
            bpy.ops.wm.save_as_mainfile(filepath=str(evidence/'P06_GUI_VERIFIED.blend'))
        elif command == 'verify-remove':
            last=set(addon.LAST_COLLECTION.objects)
            other=set(bpy.data.objects)-last
            bpy.ops.mesh_scout.remove_direct()
            (evidence/'remove-last.json').write_text(json.dumps(dict(unrelated_preserved=other.issubset(set(bpy.data.objects)),removed_count=len(last))))
        elif command == 'exit':
            if addon.RECEIVER:bpy.ops.mesh_scout.direct_bridge()
            bpy.ops.wm.quit_blender()
            return None
        elif command == 'restart':
            addon.unregister()
            addon.register()
            off = addon.RECEIVER is None
            bpy.ops.mesh_scout.direct_bridge()
            (evidence / 'addon-lifecycle.json').write_text(json.dumps(dict(default_off_after_enable=off, restarted=addon.RECEIVER is not None)))
    if addon.RECEIVER is None:
        return 0.5
    data = dict(version=bpy.app.version_string, initial_objects=initial,
                preserved=all(n in bpy.data.objects for n in initial),
                objects=[dict(name=o.name, type=o.type, parent=o.parent.name if o.parent else None, matrix=[list(r) for r in o.matrix_world],
                              uv=len(o.data.uv_layers) if o.type == 'MESH' else 0) for o in bpy.data.objects],
                materials=[dict(name=m.name, images=[dict(name=n.image.name, colorspace=n.image.colorspace_settings.name, packed=bool(n.image.packed_file), size=list(n.image.size))
                          for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image],
                          links=[dict(from_type=l.from_node.type, to_type=l.to_node.type, socket=l.to_socket.name) for l in m.node_tree.links]) for m in bpy.data.materials if m.use_nodes],
                jobs=addon.RECEIVER.jobs, blend_path=bpy.data.filepath)
    (evidence / 'blender-live-validation.json').write_text(json.dumps(data, indent=2))
    if not snapshot_started and sum(j['status'] == 'done' for j in addon.RECEIVER.jobs.values()) >= 9:
        snapshot_started = True
        bpy.app.timers.register(set_view, first_interval=1.0)
    return 1.0


def set_view():
    collection = next((c for c in reversed(list(bpy.data.collections)) if c.name.startswith('Mesh Scout /') and any(o.type=='MESH' and any(m and m.use_nodes and any(n.type=='TEX_IMAGE' and n.image for n in m.node_tree.nodes) for m in o.data.materials) for o in c.objects)), None)
    if not collection:
        return None
    bpy.ops.object.select_all(action='DESELECT')
    for obj in bpy.context.scene.objects:
        obj.hide_set(obj.name not in collection.objects)
    obj = next(o for o in collection.objects if o.type=='MESH')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.shading.type = 'MATERIAL'
            area.spaces.active.region_3d.view_distance = 4.0
            area.spaces.active.region_3d.view_location = obj.matrix_world.translation
    bpy.app.timers.register(view_screenshot, first_interval=15.0)


def view_screenshot():
    bpy.ops.screen.screenshot(filepath=str(evidence / 'D-blender-viewport.png'))
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.ui_type = 'ShaderNodeTree'
            area.spaces.active.shader_type = 'OBJECT'
            break
    bpy.app.timers.register(fit_nodes, first_interval=2.0)


def fit_nodes():
    for area in bpy.context.screen.areas:
        if area.type == 'NODE_EDITOR':
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with bpy.context.temp_override(window=bpy.context.window, area=area, region=region):
                try:
                    bpy.ops.node.view_all()
                except RuntimeError:
                    pass
    bpy.app.timers.register(shader_screenshot, first_interval=2.0)


def shader_screenshot():
    bpy.ops.screen.screenshot(filepath=str(evidence / 'D-blender-material.png'))
    for area in bpy.context.screen.areas:
        if area.type=='NODE_EDITOR':
            area.ui_type='UV'
            obj=bpy.context.view_layer.objects.active
            candidates=[n.image for m in obj.data.materials if m and m.use_nodes for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image] if obj and obj.type=='MESH' else []
            if candidates:area.spaces.active.image=next((i for i in candidates if 'base' in i.name),candidates[0])
            if obj and obj.type=='MESH':
                bpy.ops.object.mode_set(mode='EDIT')
                bpy.ops.mesh.select_all(action='SELECT')
            break
    bpy.app.timers.register(uv_screenshot,first_interval=2.0)

def uv_screenshot():
    bpy.ops.screen.screenshot(filepath=str(evidence/'D-blender-uv.png'))
    if any(o.name.startswith('P06 Child') for o in bpy.data.objects):
        shutil.copyfile(evidence/'D-blender-uv.png',evidence/'P06-pbr-uv.png')
        shutil.copyfile(evidence/'D-blender-material.png',evidence/'P06-pbr-material.png')
        shutil.copyfile(evidence/'D-blender-viewport.png',evidence/'P06-pbr-viewport.png')
    if bpy.context.object and bpy.context.object.mode!='OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


bpy.app.timers.register(record, first_interval=1.0)


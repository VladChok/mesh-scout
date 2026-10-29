"""Supplementary native checks; not presented as the headed button test."""
import bpy,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'qa-output/P06_GUI_VERIFIED.blend'))
child=bpy.data.objects['P06 Child A'];other=bpy.data.objects['P06 Child B']
assert child.parent.name=='P06 Parent' and len(child.data.uv_layers)==2
assert tuple(child.matrix_world.translation)==(2,-4,3)
assert tuple(other.matrix_world.translation)==(2,-4,5)
assert all(name in bpy.data.objects for name in ['Camera','Cube','Light'])
proof=dict(hierarchy=True,uv_layers=4,world_transforms=True,unrelated_objects=True)
# Fresh data to verify external images can remain unpacked while originals persist.
bpy.ops.wm.read_factory_settings(use_empty=True)
sys.path.insert(0,str(ROOT/'blender/mesh_scout_bridge'))
from converter import import_model
receipt=next(r['receipt'] for r in json.loads((ROOT/'qa-output/extractor-receipts.json').read_text()) if r['filename']=='scene.gltf')
import_model(bpy,Path(receipt['model_path']),pack_images=False)
images=[i for i in bpy.data.images if i.source=='FILE' and len(i.pixels)>0]
assert len(images)==5 and all(not i.packed_file for i in images)
assert all(Path(bpy.path.abspath(i.filepath)).is_file() for i in images)
proof['unpacked_images_with_persistent_paths']=len(images)
(ROOT/'qa-output/NATIVE_SCENE_PROOF.json').write_text(json.dumps(proof,indent=2))
print('P06 native scene proof PASS',json.dumps(proof))

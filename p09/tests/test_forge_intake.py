"""The opt-in FORGE no-weld policy coexists with the existing strict converter."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'payload/maya'))
from mesh_scout_clean_blender import apply
from mesh_scout_forge import clean_source, match_clean, preflight, resolve_received_glb
from forge_parts_fixture import asset


def edit_glb(raw,edit):
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    edit(doc)
    desc=json.dumps(doc).encode()
    desc+=b' '*(-len(desc)%4)
    rest=raw[20+size:]
    return struct.pack('<4sIII4s',b'glTF',2,20+len(desc)+len(rest),len(desc),b'JSON')+desc+rest


class ForgeIntakeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'panels.glb'
        self.pin=self.put(asset())

    def put(self,data):
        self.path.write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    def test_source_channels_and_geometry(self):
        meshes=clean_source(self.path,self.pin)
        self.assertEqual([m['faces'].tolist() for m in meshes],[[[0,1,2]],[[0,1,2]]])
        self.assertEqual(len({m['material']['sha256'] for m in meshes}),2)
        self.assertEqual(meshes[0]['points'].tolist(),[[-250.,0.,0.],[-150.,0.,0.],[-200.,100.,0.]])

    def test_changed_pin_external_image_and_extra_shader(self):
        for change in (lambda d:d['images'][0].update(uri='../elsewhere.png'),
                       lambda d:d['materials'][1].update(normalTexture={'index':1}),
                       lambda d:d['nodes'][0].update(skin=0)):
            pin=self.put(edit_glb(asset(),change))
            with self.assertRaisesRegex(ValueError,'SOURCE_DIGEST'):
                clean_source(self.path,self.pin)
            with self.assertRaisesRegex(ValueError,'UNSUPPORTED_FIELDS'):
                clean_source(self.path,pin)

    @unittest.skipUnless(importlib.util.find_spec('maya_toolkit'),'requires paired Toolkit checkout')
    def test_opaque_receiver_job_pins_and_never_follows_receipt_paths(self):
        job_id='babcbf2f-9748-447b-95fc-d634729b259c'
        root=self.path.parent
        job=root/job_id
        job.mkdir()
        path=job/'payload.glb'
        path.write_bytes(self.path.read_bytes())
        receipt=dict(job_id=job_id,status='done',originals_dir=str(job),model_path=str(path),
                     payload_sha256=self.pin,files=[dict(path='payload.glb',size=path.stat().st_size,sha256=self.pin)])
        def save():
            raw=json.dumps(receipt).encode()
            (job/'receipt.json').write_bytes(raw)
            return hashlib.sha256(raw).hexdigest()
        seal=save()
        self.assertEqual(resolve_received_glb(root,job_id,seal,self.pin),path)
        for uid, rh, sh in ((job_id, '0'*64, self.pin),('../'+job_id,seal,self.pin),(job_id,seal,'0'*64)):
            with self.assertRaisesRegex(ValueError,'HOLD_'):
                resolve_received_glb(root,uid,rh,sh)
        receipt['model_path']=str(root/'elsewhere.glb')
        with self.assertRaisesRegex(ValueError,'RECEIPT_LOCATION'):
            resolve_received_glb(root,job_id,save(),self.pin)
        receipt['model_path']=str(path)
        seal=save()
        path.write_bytes(b'different')
        with self.assertRaisesRegex(ValueError,'RECEIVED_SOURCE'):
            resolve_received_glb(root,job_id,seal,self.pin)

    def test_nonidentity_map_is_blocked_on_every_mesh_before_any_write(self):
        obj=SimpleNamespace(type='MESH',name='Panel',constraints=[],animation_data=None,
                            data=SimpleNamespace(shape_keys=None))
        leaking=SimpleNamespace(data=SimpleNamespace(objects=[obj]))
        with patch.dict(os.environ,{'MESHSCOUT_FORGE_NO_WELD':'1'}), \
                patch('mesh_scout_clean_blender.snapshot',return_value={'points':[0,1,2],'faces':[[0,1,2]]}), \
                patch('mesh_scout_clean_blender.seam_plan',return_value=([0,0,2],{'status':'PASS','merges':0})):
            result=apply(leaking)
            self.assertEqual(result['status'],'HOLD')
            self.assertIn('FORGE_REQUIRES_IDENTITY',result['warnings'][0])

    def test_clean_requires_normalization_proven_against_source(self):
        meshes=clean_source(self.path,self.pin)
        with self.assertRaisesRegex(ValueError,'NORMALIZATION_OFFSET'):
            match_clean(meshes,{'baseline':{'materials':{}}},
                        {'clean_maya_receipt':dict(normalization_mode='bottom_center_static_cm_Y_up',
                                                   normalization_offset_cm=[0,100,0])})

    @unittest.skipUnless(importlib.util.find_spec('maya_toolkit'),'requires paired Toolkit checkout')
    def test_job_preflight_confirms_both_pngs_and_source(self):
        result=preflight(self.path,self.pin)
        self.assertEqual(result['profile'],'CLEAN_STRICT')
        self.assertEqual(result['status'],'PREFLIGHT_ONLY')
        self.assertEqual(len(result['textures']),2)
        self.assertEqual(self.path.read_bytes(),asset())

    @unittest.skipUnless(importlib.util.find_spec('maya_toolkit'),'requires paired Toolkit checkout')
    def test_corrupt_png_and_unsupported_input_route_hold(self):
        data=bytearray(asset())
        idx=data.index(b'IDAT')
        data[idx+5]^=1
        pin=self.put(data)
        with self.assertRaisesRegex(ValueError,'HOLD_INVALID_PNG'):
            preflight(self.path,pin)
        with self.assertRaisesRegex(ValueError,'USE_SCOUT_EMBEDDED_GLB'):
            preflight(self.path.with_suffix('.gltf'),pin)

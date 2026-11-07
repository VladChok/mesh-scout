"""Native moved-package replay with an owned textured plane and concentric quad strip."""

import copy
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

from p06_quads import maya_patch as worker


def bake_png():
    def chunk(kind,raw):
        return struct.pack('>I',len(raw))+kind+raw+struct.pack('>I',zlib.crc32(kind+raw))
    data=b''.join(b'\0'+b''.join(bytes((24+x*18,64+y*16,175)) for x in range(8)) for y in range(8))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',8,8,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b'')


def patch_packet(**pins):
    rows,cols=3,16
    points=[];uvs=[]
    for r in range(rows+1):
        for j in range(cols):
            a=j*math.tau/cols
            y=.35+(.07+.015*r)*math.sin(a);z=.35+(.12+.02*r)*math.cos(a)
            points.append([0,y,z]);uvs.append([.5-(z-.35)*2,.5-(y-.35)*2])
    return dict(schema='semantic-quad-patch/v1',status='PATCH_VERIFIED',scope='ONE_EYELID_SEPARATE_MESH',id='eye_a',
                source_sha256=pins['source_sha'],guide_sha256=pins['guide_sha'],base_scene_sha256=pins['base_scene_sha'],
                bake_sha256=pins['bake_sha'],proposal_sha256=pins['proposal_sha'],approved_faces_sha256='e'*64,
                maya_placement=pins['placement'],rows=rows,columns=cols,positions_m=points,uvs=uvs,
                quads=[worker._ring_face(r,j,cols) for r in range(rows) for j in range(cols)])


class MayaPatchTests(unittest.TestCase):
    def test_closed_ring_contract_and_authority(self):
        pins=dict(source_sha='a'*64,guide_sha='b'*64,base_scene_sha='c'*64,bake_sha='d'*64,proposal_sha='f'*64,
                  placement={'mode':'source_world','normalization_offset_cm':[0,0,0]})
        packet=patch_packet(**pins)
        points,quads,uvs=worker.validate_patch(packet,**pins)
        self.assertEqual((len(points),len(quads),len(uvs)),(64,48,64));self.assertEqual(quads[15],[15,0,16,31])
        for key,value in [('source_sha256','f'*64),('guide_sha256','f'*64),('bake_sha256','f'*64),('id','eye_b'),
                          ('approved_faces_sha256','wrong'),('rows',True),('maya_placement',{})]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,'HOLD_EYELID_'):
                worker.validate_patch(dict(packet,**{key:value}),**pins)
        changed=copy.deepcopy(packet);changed['quads'][0].reverse()
        with self.assertRaisesRegex(ValueError,'QUAD_ORDER'):
            worker.validate_patch(changed,**pins)
        changed=copy.deepcopy(packet);changed['positions_m'][0]=changed['positions_m'][1]
        with self.assertRaisesRegex(ValueError,'QUAD_WINDING'):
            worker.validate_patch(changed,**pins)

    def test_bounded_png(self):
        data=bake_png();self.assertEqual(worker._baked_png(data),[8,8])
        with self.assertRaisesRegex(ValueError,'BAKE_END'):
            worker._baked_png(data+b'trailing')

    @unittest.skipUnless(os.environ.get('P06C_NATIVE_QA_ROOT'),'Optional cold native Maya QA expects P06C_NATIVE_QA_ROOT')
    def test_real_native_quad_package_and_relocation(self):
        root=Path(tempfile.mkdtemp(prefix='quad-',dir=os.environ['P06C_NATIVE_QA_ROOT']))
        p05=Path(os.environ['P06C_P05_ROOT']);p06b=Path(os.environ['P06C_P06B_ROOT'])
        mayapy=os.environ['P06C_MAYAPY']
        sys.path[:0]=[str(p06b),str(p05)]
        from p06_guides.tests.test_maya_scene_input import fixture
        raw,guide,original_png=fixture(); guide['maya_placement']={'mode':'bottom_center_static_cm_Y_up',
                            'normalization_offset_cm':[0,-100,0],'resulting_bbox_cm':[0,0,-100,0,200,100]}
        glb=root/'owned.glb';glb.write_bytes(raw)
        gd=root/'guide.json';gd.write_text(json.dumps(guide),encoding='utf8')
        common=['--glb',str(glb),'--source-sha',worker.sha(raw),'--guides',str(gd),'--guide-sha',worker.sha(gd.read_bytes()),
                '--p05-root',str(p05),'--mayapy',mayapy]
        base_folder=root/'base';base_folder.mkdir();base_scene=base_folder/'Facial_Guides.ma'
        def native(cmd,qa):
            result=subprocess.run(cmd+['--qa-root',str(qa)],capture_output=True,text=True,timeout=150)
            details=(qa/'native.log').read_text(encoding='utf8',errors='replace') if (qa/'native.log').is_file() else result.stderr
            self.assertEqual(result.returncode,0,details[-3000:])
        native([sys.executable,'-B',str(p06b/'p06_guides'/'maya_scene.py'),'--build',*common,'--out',str(base_scene),
                '--report',str(root/'prior.json')],root/'base-run')
        original_scene_hash=worker.sha(base_scene.read_bytes());png=bake_png();bake=root/'eyelid.png';bake.write_bytes(png)
        packet=patch_packet(source_sha=worker.sha(raw),guide_sha=worker.sha(gd.read_bytes()),base_scene_sha=original_scene_hash,
                            bake_sha=worker.sha(png),proposal_sha=guide['proposal_sha256'],placement=guide['maya_placement'])
        patch=root/'patch.json';patch.write_text(json.dumps(packet),encoding='utf8')
        cmd=[sys.executable,'-B',str(Path(worker.__file__).resolve()),*common,'--p06b-root',str(p06b),'--base-scene',str(base_scene),
             '--base-scene-sha',original_scene_hash,'--bake',str(bake),'--bake-sha',worker.sha(png),'--patch',str(patch),
             '--patch-sha',worker.sha(patch.read_bytes())]
        first=root/'first';first.mkdir();out_name='Eyelid_Quad_Copy.ma'
        native([*cmd,'--build','--out',str(first/out_name),'--report',str(root/'build.json')],root/'patch-run')
        moved=root/'relocated';first.rename(moved);built=json.loads((root/'build.json').read_bytes())
        native([*cmd,'--verify','--out',str(moved/out_name),'--scene-sha',built['scene_sha256'],
                '--report',str(root/'verify.json')],root/'cold-run')
        proof=json.loads((root/'verify.json').read_bytes());p=proof['patch']
        self.assertNotEqual(proof['pid'],built['pid']);self.assertTrue(proof['original_native_state_identical'])
        self.assertEqual((p['vertices'],p['quad_faces'],p['edge_count'],p['boundary_edges'],p['euler']),(64,48,112,32,0))
        self.assertEqual(p['quads'],packet['quads']);self.assertEqual(p['uv_ids_per_face'],packet['quads'])
        self.assertEqual(len(p['triangles_by_quad']),48);self.assertTrue(all(len(t)==2 for t in p['triangles_by_quad']))
        self.assertTrue(all(math.dist(a,b)<1e-6 for a,b in zip(p['positions_m'],packet['positions_m'])))
        self.assertTrue(all(math.dist(a,b)<1e-6 for a,b in zip(p['uvs_gltf'],packet['uvs'])))
        self.assertGreater(p['minimum_corner_face_normal_dot'],.999)
        self.assertEqual(proof['source']['guide_count'],3);self.assertTrue(proof['shaded_isolation']['patch_textured'])
        self.assertFalse(proof['artist_view']['patch_layer_shaded']);self.assertFalse(proof['artist_view']['guides_group_visible'])
        self.assertEqual((moved/proof['texture_files'][0]).read_bytes(),original_png)
        self.assertEqual((moved/proof['texture_files'][1]).read_bytes(),png)
        self.assertEqual(worker.sha(base_scene.read_bytes()),original_scene_hash)


if __name__=='__main__':
    unittest.main()

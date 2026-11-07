"""Bounded pure input checks and optional real Maya standalone build/relocation replay."""

import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

from p06_guides import maya_scene as native


def fixture():
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
    png=(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',2,2,8,2,0,0,0))
         +chunk(b'IDAT',zlib.compress(b'\0\xff\x00\x00\x00\xff\x00\0\x00\x00\xff\xff\xff\x00'))+chunk(b'IEND',b''))
    positions=[(0,-1,-1),(0,-1,1),(0,1,1),(0,1,-1)]
    uv=[(0,1),(1,1),(1,0),(0,0)]
    data=b''.join(struct.pack('<8f',*p,1,0,0,*t) for p,t in zip(positions,uv))+struct.pack('<6H',0,2,1,0,3,2)+png
    doc=dict(asset={'version':'2.0'},scene=0,scenes=[{'nodes':[0]}],nodes=[{'mesh':0}],
             meshes=[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'TEXCOORD_0':2},'indices':3,'material':0}]}],
             materials=[{'doubleSided':True,'alphaMode':'OPAQUE','pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicFactor':0,'roughnessFactor':1}}],
             textures=[{'source':0}],images=[{'bufferView':2,'mimeType':'image/png'}],buffers=[{'byteLength':len(data)}],
             bufferViews=[dict(buffer=0,byteOffset=0,byteLength=128,byteStride=32),dict(buffer=0,byteOffset=128,byteLength=12),
                          dict(buffer=0,byteOffset=140,byteLength=len(png))],
             accessors=[dict(bufferView=0,byteOffset=i,componentType=5126,count=4,type=k) for i,k in ((0,'VEC3'),(12,'VEC3'),(24,'VEC2'))]
             +[dict(bufferView=1,componentType=5123,count=6,type='SCALAR')])
    header=json.dumps(doc,separators=(',',':')).encode();header+=b' '*(-len(header)%4);data+=b'\0'*(-len(data)%4)
    raw=struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(data),len(header),b'JSON')+header+struct.pack('<I4s',len(data),b'BIN\0')+data
    guides=[]
    for key,cy,cz in [('eye_a',.35,.35),('eye_b',.35,-.35),('mouth',-.32,0)]:
        cvs=[[.002,cy+.10*math.sin(i*math.tau/8),cz+.18*math.cos(i*math.tau/8)] for i in range(8)]
        guides.append({'id':key,'cvs_m':cvs,'degree':3,'form':'periodic','profile':{'max_distance_m':.004},
                       'verification':{'max_sample_m':.002,'continuous_one_sided_distance_upper_m':.003}})
    return raw,{'curves':guides,'schema':'facial-guide-curves/v1','scope':'COPY_GUIDES_ONLY','status':'GUIDES_VERIFIED',
                'source_sha256':native.digest(raw),'proposal_sha256':'a'*64,
                'maya_placement':{'mode':'source_world','normalization_offset_cm':[0,0,0]}},png


class SceneInputTests(unittest.TestCase):
    def test_only_confirmed_nonempty_subset(self):
        _,doc,_=fixture(); sha=doc['source_sha256']; eye_a,eye_b,mouth=doc['curves']
        for rows in ([eye_a],[eye_b,mouth],[mouth,eye_a]):
            doc['curves']=rows
            self.assertEqual(list(native._guides(doc,sha)),[r['id'] for r in rows])
        for rows in ([],[mouth,mouth],[dict(mouth,id='extra')]):
            doc['curves']=rows
            with self.assertRaisesRegex(ValueError,'HOLD_GUIDE_'):
                native._guides(doc,sha)

    def test_configurable_interpreter_precedence(self):
        with patch.dict(os.environ,{'MAYA_LOCATION':'native-root','P06B_MAYAPY':'chosen.exe'},clear=True):
            self.assertEqual(native._configured_mayapy('explicit.exe'),Path('explicit.exe').absolute())
            self.assertEqual(native._configured_mayapy(None),Path('chosen.exe').absolute())
            del os.environ['P06B_MAYAPY']
            self.assertEqual(native._configured_mayapy(None),(Path('native-root')/'bin/mayapy.exe').absolute())
            del os.environ['MAYA_LOCATION']
            with self.assertRaisesRegex(ValueError,'CONFIGURE_MAYAPY'):
                native._configured_mayapy(None)

    def test_complete_distinct_periodic_controls(self):
        _,doc,_=fixture(); sha=doc['source_sha256']; self.assertEqual(set(native._guides(doc,sha)),set(native.NAMES))
        with self.assertRaisesRegex(ValueError,'HOLD_GUIDE_GUIDE_BINDING'):
            native._guides(doc,'b'*64)
        doc['curves'][0]['cvs_m'][-1]=doc['curves'][0]['cvs_m'][0]
        with self.assertRaisesRegex(ValueError,'HOLD_GUIDE_REPEATED_CV'):
            native._guides(doc,sha)

    def test_original_png_binding_and_material(self):
        from p05.geometry_input import read_parts
        raw,_,png=fixture(); part,=read_parts(raw); actual,mat=native._texture(raw,part)
        self.assertEqual(png,actual); self.assertEqual(mat['dimensions'],[2,2]);self.assertEqual(mat['texture_sha256'],hashlib.sha256(png).hexdigest())

    def test_placement_derived_from_actual_bounds(self):
        from p05.geometry_input import read_parts
        raw,doc,_=fixture(); part,=read_parts(raw); curves=native._guides(doc,doc['source_sha256'])
        source,_,_=native._placement(doc,part,curves)
        self.assertEqual(list(map(tuple,source['positions'])),part['positions'])
        doc['maya_placement']={'mode':'bottom_center_static_cm_Y_up','normalization_offset_cm':[0,-100,0],
                              'resulting_bbox_cm':[0,0,-100,0,200,100]}
        placed,_,metadata=native._placement(doc,part,curves)
        self.assertEqual(placed['positions'][0],[0,0,-1]); self.assertEqual(metadata['source_bbox_cm'],[0,-100,-100,0,100,100])
        doc['maya_placement']['normalization_offset_cm'][1]=-50
        with self.assertRaisesRegex(ValueError,'PLACEMENT_OFFSET'):
            native._placement(doc,part,curves)

    @unittest.skipUnless(os.environ.get('P06B_NATIVE_QA_ROOT'),'Set P06B_NATIVE_QA_ROOT to exercise installed mayapy')
    def test_two_process_moved_scene(self):
        self._roundtrip(['eye_a','eye_b','mouth'])

    @unittest.skipUnless(os.environ.get('P06B_NATIVE_QA_ROOT'),'Set P06B_NATIVE_QA_ROOT to exercise installed mayapy')
    def test_two_process_mouth_only(self):
        self._roundtrip(['mouth'])

    def _roundtrip(self, selected_ids):
        root=Path(tempfile.mkdtemp(prefix='native-',dir=os.environ['P06B_NATIVE_QA_ROOT'])); package=root/'first';package.mkdir()
        raw,doc,png=fixture(); doc['maya_placement']={'mode':'bottom_center_static_cm_Y_up','normalization_offset_cm':[0,-100,0],
                                                    'resulting_bbox_cm':[0,0,-100,0,200,100]}
        doc['curves']=[row for row in doc['curves'] if row['id'] in selected_ids]
        glb=root/'source-copy.glb'; guides=root/'guides.json';glb.write_bytes(raw);guides.write_text(json.dumps(doc),encoding='utf-8')
        common=[sys.executable,'-B',str(Path(native.__file__).resolve()),'--glb',str(glb),'--source-sha',native.digest(raw),
                '--guides',str(guides),'--guide-sha',native.digest(guides.read_bytes()),'--p05-root',os.environ['P06B_P05_ROOT']]
        build=root/'build.json'; moved=root/'moved'; verify=root/'verify.json'
        def run(args,work):
            process=subprocess.run(common+args+['--qa-root',str(root/work)],capture_output=True,text=True,timeout=120)
            self.assertEqual(process.returncode,0,(root/work/'native.log').read_text(encoding='utf-8',errors='replace')[-3500:])
        run(['--build','--out',str(package/'Face.ma'),'--report',str(build)],'a')
        initial=json.loads(build.read_bytes()); package.rename(moved)
        run(['--verify','--out',str(moved/'Face.ma'),'--scene-sha',initial['scene_sha256'],'--report',str(verify)],'b')
        observed=json.loads(verify.read_bytes())
        self.assertNotEqual(initial['pid'],observed['pid']);self.assertEqual(initial['mesh'],observed['mesh'])
        self.assertEqual([row['id'] for row in observed['curves']],selected_ids)
        orbit=observed['camera']; front=observed['inspection_camera']
        self.assertEqual((orbit['shape'],orbit['orthographic'],orbit['renderable']),('perspShape',False,True))
        self.assertEqual((front['shape'],front['orthographic'],front['renderable']),('frontShape',True,False))
        self.assertAlmostEqual(orbit['focal_length_mm'],50.)
        self.assertLess(math.dist(orbit['center_cm'],orbit['tumble_pivot_cm']),1e-6)
        for camera in (orbit,front):
            self.assertLess(math.dist(camera['view_direction'],[-1,0,0]),1e-6)
            self.assertEqual(len(camera['viewports']),3)
            self.assertTrue(all(p['minimum_margin_fraction']>=.12 for p in camera['viewports']))
            self.assertGreater(camera['viewports'][-1]['guide_hull_fill_fraction'],.6)
        horizontal,vertical=orbit['viewports'][-1]['field_of_view_deg']
        self.assertAlmostEqual(horizontal,math.degrees(2*math.atan(36/(2*50))),places=3)
        self.assertAlmostEqual(vertical,math.degrees(2*math.atan(36*9/(2*50*16))),places=3)
        self.assertEqual(next(moved.glob('*.png')).read_bytes(),png)
        for record,src in zip(observed['curves'],doc['curves']):
            cvs=src['cvs_m'];n=len(cvs)
            for t,native_point in zip(record['parameters'],record['samples_m']):
                k=int(math.floor(t));u=t-k
                weights=[(1-u)**3/6,(3*u**3-6*u*u+4)/6,(-3*u**3+3*u*u+3*u+1)/6,u**3/6]
                expected=[sum(w*cvs[(k+i)%n][d] for i,w in enumerate(weights)) for d in range(3)]
                offset=observed['maya_placement']['normalization_offset_cm']
                self.assertLess(math.dist(expected,[v+t/100 for v,t in zip(native_point,offset)]),2e-7)


if __name__=='__main__':
    unittest.main()

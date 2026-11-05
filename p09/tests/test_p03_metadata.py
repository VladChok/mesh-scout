import copy
from pathlib import Path
import sys
import json
import struct
import tempfile
import unittest
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'payload/maya'))
from mesh_scout_receiver import import_options,review_provenance
import maya_convert


class ReviewMetadataTest(unittest.TestCase):
    def value(self):
        return {'schema':'mesh-scout-review/v1','session_id':str(uuid.uuid4()),
            'engine':'webglripper-1.3.2','selected_indices':[0,2],
            'selected_names':['Part A','Ткань 漢字'],'selected_count':2,'triangles':24,'texture_count':2}

    def test_closed_provenance_and_explicit_raw(self):
        value=self.value();options=import_options({'kind':'glb','maya_mode':'raw_preserve','review_provenance':value})
        self.assertEqual(options['review_provenance'],value)
        self.assertIn('NOT_AUTHORIZATION',options['review_provenance_trust'])
        self.assertIsNot(options['review_provenance'],value)

    def test_reject_malformed_not_trusted(self):
        for key,bad in [('selected_count',1),('selected_indices',[0,0]),('selected_names',['../x','y']),
                        ('selected_indices',[True,2]),('session_id','not-a-uuid'),('triangles',2**53),
                        ('arbitrary_path','secret'),('selected_names',['x'*97,'y']),('texture_count',-1)]:
            value=self.value();value[key]=bad
            with self.subTest(key=key,bad=bad),self.assertRaises(ValueError):review_provenance(value)

    def test_reject_conflicts_and_raw_zip(self):
        for meta in ({'kind':'glb','maya_mode':'raw_preserve','clean_maya':True},
                     {'kind':'zip','maya_mode':'raw_preserve'}, {'maya_mode':'legacy'}):
            with self.assertRaises(ValueError):import_options(meta)

    def test_mixed_authored_normals_or_uv_never_disables_other_part_verification(self):
        for absent in ('NORMAL','TEXCOORD_0'):
            first={'POSITION':0,'NORMAL':1,'TEXCOORD_0':2}
            second=dict(first);second.pop(absent)
            document={'meshes':[{'primitives':[{'attributes':first},{'attributes':second}]}]}
            text=json.dumps(document).encode()
            raw=struct.pack('<III',0x46546c67,2,20+len(text))+struct.pack('<II',len(text),0x4e4f534a)+text
            with tempfile.TemporaryDirectory() as directory:
                source=Path(directory)/'owned.glb';source.write_bytes(raw)
                with self.assertRaisesRegex(RuntimeError,'RAW_MIXED_SOURCE_ATTRIBUTES_HOLD'):
                    maya_convert.raw_source_preflight(source)


if __name__=='__main__':unittest.main()

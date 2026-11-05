import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'payload/maya'))
import mesh_scout_local_gltf as local
from mesh_scout_forge import clean_source,preflight
from forge_parts_fixture import external_fixture


@unittest.skipUnless(importlib.util.find_spec('maya_toolkit'),'requires paired Toolkit checkout')
class LocalGltfTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.source=external_fixture(self.root/'asset')
        self.output=self.root/'derived.glb'

    def rewrite(self,change):
        doc=json.loads(self.source.read_bytes())
        change(doc)
        self.source.write_text(json.dumps(doc), encoding='utf8')

    def test_relative_files_and_derived_bitmap_bytes(self):
        root=self.source.parent
        expected={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in root.rglob('*') if p.is_file()}
        result=local.pack_local_gltf(self.source,self.output)
        self.assertEqual(result['files'],expected)
        self.assertEqual(result['glb_sha256'],hashlib.sha256(self.output.read_bytes()).hexdigest())
        proof=preflight(self.output,result['glb_sha256'])
        self.assertEqual(proof['triangles'],8)
        self.assertEqual(set(proof['textures']),{expected['maps/panel1.png'],expected['maps/panel2.png']})
        self.assertEqual(clean_source(self.output,result['glb_sha256'])[0]['faces'].tolist(),
                         [[0,1,2],[0,3,1],[0,2,3],[1,3,2]])
        with self.assertRaisesRegex(ValueError,'EXISTING_OR_UNSAFE_OUTPUT'):
            local.pack_local_gltf(self.source,self.output)

    def test_unknown_path_schemes_before_reading_bin(self):
        for uri in ('../other.png','C:/private.png','https://bad.test/x.png','//host/share.png',
                    '%2E%2E/out.png','data:image/png;base64,AA==','maps/FILE.png:stream'):
            self.rewrite(lambda d:d['images'][1].update(uri=uri))
            with patch.object(local,'_read_local',wraps=local._read_local) as reads:
                with self.assertRaisesRegex(ValueError,'HOLD_'):local.pack_local_gltf(self.source,self.output)
                self.assertEqual([call.args[0] for call in reads.call_args_list],[self.source])
            self.assertFalse(self.output.exists())

    def test_nested_reparse_resource_refused(self):
        outside=self.root/'outside'
        (self.source.parent/'maps').rename(outside)
        link=self.source.parent/'maps'
        if os.name=='nt':
            subprocess.run(['cmd','/d','/c','mklink','/J',str(link),str(outside)],check=True,capture_output=True)
            self.addCleanup(link.rmdir)
        else:
            link.symlink_to(outside,target_is_directory=True)
        with patch.object(local,'_read_local',wraps=local._read_local) as reads:
            with self.assertRaisesRegex(ValueError,'RESOURCE_LOCATION'):local.pack_local_gltf(self.source,self.output)
            self.assertEqual(reads.call_count,1)
        self.assertFalse(self.output.exists())

    def test_reject_ambiguous_json_and_extension_uri(self):
        self.rewrite(lambda d:d['materials'][0].update(extensions={'custom':{'uri':'x.png'}}))
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED_REFERENCE'):local.pack_local_gltf(self.source,self.output)
        self.source.write_text('{"asset":{},"asset":{}}')
        with self.assertRaisesRegex(ValueError,'DUPLICATE_JSON_KEY'):local.pack_local_gltf(self.source,self.output)
        self.assertFalse(self.output.exists())

    def test_invalid_png_or_short_bin_not_published(self):
        img=self.source.parent/'maps/panel1.png'
        raw=img.read_bytes()
        damaged=bytearray(raw)
        damaged[damaged.index(b'IDAT')+5]^=1
        img.write_bytes(damaged)
        with self.assertRaisesRegex(ValueError,'INVALID_PNG'):local.pack_local_gltf(self.source,self.output)
        self.assertFalse(self.output.exists())
        img.write_bytes(raw)
        (self.source.parent/'geometry.bin').write_bytes(b'x')
        with self.assertRaisesRegex(ValueError,'BIN_LENGTH'):local.pack_local_gltf(self.source,self.output)
        self.assertFalse(self.output.exists())

    def test_substitution_during_collection_cannot_publish(self):
        real=local._read_local
        def replace(path,base,limit):
            original=real(path,base,limit)
            if path.name=='geometry.bin':
                path.write_bytes(b'z'*len(original))
            return original
        with patch.object(local,'_read_local',side_effect=replace):
            with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):local.pack_local_gltf(self.source,self.output)
        self.assertFalse(self.output.exists())

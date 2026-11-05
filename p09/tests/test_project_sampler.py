"""Opt-in diagnostics accept one tested sampler without admitting it to CLEAN or PRESERVE."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'payload/maya'))
from forge_parts_fixture import asset
from mesh_scout_forge import preflight, read_project_glb
from mesh_scout_preserve import CLEAN_STRICT, PRESERVE_VERIFIED


def fixture():
    raw = asset()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+size])
    for field in ('images', 'textures', 'materials', 'nodes', 'meshes'):
        doc[field] = doc[field][:1]
    doc['nodes'][0].update(rotation=[0,0,1,0], extras={'part':'demonstration'})
    doc['scenes'] = [{'nodes':[0], 'extras':{'description':'../literal_metadata_only'}}]
    doc['accessors'] = doc['accessors'][:4]
    doc['bufferViews'] = doc['bufferViews'][:5]
    image = doc['bufferViews'][-1]
    end = image['byteOffset'] + image['byteLength']
    doc['buffers'][0]['byteLength'] = end
    doc['textures'][0]['sampler'] = 0
    doc['samplers'] = [{'magFilter':9729, 'minFilter':9987}]
    return doc, bytearray(raw[28+size:28+size+end])


@unittest.skipUnless(importlib.util.find_spec('maya_toolkit'), 'requires paired Toolkit PNG decoder')
class ProjectSamplerTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.path = Path(sandbox.name)/'fixture.glb'

    def put(self, doc, binary):
        desc = json.dumps(doc).encode()
        desc += b' ' * (-len(desc)%4)
        block = bytes(binary) + b'\0' * (-len(binary)%4)
        raw = struct.pack('<4sIII4s',b'glTF',2,28+len(desc)+len(block),len(desc),b'JSON')+desc
        raw += struct.pack('<I4s',len(block),b'BIN\0')+block
        self.path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def test_default_and_explicit_repeat_with_bound_png(self):
        for overrides in ({},{'wrapS':10497,'wrapT':10497}):
            doc,data = fixture()
            doc['samplers'][0].update(overrides)
            pin = self.put(doc,data)
            parsed,view,array,proof = read_project_glb(self.path,pin)
            self.assertEqual(proof['image_size'], [2,2])
            self.assertEqual(proof['image_sha256'], hashlib.sha256(view(proof['image_view'])[0]).hexdigest())
            self.assertEqual(proof['sampler'], dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497))
            self.assertEqual(proof['sampling_equivalence'],'NOT_VERIFIED')
            self.assertEqual(parsed['nodes'][0]['rotation'],[0,0,1,0])
            self.assertEqual(array(0,3).shape,(3,3))
            for policy in (CLEAN_STRICT,PRESERVE_VERIFIED):
                with self.assertRaisesRegex(ValueError,'HOLD_BUFFER_OR_SAMPLER'):
                    preflight(self.path,pin,policy)

    def test_sampler_variants_and_invalid_indices_hold(self):
        variants = ({'minFilter':9729},{'magFilter':9728},{'wrapS':33071},
                    {'wrapT':33648},{'minFilter':9987.0},{'magFilter':True},{'anisotropy':1})
        for changes in variants:
            doc,data = fixture()
            doc['samplers'][0].update(changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError,'HOLD_'):
                read_project_glb(self.path,self.put(doc,data))
        for index in (False,-1,1):
            doc,data = fixture()
            doc['textures'][0]['sampler'] = index
            with self.subTest(index=index), self.assertRaisesRegex(ValueError,'HOLD_INDEX'):
                read_project_glb(self.path,self.put(doc,data))

    def test_external_paths_unused_or_overlapping_data_and_material_transform_hold(self):
        for edit in (lambda d:d['images'][0].update(uri='../other.png'),
                     lambda d:d['images'][0].update(name='../outside.png'),
                     lambda d:d['images'][0].update(name='CON.png'),
                     lambda d:d['materials'][0].update(normalTexture={'index':0}),
                     lambda d:d['materials'][0]['pbrMetallicRoughness']['baseColorTexture'].update(texCoord=1),
                     lambda d:d['materials'][0]['pbrMetallicRoughness'].update(baseColorFactor=[.5,1,1,1]),
                     lambda d:d['materials'][0].update(alphaMode='BLEND'),
                     lambda d:d['bufferViews'].append(d['bufferViews'][2]),
                     lambda d:d['bufferViews'][1].update(byteOffset=0),
                     lambda d:d['bufferViews'][-1].update(byteStride=4)):
            doc,data = fixture()
            edit(doc)
            with self.assertRaisesRegex(ValueError,'HOLD_'):
                read_project_glb(self.path,self.put(doc,data))

    def test_changed_hash_and_broken_png_crc_hold(self):
        doc,data = fixture()
        before = self.put(doc,data)
        data[-1] ^= 1
        after = self.put(doc,data)
        with self.assertRaisesRegex(ValueError,'HOLD_SOURCE_DIGEST'):
            read_project_glb(self.path,before)
        with self.assertRaisesRegex(ValueError,'HOLD_INVALID_PNG'):
            read_project_glb(self.path,after)

    def test_nonzero_bin_padding_hold(self):
        doc,data = fixture()
        self.put(doc,data)
        raw=bytearray(self.path.read_bytes())
        self.assertNotEqual(len(data)%4,0)
        raw[-1]=127
        self.path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError,'HOLD_DIAGNOSTIC_BIN_PADDING'):
            read_project_glb(self.path,hashlib.sha256(raw).hexdigest())

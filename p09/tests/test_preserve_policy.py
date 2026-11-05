"""The raw GLB, including ordered vertex IDs, is the operator's authority."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'payload/maya'))
from mesh_scout_preserve import inspect_glb, profile


def fixture():
    data=bytearray()
    views=[]
    def append(block):
        data.extend(b'\x00'*(-len(data)%4))
        views.append(dict(buffer=0,byteOffset=len(data),byteLength=len(block)))
        data.extend(block)
    for values in ([0,0,0,1,0,0,0,1,0],[0,0,1]*3,[1,0,0,1]*3,[0,0,1,0,0,1]):
        append(struct.pack('<'+'f'*len(values),*values))
    append(struct.pack('<3H',0,1,2))
    # The source inspector identifies and hashes PNGs; Toolkit validates their pixel stream.
    append(bytes.fromhex('89504e470d0a1a0a'))
    access=[dict(bufferView=i,componentType=5123 if i==4 else 5126,count=3,type=t)
            for i,t in enumerate(('VEC3','VEC3','VEC4','VEC2','SCALAR'))]
    d=dict(asset={'version':'2.0'},scenes=[dict(nodes=[0])],nodes=[dict(name='Fixture',mesh=0)],
           meshes=[dict(primitives=[dict(indices=4,material=0,attributes=
                 dict(POSITION=0,NORMAL=1,TANGENT=2,TEXCOORD_0=3))])],
           buffers=[dict(byteLength=len(data))],bufferViews=views,accessors=access,
           materials=[dict(pbrMetallicRoughness=dict(baseColorTexture={'index':0},metallicRoughnessTexture={'index':0}),normalTexture={'index':0})],
           images=[dict(bufferView=5,mimeType='image/png')],textures=[dict(source=0)])
    return d,data


def packed(d,data):
    desc=json.dumps(d).encode()
    desc+=b' '*(-len(desc)%4)
    data=data+b'\x00'*(-len(data)%4)
    return struct.pack('<4sIII4s',b'glTF',2,28+len(desc)+len(data),len(desc),b'JSON')+desc+struct.pack('<I4s',len(data),b'BIN\0')+data


class PreservePolicyTests(unittest.TestCase):
    def parse(self,d,data,pin=None):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'source.glb'
            raw=packed(d,data)
            path.write_bytes(raw)
            return inspect_glb(path,pin or hashlib.sha256(raw).hexdigest())

    def test_order_and_author_basis(self):
        source=self.parse(*fixture())
        self.assertEqual(source['faces'].tolist(),[[0,1,2]])
        self.assertEqual(profile(source),[])
        self.assertEqual(source['attributes']['TANGENT'][2].tolist(),[1,0,0,1])
        self.assertEqual(set(source['roles']),{'baseColor','normal','metallicRoughness'})

    def test_invalid_extension_texture_and_references(self):
        for mutate in (
            lambda d:d.update(extensionsUsed=['KHR_texture_transform']),
            lambda d:d['images'][0].update(uri='../external.png'),
            lambda d:d['nodes'][0].update(skin=0),
            lambda d:d['materials'][0]['normalTexture'].update(texCoord=1),
            lambda d:d['accessors'][0].update(byteOffset=9999999),
            lambda d:d['materials'][0].pop('normalTexture')):
            d,buf=fixture()
            mutate(d)
            with self.assertRaisesRegex(ValueError,'^HOLD_'):self.parse(d,buf)

    def test_digest_and_degenerate_triangle(self):
        d,buf=fixture()
        with self.assertRaisesRegex(ValueError,'HOLD_SOURCE_DIGEST'):self.parse(d,buf,'0'*64)
        struct.pack_into('<3H',buf,d['bufferViews'][4]['byteOffset'],0,0,2)
        with self.assertRaisesRegex(ValueError,'HOLD_'):self.parse(d,buf)

    def test_ambiguous_tangent_and_additional_channels_hold(self):
        d,buf=fixture()
        struct.pack_into('<f',buf,d['bufferViews'][2]['byteOffset']+12,-1)
        d['materials'][0].update(occlusionTexture={'index':0},emissiveTexture={'index':0})
        self.assertEqual(set(profile(self.parse(d,buf))),{'OCCLUSION_INDIRECT_ONLY','EMISSIVE_PROFILE','MIXED_HANDEDNESS_WITHIN_FACE'})

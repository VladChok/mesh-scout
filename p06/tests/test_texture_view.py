"""Texture coordinates and opaque review inputs for face selection."""
import io
import numpy as np
from PIL import Image
import struct
import unittest
from p05.seal import encode
from p06.colors import BaseColor, read_colors, sample
from p06.projection import Camera, _polygon_pixels


class TextureTests(unittest.TestCase):
    def setUp(self):
        self.rgb=np.array([[[255,0,0],[0,255,0]],[[0,0,255],[255,255,255]]],np.uint8)

    def test_upper_left_glb_uv_and_repeat(self):
        mat=BaseColor(self.rgb,linear_filter=False)
        colors=sample(mat,np.array([[.25,.25],[.75,.25],[.25,.75],[1.25,-.25]]))
        self.assertEqual(colors.tolist(),[[255,0,0],[0,255,0],[0,0,255],[0,0,255]])

    def test_bilinear_in_linear_light_and_clamp(self):
        mat=BaseColor(self.rgb,wrap_s=33071,wrap_t=33071,linear_filter=True)
        center,corner=sample(mat,np.array([[.5,.5],[-1.,2.]]))
        self.assertEqual(center.tolist(),[188,188,188])
        self.assertEqual(corner.tolist(),[0,0,255])

    def test_input_review_profile_does_not_hide_colors_or_fetch_uris(self):
        bio=io.BytesIO()
        Image.fromarray(self.rgb).save(bio,format="PNG")
        tex=bio.getvalue()
        part=[dict(id="n0:m0:p0",mesh_index=0,primitive_index=0,material=0)]
        doc={"meshes":[{"primitives":[{"attributes":{}}]}],"materials":[{"pbrMetallicRoughness":{
            "baseColorTexture":{"index":0}}}],"textures":[{"source":0}],"images":[{"bufferView":0,"mimeType":"image/png"}],
             "bufferViews":[{"buffer":0,"byteLength":len(tex)}]}
        def blob():
            j=encode(doc);j+=b" "*(-len(j)%4)
            return struct.pack("<4sII",b"glTF",2,28+len(j)+len(tex))+struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(tex),b"BIN\0")+tex
        self.assertEqual(read_colors(blob(),part)[0].texture.tolist(),self.rgb.tolist())
        doc["images"][0]["uri"]="https://invalid.example/source.png"
        with self.assertRaisesRegex(ValueError,"EMBEDDED_PNG"):
            read_colors(blob(),part)
        del doc["images"][0]["uri"]
        doc["materials"][0]["alphaMode"]="BLEND"
        with self.assertRaisesRegex(ValueError,"TRANSPARENT_OCCLUSION"):
            read_colors(blob(),part)
        doc["meshes"][0]["primitives"][0]["attributes"]={"COLOR_0":2}
        with self.assertRaisesRegex(ValueError,"VERTEX_COLOR_PREVIEW"):
            read_colors(blob(),part)

    def test_mask_uses_simple_numeric_polygon(self):
        for poly in ([[0,0],[7,7],[0,7],[7,0]],[[0,0],[7,0],[7,0],[0,7]],
                     [["0",0],[7,0],[0,7]],[[0,0],[2,2],[4,4]]):
            with self.assertRaisesRegex(ValueError,"HOLD_"):
                _polygon_pixels(8,8,poly)

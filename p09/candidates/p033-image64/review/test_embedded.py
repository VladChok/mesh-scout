"""Synthetic embedded-image checks using only files under an isolated temporary directory."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib


HERE = Path(__file__).resolve().parent
MIB = 1024 * 1024


def load(path):
    spec = importlib.util.spec_from_file_location("image_review_receiver", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def chunk(name, payload):
    return struct.pack(">I", len(payload)) + name + payload + struct.pack(">I", zlib.crc32(name + payload))


def rgba(width, height, depth=8, noisy=False, extra=b""):
    c = zlib.compressobj(1)
    blocks = []
    size = width * 4 * (depth // 8)
    for row in range(height):
        value = hashlib.shake_256(struct.pack(">I", row)).digest(size) if noisy else bytes(size)
        blocks.append(c.compress(b"\0" + value))
    blocks.append(c.flush())
    head = struct.pack(">IIBBBBB", width, height, depth, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + (chunk(b"qaAA", extra) if extra else b"") +
            chunk(b"IDAT", b"".join(blocks)) + chunk(b"IEND", b""))


def write_glb(filename, image, repeats=1):
    tri = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0)
    uv = struct.pack("<6f", 0, 0, 1, 0, 0, 1)
    bin_data = tri + uv + image
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"mesh": 0}], "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "material": 0}]}],
           "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
           "textures": [{"source": 0}], "images": [{"bufferView": 2, "mimeType": "image/png"}] * repeats,
           "buffers": [{"byteLength": len(bin_data)}],
           "bufferViews": [{"buffer": 0, "byteLength": len(tri)}, {"buffer": 0, "byteOffset": len(tri), "byteLength": len(uv)},
                           {"buffer": 0, "byteOffset": len(tri) + len(uv), "byteLength": len(image)}],
           "accessors": [{"bufferView": 0, "componentType": 5126, "type": "VEC3", "count": 3,
                          "min": [0, 0, 0], "max": [1, 1, 0]},
                         {"bufferView": 1, "componentType": 5126, "type": "VEC2", "count": 3}]}
    desc = json.dumps(doc, separators=(",", ":")).encode()
    desc += b" " * (-len(desc) % 4)
    bin_data += b"\0" * (-len(bin_data) % 4)
    with filename.open("wb") as out:
        out.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(desc) + len(bin_data), len(desc), b"JSON"))
        out.write(desc)
        out.write(struct.pack("<I4s", len(bin_data), b"BIN\0"))
        out.write(bin_data)


class IndependentEmbedded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.candidate = load(HERE.parent / "backend/mesh_scout_receiver.py")
        cls.before = load(HERE.parent.parent / "p033-image16/mesh_scout_receiver.py")

    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=HERE)
        self.file = Path(folder.name) / "fixture.glb"
        self.addCleanup(folder.cleanup)

    def test_real_entropy_rgba_beyond_previous_encoded_cap_and_preserved(self):
        image = rgba(2100, 2100, noisy=True)
        self.assertGreater(len(image), 16 * MIB)
        write_glb(self.file, image)
        before = hashlib.sha256(self.file.read_bytes()).digest()
        with self.assertRaisesRegex(ValueError, "Embedded image size limit"):
            self.before.validate_glb(self.file)
        self.assertEqual(len(self.candidate.validate_glb(self.file)["images"]), 1)
        self.assertEqual(hashlib.sha256(self.file.read_bytes()).digest(), before)

    def test_sixteen_bit_rgba_exceeds_raster_budget(self):
        # A standards-conforming PNG with 16-bit samples, fully compressed image data and CRCs.
        write_glb(self.file, rgba(8192, 4097, depth=16))
        with self.assertRaises(ValueError) as result:
            self.candidate.validate_glb(self.file)
        self.assertIn(str(result.exception), ("Decoded image memory budget", "Image dimension/memory limit"))

    def test_repeated_encoded_ranges_cannot_bypass_materialization_budget(self):
        # Each valid PNG costs only four bytes of RGBA8 but may be materialized separately.
        img = rgba(1, 1, extra=b"\0" * MIB)
        write_glb(self.file, img, repeats=129)
        with self.assertRaises(ValueError) as result:
            self.candidate.validate_glb(self.file)
        self.assertIn("budget", str(result.exception).lower())


if __name__ == "__main__":
    unittest.main()

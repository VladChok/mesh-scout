"""P09.3: source availability is separate from FBX/PBR fidelity warnings."""
from pathlib import Path
import sys
import unittest

MAYA = Path(__file__).resolve().parents[1] / 'payload' / 'maya'
sys.path.insert(0, str(MAYA))
import mesh_scout_maya


class P093ReceiptTest(unittest.TestCase):
    def test_fbx_warning_without_missing_textures(self):
        self.assertEqual(
            mesh_scout_maya._missing_assets_from_warnings([
                'FBX intermediary: topology/shader fidelity not guaranteed'
            ]), 0)

    def test_retained_but_unlinked_images_are_not_missing(self):
        self.assertEqual(mesh_scout_maya._missing_assets_from_warnings([
            'ORM_CHANNEL_HOLD: roughness',
            'MATERIAL_INPUT_UNSUPPORTED: emissive on Material',
            'NORMAL_MAP_RETAINED_NOT_CONNECTED: validate Maya normal shading before linking',
            'OPACITY_MAP_RETAINED_NOT_CONNECTED',
            'COLORSPACE_MANUAL: someNode',
            'MATERIAL_REMAP_AMBIGUOUS: SomeMaterial'
        ]), 0)

    def test_absent_source_texture_or_material_is_missing(self):
        warnings = [
            'Missing texture: albedo.png',
            'Missing material: material.mtl',
            'NO_ORIGINAL_IMAGE_BYTES: Mat / roughness',
            'INVALID_TEXTURE: baseColor'
        ]
        self.assertEqual(mesh_scout_maya._missing_assets_from_warnings(warnings), 4)

    def test_repeated_warning_is_not_counted_twice(self):
        self.assertEqual(mesh_scout_maya._missing_assets_from_warnings([
            'Missing texture: albedo.png',
            'Missing texture: albedo.png',
            'FBX intermediary: topology/shader fidelity not guaranteed'
        ]), 1)

    def test_no_warnings(self):
        self.assertEqual(mesh_scout_maya._missing_assets_from_warnings([]), 0)


if __name__ == '__main__':
    unittest.main()

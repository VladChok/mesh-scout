"""P09.4: FBX material remap must be deterministic, namespaced and unambiguous."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'payload' / 'maya'))
import maya_convert
import mesh_scout_maya as maya


class FBXMaterialIdentityTest(unittest.TestCase):
    def test_exporter_generates_ascii_alias_and_retains_source_name_separately(self):
        a = maya_convert.fbx_material_alias(0, 'Fixture albedo')
        self.assertRegex(a, r'^MSMATP09[0-9]{4}[A-F0-9]{12}$')
        self.assertEqual(a, maya_convert.fbx_material_alias(0, 'Fixture albedo'))
        self.assertNotEqual(a, maya_convert.fbx_material_alias(1, 'Fixture albedo'))
        self.assertNotEqual(a, maya_convert.fbx_material_alias(0, 'FixtureFBXASC032albedo'))
        self.assertRegex(maya_convert.fbx_material_alias(3, 'Ткань 漢字:01'), r'^MSMATP09[0-9]{4}[A-F0-9]{12}$')

    def test_unique_v2_alias_matches_only_its_own_job(self):
        alias = maya_convert.fbx_material_alias(0, 'Fixture albedo')
        namespace = 'MS_aabbcc'
        mats = [f'OtherJob:{alias}', f'{namespace}:{alias}', f'{namespace}:OtherMaterial']
        selected = maya._match_imported_material(mats, namespace, {'name': 'Fixture albedo', 'fbx_name': alias})
        self.assertEqual(selected, f'{namespace}:{alias}')
        self.assertIsNone(maya._match_imported_material(mats, namespace,
            {'name': 'Fixture albedo', 'fbx_name': alias}, {selected}))

    def test_legacy_fbxasc032_decoding_fixes_confirmed_glTF_fixture(self):
        namespace = 'MS_f6109fef2afe43b9808b91718cb2af03'
        mats = [namespace + ':FixtureFBXASC032albedo']
        self.assertEqual(maya._match_imported_material(mats, namespace, {'name': 'Fixture albedo'}), mats[0])
        self.assertEqual(maya._decode_fbx_material_name('FixtureFBXASC032albedo'), 'Fixture albedo')

    def test_literal_fbxasc_in_source_prefers_exact_match(self):
        namespace = 'MS_sample'
        mats = [namespace + ':FixtureFBXASC032albedo', namespace + ':FixtureFBXASC032albedo1']
        self.assertEqual(maya._match_imported_material(mats, namespace,
            {'name': 'FixtureFBXASC032albedo'}), mats[0])

    def test_malformed_alias_never_uses_legacy_fuzzy_fallback(self):
        namespace = 'MS_sample'
        mats = [namespace + ':FixtureFBXASC032albedo']
        self.assertIsNone(maya._match_imported_material(mats, namespace,
            {'name': 'Fixture albedo', 'fbx_name': 'untrusted weird name'}))

    def test_ambiguous_source_material_names_are_not_guessed(self):
        namespace = 'MS_sample'
        # Multiple materials from the same job can decode to the same source name.
        mats = [namespace + ':MatFBXASC032A', namespace + ':MatFBXASC032A']
        self.assertIsNone(maya._match_imported_material(mats, namespace, {'name': 'Mat A'}))

    def test_does_not_select_other_namespaces_or_mismatched_alias(self):
        namespace = 'MS_sample'
        alias = maya_convert.fbx_material_alias(0, 'Fixture albedo')
        self.assertIsNone(maya._match_imported_material(['unrelated:' + alias], namespace,
            {'name': 'Fixture albedo', 'fbx_name': alias}))
        self.assertIsNone(maya._match_imported_material([namespace + ':OtherMaterial'], namespace,
            {'name': 'Fixture albedo', 'fbx_name': alias}))


if __name__ == '__main__':
    unittest.main()

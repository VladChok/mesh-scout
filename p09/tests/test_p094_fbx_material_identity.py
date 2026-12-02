"""P09.4: FBX material remap must be deterministic, namespaced and unambiguous."""
import re
import sys
import unittest
from types import SimpleNamespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'payload' / 'maya'))
import maya_convert
import mesh_scout_maya as maya


class FBXMaterialIdentityTest(unittest.TestCase):
    def test_raw_fbx_drops_normal_socket_link_only(self):
        normal, color = object(), object()
        links = [color, normal]
        material = SimpleNamespace(use_nodes=True, node_tree=SimpleNamespace(links=links, nodes=[
            SimpleNamespace(type='BSDF_PRINCIPLED', inputs={
                'Normal': SimpleNamespace(links=[normal]), 'Base Color': SimpleNamespace(links=[color])}),
        ]))
        maya_convert.omit_fbx_normal_connections([material, SimpleNamespace(use_nodes=False)])
        self.assertEqual(links, [color])

    def test_original_duplicate_labels_are_captured_by_slot_not_name_suffix(self):
        class Addons(list):
            def new(self):
                addon = SimpleNamespace(module='')
                self.append(addon)
                return addon
        addons = Addons()
        def import_scene(**unused):
            extension = sys.modules['_mesh_scout_material_identity'].glTF2ImportUserExtension()
            labels = [SimpleNamespace(name='Repeated'), SimpleNamespace(name='Repeated')]
            for index, label in enumerate(labels):
                material = SimpleNamespace(name='Repeated' + ('.001' if index else ''), as_pointer=lambda i=index: i)
                extension.gather_import_material_after_hook(label, None, material, SimpleNamespace(data=SimpleNamespace(materials=labels)))
        bpy = SimpleNamespace(context=SimpleNamespace(preferences=SimpleNamespace(addons=addons)),
            ops=SimpleNamespace(import_scene=SimpleNamespace(gltf=import_scene)))
        result = maya_convert.import_gltf_material_identities(bpy, Path('owned.gltf'))
        self.assertEqual([row['name'] for row in result.values()], ['Repeated', 'Repeated'])
        self.assertEqual([row['source_material_index'] for row in result.values()], [0, 1])
        self.assertEqual(result[1]['blender_name'], 'Repeated.001')
        self.assertFalse(addons)
        self.assertNotIn('_mesh_scout_material_identity', sys.modules)

    def test_import_failure_removes_transient_identity_hook(self):
        class Addons(list):
            def new(self):
                addon = SimpleNamespace(module='')
                self.append(addon)
                return addon
        addons = Addons()
        def fail(**unused):
            raise RuntimeError('invalid glTF')
        bpy = SimpleNamespace(context=SimpleNamespace(preferences=SimpleNamespace(addons=addons)),
            ops=SimpleNamespace(import_scene=SimpleNamespace(gltf=fail)))
        with self.assertRaisesRegex(RuntimeError, 'invalid glTF'):
            maya_convert.import_gltf_material_identities(bpy, Path('bad.gltf'))
        self.assertFalse(addons)
        self.assertNotIn('_mesh_scout_material_identity', sys.modules)

    def test_v2_alias_does_not_require_a_nonempty_optional_source_label(self):
        alias = maya_convert.fbx_material_alias(0, '')
        self.assertEqual(maya._match_imported_material(['MS_test:' + alias], 'MS_test',
            {'name': '', 'fbx_name': alias}), 'MS_test:' + alias)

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

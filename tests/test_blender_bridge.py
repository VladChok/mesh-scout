"""Independent tests of v0.4 safety and Blender CLI orchestration.

Uses a bpy test double because Blender executable is not installed in CI.
The real Blender import/export still needs verification on the user's PC.
"""
import io
import importlib.util
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / 'blender' / 'mesh_scout_bridge'


def load_pure(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


core = load_pure('watch_core', 'watch_core.py')
converter = load_pure('converter', 'converter.py')


class MockScene(dict):
    pass


class Op:
    def __init__(self, func):
        self.func = func
    def __call__(self, **kwargs):
        return self.func(**kwargs)


class MockBpy:
    """Minimal fake operators that track incoming/outgoing files."""
    def __init__(self):
        from types import SimpleNamespace
        self.data = SimpleNamespace(objects=[], materials=[], images=[])
        self.app = SimpleNamespace(version_string='Blender FAKE TEST (not actual Blender)')
        self.context = SimpleNamespace(scene=MockScene())
        def imp(filepath, **_):
            if not Path(filepath).is_file():
                raise FileNotFoundError(filepath)
            # Mimics Blender detecting one mesh without touching source.
            mesh = SimpleNamespace(type='MESH', data=SimpleNamespace(vertices=list(range(8)), polygons=list(range(12))))
            self.data.objects.append(mesh)
            return {'FINISHED'}
        def out(filepath, **_):
            Path(filepath).write_bytes(b'FAKE-BLENDER-OUTPUT')
            return {'FINISHED'}
        def reset(**_):
            self.data.objects.clear()
            self.context.scene = MockScene()
        self.ops = SimpleNamespace(
            wm=SimpleNamespace(read_factory_settings=Op(reset), save_as_mainfile=Op(out),
                obj_import=Op(imp), stl_import=Op(imp), ply_import=Op(imp), collada_import=Op(imp),
                usd_import=Op(imp), obj_export=Op(out), stl_export=Op(out), usd_export=Op(out)),
            import_scene=SimpleNamespace(gltf=Op(imp), fbx=Op(imp)),
            export_scene=SimpleNamespace(gltf=Op(out), fbx=Op(out)),
            file=SimpleNamespace(pack_all=Op(lambda **_: {'FINISHED'})),
        )


class WatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'Downloads'
        self.root.mkdir()
    def tearDown(self):
        self.tmp.cleanup()

    def test_only_meshscout_paths_and_extensions(self):
        (self.root / 'unrelated.glb').write_bytes(b'no')
        (self.root / 'mesh-scout-gpu-foo.glb').write_bytes(b'ok')
        (self.root / 'mesh-scout-pack.zip').write_bytes(b'z')
        d = self.root / 'MeshScout' / 'example.com'
        d.mkdir(parents=True)
        (d / 'asset.fbx').write_bytes(b'a')
        (d / 'evil.bat').write_bytes(b'a')
        (d / 'MeshScout-Blender-Bridge-v0.4.zip').write_bytes(b'install data')
        found = {p.name for p in core.discover(self.root)}
        self.assertEqual(found, {'mesh-scout-gpu-foo.glb','mesh-scout-pack.zip','asset.fbx'})

    def test_priming_stability_no_double_processing(self):
        old = self.root / 'mesh-scout-gpu-old.glb'
        old.write_bytes(b'old')
        watcher = core.DownloadWatcher(self.root)
        watcher.prime()
        self.assertEqual(watcher.poll(), [])
        new = self.root / 'mesh-scout-gpu-new.glb'
        new.write_bytes(b'GLB!')
        self.assertEqual(watcher.poll(), [])
        new.write_bytes(b'GLB LONGER')  # simulate incomplete Chrome download
        self.assertEqual(watcher.poll(), [])
        delivered = watcher.poll()
        self.assertEqual(len(delivered), 1)
        # Windows TEMP may use an 8.3 alias while discover() resolves the long
        # path. Verify file identity without weakening the one-delivery check.
        self.assertTrue(delivered[0].samefile(new))
        self.assertEqual(watcher.poll(), [])
        self.assertEqual(watcher.poll(), [])

    def test_slug_safe(self):
        self.assertEqual(core.safe_slug('../../да/hero ???'), 'hero')
        self.assertEqual(core.safe_slug('Model 001'), 'Model_001')


class ConvertTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()

    def test_allowed_formats(self):
        self.assertEqual(converter.parse_formats('blend,FBX, blend, obj'), ['BLEND','FBX','OBJ'])
        with self.assertRaises(ValueError): converter.parse_formats('BLEND,EXE')
        with self.assertRaises(ValueError): converter.parse_formats('')

    def test_glb_roundtrip_orchestration(self):
        source = BASE / 'demo' / 'sample-triangle.glb'
        mock = MockBpy()
        result = converter.convert(mock, source, self.root / 'output', ['BLEND','FBX','OBJ','GLB','STL'])
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['stats']['meshes'], 1)
        self.assertEqual(result['stats']['vertices'], 8)
        self.assertEqual(set(result['files']), {'BLEND','FBX','OBJ','GLB','STL'})
        self.assertEqual(len(result['sha256']), 64)
        self.assertTrue(all(Path(p).is_file() for p in result['files'].values()))
        self.assertTrue(Path(result['folder'],'mesh-scout-report.json').is_file())
        self.assertEqual(source.read_bytes()[:4], b'glTF')
        self.assertTrue(mock.context.scene['mesh_scout_sha256'])

    def test_zip_package_extract_dependencies(self):
        archive = self.root / 'mesh-scout-scene.zip'
        gltf = (BASE / 'demo' / 'sample-scene.gltf').read_bytes()
        binary = (BASE / 'demo' / 'mesh.bin').read_bytes()
        with zipfile.ZipFile(archive,'w') as z:
            z.writestr('scene.gltf', gltf)
            z.writestr('mesh.bin', binary)
            z.writestr('textures/albedo.png', (BASE / 'demo' / 'textures' / 'albedo.png').read_bytes())
            z.writestr('mesh-scout-manifest.json', json.dumps({'generator':'Mesh Scout v0.4','files':[{'name':'scene.gltf'}], 'source':'https://example.test/scene.gltf'}))
        result = converter.convert(MockBpy(),archive,self.root/'output',['BLEND'])
        self.assertTrue(Path(result['folder'],'source_files','mesh.bin').is_file())
        self.assertEqual(result['source_format'],'GLTF')
        self.assertEqual(result['manifest']['source'],'https://example.test/scene.gltf')

    def test_zip_traversal_and_absolute_and_symlink_rejected(self):
        for member in ('../outside.glb','/abs.glb','C:/thing.glb','a\\evil.glb'):
            with self.subTest(member=member):
                zpath = self.root/'bad.zip'
                with zipfile.ZipFile(zpath,'w') as z:
                    info = zipfile.ZipInfo(member)
                    info.filename = member  # Windows ZipInfo normalizes backslashes at construction.
                    z.writestr(info,b'model')
                with self.assertRaises(ValueError):
                    converter.unpack_bundle(zpath,self.root/'target')
        zpath = self.root/'link.zip'
        info = zipfile.ZipInfo('asset.glb')
        info.create_system = 3
        info.external_attr = ((stat.S_IFLNK | 0o777) << 16)
        with zipfile.ZipFile(zpath,'w') as z:
            z.writestr(info,b'../somewhere')
        with self.assertRaises(ValueError):
            converter.unpack_bundle(zpath,self.root/'target')

    def test_zip_without_model_fails(self):
        zpath=self.root/'no_model.zip'
        with zipfile.ZipFile(zpath,'w') as z:z.writestr('readme.txt','test')
        with self.assertRaisesRegex(ValueError,'нет подходящей'):
            converter.unpack_bundle(zpath,self.root/'empty')

    def test_input_not_modified_and_unique_outputs(self):
        src = self.root/'a.glb';src.write_bytes(b'not actually a GLB, fake bpy accepted')
        original=src.read_bytes()
        a=converter.convert(MockBpy(),src,self.root/'out',['BLEND'])
        b=converter.convert(MockBpy(),src,self.root/'out',['BLEND'])
        self.assertNotEqual(a['folder'],b['folder'])
        self.assertEqual(src.read_bytes(),original)

    def test_addon_mock_bpy_registration(self):
        # Only a Python import/register smoke test; not a real bpy runtime.
        import sys
        import types
        pkg_name = 'mesh_bridge_addon_smoke'
        bpy = types.ModuleType('bpy')
        bpy_types = types.SimpleNamespace(PropertyGroup=type('PropertyGroup', (), {}),
            Operator=type('Operator', (), {}), Panel=type('Panel', (), {}),
            Scene=type('Scene', (), {}))
        bpy.types = bpy_types
        bpy.props = types.ModuleType('bpy.props')
        for name in ('BoolProperty','EnumProperty','PointerProperty','StringProperty'):
            setattr(bpy.props,name,lambda **kwargs: kwargs)
        bpy.app = types.SimpleNamespace(timers=types.SimpleNamespace(
            is_registered=lambda func: False, register=lambda *a,**k: None,
            unregister=lambda *a,**k: None))
        bpy.utils = types.SimpleNamespace(register_class=lambda c:None, unregister_class=lambda c:None)
        prior_bpy = sys.modules.get('bpy')
        prior_props = sys.modules.get('bpy.props')
        sys.modules['bpy'] = bpy
        sys.modules['bpy.props'] = bpy.props
        try:
            spec = importlib.util.spec_from_file_location(pkg_name, ROOT/'__init__.py',
                submodule_search_locations=[str(ROOT)])
            module = importlib.util.module_from_spec(spec)
            sys.modules[pkg_name] = module
            spec.loader.exec_module(module)
            module.register()
            self.assertTrue(hasattr(bpy.types.Scene,'mesh_scout_bridge'))
            self.assertTrue(any('convert_file' in cls.bl_idname for cls in module.CLASSES if hasattr(cls,'bl_idname')))
            module.unregister()
            self.assertFalse(hasattr(bpy.types.Scene,'mesh_scout_bridge'))
        finally:
            sys.modules.pop(pkg_name,None)
            sys.modules.pop(pkg_name+'.watch_core',None)
            sys.modules.pop(pkg_name+'.converter',None)
            if prior_bpy is None:sys.modules.pop('bpy',None)
            else:sys.modules['bpy']=prior_bpy
            if prior_props is None:sys.modules.pop('bpy.props',None)
            else:sys.modules['bpy.props']=prior_props

    def test_blender_addon_and_extension_files_exist(self):
        self.assertIn('--disable-autoexec', (BASE/'blender'/'mesh_scout_bridge'/'__init__.py').read_text(encoding='utf-8'))
        self.assertIn('CAPTURE FRAME', (BASE/'extension'/'popup.html').read_text(encoding='utf-8'))
        self.assertTrue((BASE/'CONVERT-IN-BLENDER.cmd').is_file())


if __name__ == '__main__':
    unittest.main(verbosity=2)

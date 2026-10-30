import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'mesh_scout_watch_core_p07', ROOT / 'blender' / 'mesh_scout_bridge' / 'watch_core.py'
)
watch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(watch)


class WebGLRipperWatcherTest(unittest.TestCase):
    def test_only_ripper_glb_is_discovered(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            accepted = root / 'webglripper_example_20261030-001800.glb'
            accepted.write_bytes(b'dummy glb file')
            ignored = root / 'webglripper_setup.zip'
            ignored.write_bytes(b'not a model')
            random = root / 'strange.glb'
            random.write_bytes(b'not produced by either tool')
            names = {p.name for p in watch.discover(root)}
            self.assertIn(accepted.name, names)
            self.assertNotIn(ignored.name, names)
            self.assertNotIn(random.name, names)

    def test_ripper_legacy_preview_stays_opt_in(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            watcher = watch.DownloadWatcher(root)
            initial = root / 'webglripper_old.glb'
            initial.write_bytes(b'old')
            watcher.prime()
            self.assertFalse(watcher.poll())
            new = root / 'webglripper_new.glb'
            new.write_bytes(b'new')
            self.assertFalse(watcher.poll())
            self.assertEqual([p.name for p in watcher.poll()], ['webglripper_new.glb'])


if __name__ == '__main__':
    unittest.main()

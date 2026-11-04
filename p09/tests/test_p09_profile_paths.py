"""Launch-time QA isolation must not depend on MAYA_APP_DIR alone."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'payload' / 'maya'


class ProfilePathsTest(unittest.TestCase):
    def test_local_pair_and_originals_are_process_scoped(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            env = dict(os.environ, LOCALAPPDATA=str(root / 'local'),
                       MESHSCOUT_MAYA_IMPORT_ROOT=str(root / 'assets'))
            code = ('import sys,json;sys.path.insert(0,sys.argv[1]);'
                    'import mesh_scout_maya as m;'
                    'print(json.dumps([str(m.PAIR),str(m.ORIGINALS),m.PORT,m._STATE["receiver"] is None]))')
            got = json.loads(subprocess.check_output([sys.executable, '-c', code, str(SOURCE)], env=env, text=True))
            self.assertEqual(Path(got[0]), root / 'local' / 'MeshScout' / 'config' / 'pair.json')
            self.assertEqual(Path(got[1]), root / 'assets')
            self.assertEqual(got[2:], [17556, True])

    def test_relative_asset_override_is_rejected_without_start(self):
        env = dict(os.environ, MESHSCOUT_MAYA_IMPORT_ROOT='relative-assets')
        code = 'import sys;sys.path.insert(0,sys.argv[1]);import mesh_scout_maya'
        run = subprocess.run([sys.executable, '-c', code, str(SOURCE)], env=env, text=True, capture_output=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('must be an absolute path', run.stderr)
